"""Aggregate runs into per-cell metrics and crossover points.

Cell = (model, arch, tier, shape). Accuracy gets a Wilson 95% interval; cost and tokens get
percentile-bootstrap 95% intervals (seeded). A crossover for an alternative architecture is the
smallest tier from which it is reliably cheaper than Eager at every larger tier measured: the
bootstrap 95% interval of (alternative mean - Eager mean) lies entirely below zero.
"""

from __future__ import annotations

import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

# USD per 1M tokens (input, cached input, output). Checked 2026-12-09; verify before publishing.
PRICES: dict[str, tuple[float, float, float]] = {
    "gpt-4.1-mini": (0.40, 0.10, 1.60),
    "gpt-4.1": (2.00, 0.50, 8.00),
}


def run_cost(r: dict[str, Any]) -> float | None:
    p = PRICES.get(r["model"])
    if p is None:
        return None
    uncached = r["prompt_tokens"] - r["cached_tokens"]
    return (uncached * p[0] + r["cached_tokens"] * p[1] + r["completion_tokens"] * p[2]) / 1e6


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def boot_ci(xs: list[float], iters: int = 2000, seed: int = 0) -> tuple[float, float]:
    if not xs:
        return (0.0, 0.0)
    rng = random.Random(seed)
    means = sorted(statistics.fmean(rng.choices(xs, k=len(xs))) for _ in range(iters))
    return (means[int(0.025 * iters)], means[int(0.975 * iters) - 1])


def diff_ci(alt: list[float], base: list[float], iters: int = 2000, seed: int = 0) -> tuple[float, float]:
    """Bootstrap 95% CI of mean(alt) - mean(base), resampling each group independently."""
    rng = random.Random(seed)
    d = sorted(statistics.fmean(rng.choices(alt, k=len(alt))) - statistics.fmean(rng.choices(base, k=len(base)))
               for _ in range(iters))
    return (d[int(0.025 * iters)], d[int(0.975 * iters) - 1])


def pct(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, math.ceil(q * len(s)) - 1))]


def load(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def cells(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, int, str], list[dict[str, Any]]] = defaultdict(list)
    for r in runs:
        groups[(r["model"], r["arch"], r["tier"], r["shape"])].append(r)
    out = []
    for (model, arch, tier, shape), rs in sorted(groups.items()):
        n = len(rs)
        k = sum(r["correct"] for r in rs)
        costs = [c for c in (run_cost(r) for r in rs) if c is not None]
        prompt = [float(r["prompt_tokens"]) for r in rs]
        ttfts = [t["ttft_s"] for r in rs for t in r["turns"] if t.get("ttft_s") is not None]
        fails: dict[str, int] = defaultdict(int)
        for r in rs:
            if r["failure"]:
                fails[r["failure"]] += 1
        total_prompt = sum(prompt)
        out.append({
            "model": model, "arch": arch, "tier": tier, "shape": shape, "n": n,
            "accuracy": k / n, "accuracy_ci": wilson(k, n),
            "prompt_tokens_mean": statistics.fmean(prompt), "prompt_tokens_ci": boot_ci(prompt),
            "peak_prompt_tokens_mean": statistics.fmean(r["peak_prompt_tokens"] for r in rs),
            "completion_tokens_mean": statistics.fmean(r["completion_tokens"] for r in rs),
            "cached_share": (sum(r["cached_tokens"] for r in rs) / total_prompt) if total_prompt else 0.0,
            "cost_mean": statistics.fmean(costs) if costs else None,
            "cost_ci": boot_ci(costs) if costs else None,
            "cost_per_correct": (sum(costs) / k) if costs and k else None,
            "model_calls_mean": statistics.fmean(r["model_calls"] for r in rs),
            "tool_calls_mean": statistics.fmean(r["tool_calls"] for r in rs),
            "wall_p50": pct([r["wall_s"] for r in rs], 0.5), "wall_p95": pct([r["wall_s"] for r in rs], 0.95),
            "wall_p99": pct([r["wall_s"] for r in rs], 0.99),
            "ttft_p50": pct(ttfts, 0.5) if ttfts else None,
            "failures": dict(fails),
            "_costs": costs, "_prompt": prompt,
        })
    return out


def crossovers(cs: list[dict[str, Any]], metric: str = "cost") -> list[dict[str, Any]]:
    """Smallest tier from which an alternative is reliably cheaper than eager at every larger tier."""
    idx = {(c["model"], c["arch"], c["tier"], c["shape"]): c for c in cs}
    out = []
    models = sorted({c["model"] for c in cs})
    shapes = sorted({c["shape"] for c in cs})
    for model in models:
        for shape in shapes:
            tiers = sorted({c["tier"] for c in cs if c["model"] == model and c["shape"] == shape})
            for alt in ("tool_search", "code_mode"):
                wins = []
                for t in tiers:
                    e, a = idx.get((model, "eager", t, shape)), idx.get((model, alt, t, shape))
                    if not e or not a:
                        wins.append(None)
                        continue
                    key = "_costs" if metric == "cost" and e["_costs"] and a["_costs"] else "_prompt"
                    wins.append(diff_ci(a[key], e[key])[1] < 0)
                cross = None
                for i, t in enumerate(tiers):
                    if all(w for w in wins[i:] if w is not None) and wins[i]:
                        cross = t
                        break
                out.append({"model": model, "shape": shape, "alt": alt, "metric": metric,
                            "crossover_tier": cross, "wins_by_tier": dict(zip(tiers, wins))})
    return out


def summarize(path: Path) -> dict[str, Any]:
    runs = load(path)
    cs = cells(runs)
    return {
        "source": str(path),
        "runs": len(runs),
        "infra_errors": sum(r["failure"] == "infra_error" for r in runs),
        "prices_usd_per_mtok": PRICES,
        "cells": [{k: v for k, v in c.items() if not k.startswith("_")} for c in cs],
        "crossovers": crossovers(cs, "cost") if any(c["cost_mean"] is not None for c in cs) else crossovers(cs, "tokens"),
    }


def markdown(summary: dict[str, Any]) -> str:
    lines = ["| model | shape | tier | arch | n | accuracy (95% CI) | prompt tok | cached | $/run | $/correct | p50 s | p95 s | failures |",
             "|---|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|"]
    for c in sorted(summary["cells"], key=lambda c: (c["model"], c["shape"], c["tier"], c["arch"])):
        lo, hi = c["accuracy_ci"]
        cost = f"{c['cost_mean']:.5f}" if c["cost_mean"] is not None else "-"
        cpc = f"{c['cost_per_correct']:.5f}" if c["cost_per_correct"] is not None else "-"
        lines.append(
            f"| {c['model']} | {c['shape']} | {c['tier']} | {c['arch']} | {c['n']} | "
            f"{c['accuracy']:.0%} ({lo:.0%}-{hi:.0%}) | {c['prompt_tokens_mean']:,.0f} | {c['cached_share']:.0%} | "
            f"{cost} | {cpc} | {c['wall_p50']:.1f} | {c['wall_p95']:.1f} | "
            f"{', '.join(f'{k}:{v}' for k, v in sorted(c['failures'].items())) or '-'} |")
    lines.append("")
    lines.append("| model | shape | alternative | crossover tier (vs eager, " + summary["crossovers"][0]["metric"] + ") |"
                 if summary["crossovers"] else "")
    if summary["crossovers"]:
        lines.append("|---|---|---|---:|")
        for x in summary["crossovers"]:
            lines.append(f"| {x['model']} | {x['shape']} | {x['alt']} | {x['crossover_tier'] or 'none'} |")
    return "\n".join(lines)
