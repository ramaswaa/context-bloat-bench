#!/usr/bin/env bash
# Small paid pilot (~36 runs, well under $1 on gpt-4.1-mini): checks real-model behaviour before the full sweep.
set -euo pipefail
cd "$(dirname "$0")"
ENV_FILE="${ENV_FILE:-../Red-teaming challenge/work/agent-guardrail-eval/.env}"
MODEL="${MODEL:-gpt-4.1-mini}"
.venv/bin/ctxbench run --model "$MODEL" --env-file "$ENV_FILE" \
  --tiers 8,120 --per-shape 2 --repeats 1 --workers 4 --transcripts --out "results/pilot_v3/$MODEL/runs.jsonl"
cat "results/pilot_v3/$MODEL/summary.md"
