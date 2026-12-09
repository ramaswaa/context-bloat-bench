#!/usr/bin/env bash
# Full Part 1 sweep: 3 architectures x 5 tool tiers x 3 shapes x 4 tasks x 3 repeats = 540 runs.
# Resumable: re-running skips finished runs and retries infra errors. Stops at MAX_PROMPT_TOKENS.
set -euo pipefail
cd "$(dirname "$0")"
ENV_FILE="${ENV_FILE:-../Red-teaming challenge/work/agent-guardrail-eval/.env}"
MODEL="${MODEL:-gpt-4.1-mini}"
.venv/bin/ctxbench run --model "$MODEL" --env-file "$ENV_FILE" \
  --repeats "${REPEATS:-3}" --workers "${WORKERS:-8}" \
  --max-prompt-tokens "${MAX_PROMPT_TOKENS:-40000000}" --transcripts --out "results/$MODEL/runs.jsonl"
cat "results/$MODEL/summary.md"
