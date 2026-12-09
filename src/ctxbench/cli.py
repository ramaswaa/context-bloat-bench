"""ctxbench CLI: run, report, estimate."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from ctxbench.arch import ARCHS
from ctxbench.models import OpenAIChatModel, ScriptedModel
from ctxbench.report import PRICES, markdown, summarize
from ctxbench.runner import run_one, sweep
from ctxbench.tools import TIERS
from ctxbench.workloads import SHAPES, all_tasks


def _csv(s: str) -> list[str]:
    return [x.strip() for x in s.split(",") if x.strip()]


def _load_env_file(path: str | None) -> None:
    if not path:
        return
    for line in Path(path).expanduser().read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip().removeprefix("export ").strip(), v.strip().strip('"').strip("'"))


def _tasks(args: argparse.Namespace):
    shapes = set(_csv(args.shapes))
    return [t for t in all_tasks(args.per_shape) if t.shape in shapes]


def _add_matrix(p: argparse.ArgumentParser) -> None:
    p.add_argument("--archs", default=",".join(ARCHS))
    p.add_argument("--tiers", default=",".join(map(str, TIERS)))
    p.add_argument("--shapes", default=",".join(SHAPES))
    p.add_argument("--per-shape", type=int, default=4)
    p.add_argument("--repeats", type=int, default=3)


def cmd_run(args: argparse.Namespace) -> int:
    tasks = _tasks(args)
    archs, tiers = _csv(args.archs), [int(x) for x in _csv(args.tiers)]
    if args.oracle:
        name = "scripted-oracle"
        factory = lambda t, a: ScriptedModel(t, a)  # noqa: E731
    else:
        _load_env_file(args.env_file)
        if not (os.environ.get("OPENAI_API_KEY") or args.base_url):
            print("OPENAI_API_KEY not set (use --env-file or export it)", file=sys.stderr)
            return 2
        name = args.model
        factory = lambda t, a: OpenAIChatModel(args.model, base_url=args.base_url, temperature=args.temperature)  # noqa: E731
    out = Path(args.out or f"results/{name}/runs.jsonl")
    sweep(tasks, archs, tiers, args.repeats, factory, name, out, workers=args.workers,
          max_prompt_tokens=args.max_prompt_tokens, save_transcripts=args.transcripts)
    summary = summarize(out)
    (out.parent / "summary.json").write_text(json.dumps(summary, indent=1))
    (out.parent / "summary.md").write_text(markdown(summary))
    print(f"wrote {out}, {out.parent / 'summary.json'}, {out.parent / 'summary.md'}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    summary = summarize(Path(args.runs))
    out = Path(args.runs).parent
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    (out / "summary.md").write_text(markdown(summary))
    print(markdown(summary))
    return 0


def cmd_estimate(args: argparse.Namespace) -> int:
    """Token floor from the oracle (a perfect agent), times a safety factor for real agents."""
    tasks = _tasks(args)
    archs, tiers = _csv(args.archs), [int(x) for x in _csv(args.tiers)]
    floor_in = floor_out = 0
    for t in tasks:
        for a in archs:
            for n in tiers:
                r = run_one(t, a, n, ScriptedModel(t, a))
                floor_in += r.prompt_tokens
                floor_out += r.completion_tokens
    runs = len(tasks) * len(archs) * len(tiers) * args.repeats
    tin, tout = floor_in * args.repeats * args.factor, floor_out * args.repeats * args.factor * 5
    p = PRICES.get(args.model)
    print(f"runs: {runs}")
    print(f"prompt tokens: oracle floor {floor_in * args.repeats:,}; planning estimate x{args.factor}: {tin:,.0f}")
    if p:
        print(f"{args.model} worst case (no cache hits): ${(tin * p[0] + tout * p[2]) / 1e6:.2f}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ctxbench")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the benchmark matrix (resumable)")
    _add_matrix(r)
    r.add_argument("--model", default="gpt-4.1-mini")
    r.add_argument("--base-url", default=None, help="OpenAI-compatible endpoint (vLLM, Ollama)")
    r.add_argument("--temperature", type=float, default=None)
    r.add_argument("--env-file", default=None)
    r.add_argument("--oracle", action="store_true", help="offline scripted agent (tests the harness only)")
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--max-prompt-tokens", type=int, default=40_000_000, help="stop the sweep at this many prompt tokens")
    r.add_argument("--out", default=None)
    r.add_argument("--transcripts", action="store_true", help="store each run's messages (clipped) for debugging and replay")
    r.set_defaults(fn=cmd_run)
    rp = sub.add_parser("report", help="summarize a runs.jsonl")
    rp.add_argument("runs")
    rp.set_defaults(fn=cmd_report)
    e = sub.add_parser("estimate", help="estimate tokens and worst-case cost before a paid run")
    _add_matrix(e)
    e.add_argument("--model", default="gpt-4.1-mini")
    e.add_argument("--factor", type=float, default=2.5)
    e.set_defaults(fn=cmd_estimate)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
