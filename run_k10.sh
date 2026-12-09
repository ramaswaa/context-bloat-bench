#!/usr/bin/env bash
# Sensitivity check: Tool Search only, loading top 10 per search instead of 5. 180 runs.
# Same tasks, tiers and repeats as the main sweep; results go to their own file.
set -euo pipefail
cd "$(dirname "$0")"
ENV_FILE="${ENV_FILE:-../Red-teaming challenge/work/agent-guardrail-eval/.env}"
MODEL="${MODEL:-gpt-4.1-mini}"
CTXBENCH_SEARCH_K=10 .venv/bin/ctxbench run --model "$MODEL" --env-file "$ENV_FILE" --archs tool_search \
  --repeats 3 --workers "${WORKERS:-8}" --max-prompt-tokens 15000000 --transcripts \
  --out "results/$MODEL-ts-k10/runs.jsonl"
cat "results/$MODEL-ts-k10/summary.md"
