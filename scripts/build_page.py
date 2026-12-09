"""Build docs/index.html's embedded data from a sweep's runs.jsonl (measured numbers only).

Usage: python scripts/build_page.py results/gpt-4.1-mini/runs.jsonl docs/index.html
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ctxbench.report import crossovers, cells, run_cost, wilson  # noqa: E402

ARCHS = ("eager", "tool_search", "code_mode")
SHAPES = ("single", "multi", "fanout")
CLIP = 240


def typical(rs: list[dict]) -> dict:
    """The run with the median total prompt tokens: a typical trajectory, not the best or worst."""
    rs = sorted(rs, key=lambda r: (r["prompt_tokens"], r["key"]))
    r = rs[len(rs) // 2]
    return {
        "key": r["key"], "correct": r["correct"], "answer": r["answer"], "expected": r["expected"],
        "failure": r["failure"], "wall": r["wall_s"], "cost": run_cost(r),
        "turns": [{"p": t["prompt_tokens"], "c": t["cached_tokens"], "o": t["completion_tokens"],
                   "calls": t["calls"], "ex": len(t["executed"])} for t in r["turns"]],
    }


def story(r: dict, title: str, lesson: str, limit: int = 14) -> dict:
    steps = []
    for m in r["transcript"][2:]:
        if m["role"] == "assistant":
            for tc in m.get("tool_calls") or []:
                args = tc["function"]["arguments"]
                try:
                    a = json.loads(args)
                    args = a.get("code", json.dumps(a)) if isinstance(a, dict) else args
                except json.JSONDecodeError:
                    pass
                steps.append({"k": "call", "n": tc["function"]["name"], "t": args[:CLIP * 3]})
        elif m["role"] == "tool":
            t = m["content"]
            steps.append({"k": "result", "t": t[:CLIP] + ("…" if len(t) > CLIP else "")})
    keep = steps[:limit]
    if len(steps) > limit:
        keep.append({"k": "gap", "t": f"{len(steps) - limit} more steps"})
        keep += steps[-2:]
    return {"title": title, "lesson": lesson, "arch": r["arch"], "shape": r["shape"], "tier": r["tier"],
            "correct": r["correct"], "answer": r["answer"], "expected": r["expected"],
            "tokens": r["prompt_tokens"], "calls": r["model_calls"], "steps": keep}


def variants(base_dir: Path) -> list[dict]:
    """Multi-hop accuracy per architecture for the main sweep and the follow-up runs, if their files exist."""
    out = []
    for label, folder in (("Main sweep: top 5, original descriptions", base_dir),
                          ("Tool Search loading top 10", base_dir.parent / f"{base_dir.name}-ts-k10"),
                          ("Top 5, with “Use for:” lines on 3 tools", base_dir.parent / f"{base_dir.name}-hints")):
        f = folder / "runs.jsonl"
        if not f.exists():
            continue
        rs = [r for r in map(json.loads, f.read_text().splitlines()) if r["shape"] == "multi" and r["failure"] != "infra_error"]
        row = {"label": label, "cost": round(sum(run_cost(r) for r in rs), 2), "arch": {}}
        for a in ARCHS:
            ra = [r for r in rs if r["arch"] == a]
            if ra:
                k = sum(r["correct"] for r in ra)
                row["arch"][a] = {"k": k, "n": len(ra), "ci": wilson(k, len(ra)),
                                  "tok": round(statistics.mean(r["prompt_tokens"] for r in ra))}
        out.append(row)
    return out


def main(runs_path: str, page_path: str) -> None:
    rows = [json.loads(l) for l in Path(runs_path).read_text().splitlines() if l.strip()]
    cs = cells(rows)
    pooled = {}
    for s in SHAPES:
        for a in ARCHS:
            rs = [r for r in rows if r["shape"] == s and r["arch"] == a]
            k = sum(r["correct"] for r in rs)
            pooled[f"{s}|{a}"] = {"k": k, "n": len(rs), "ci": wilson(k, len(rs)),
                                  "p50": statistics.median(r["wall_s"] for r in rs),
                                  "fail": {f: sum(r["failure"] == f for r in rs) for f in
                                           ("wrong_answer", "wrong_tool", "no_answer", "sandbox_error", "tool_error")}}
    by_cell: dict[str, list[dict]] = {}
    for r in rows:
        by_cell.setdefault(f"{r['shape']}|{r['tier']}|{r['arch']}", []).append(r)

    def first(pred, key=lambda r: r["model_calls"]):
        c = sorted((r for r in rows if pred(r)), key=lambda r: (key(r), r["key"]))
        return c[0]

    stories = [
        story(first(lambda r: r["arch"] == "eager" and r["shape"] == "fanout" and r["tier"] == 120),
              "Eager had every shipment in context, and still miscounted",
              "All 60 Eager fan-out runs fetched every shipment; all 60 answers were wrong."),
        story(first(lambda r: r["arch"] == "code_mode" and r["shape"] == "fanout" and r["tier"] == 120 and r["correct"]),
              "Code Mode moved the counting into a loop",
              "The 23 shipment payloads never entered the context; only two numbers came back."),
        story(first(lambda r: r["arch"] == "tool_search" and r["shape"] == "multi" and r["tier"] == 32
                    and r["failure"] == "wrong_tool"),
              "Tool Search loaded a look-alike tool, and the model used it",
              "Its searches loaded three look-alikes (recent orders, account owner, account balance) and never "
              "hr__get_employee, so the sales owner was reported as the account manager."),
    ]
    data = {
        "model": rows[0]["model"], "runs": len(rows), "cost": round(sum(run_cost(r) for r in rows), 2),
        "infra": sum(r["failure"] == "infra_error" for r in rows),
        "cells": [{k: v for k, v in c.items() if not k.startswith("_") and k != "model"} for c in cs],
        "pooled": pooled,
        "cross_tokens": [{k: x[k] for k in ("shape", "alt", "crossover_tier")} for x in crossovers(cs, "tokens")],
        "cross_cost": [{k: x[k] for k in ("shape", "alt", "crossover_tier")} for x in crossovers(cs, "cost")],
        "typical": {k: typical(v) for k, v in by_cell.items()},
        "stories": stories,
    }
    data["variants"] = variants(Path(runs_path).parent)
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    page = Path(page_path).read_text()
    page, n = re.subn(r'(<script id="data" type="application/json">)(.*?)(</script>)',
                      lambda m: m.group(1) + blob + m.group(3), page, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("data script tag not found")
    Path(page_path).write_text(page)
    print(f"embedded {len(blob):,} bytes of data into {page_path}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
