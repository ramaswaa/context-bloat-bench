#!/usr/bin/env bash
# 8 Code Mode runs with transcripts (a few cents): diagnoses why Code Mode hit the turn limit in the pilot.
set -euo pipefail
cd "$(dirname "$0")"
ENV_FILE="${ENV_FILE:-../Red-teaming challenge/work/agent-guardrail-eval/.env}"
.venv/bin/ctxbench run --model gpt-4.1-mini --env-file "$ENV_FILE" --archs code_mode --shapes multi,fanout \
  --tiers 8,120 --per-shape 2 --repeats 1 --transcripts --out results/debug/code_mode_v2/runs.jsonl
