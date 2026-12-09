#!/usr/bin/env bash
# Intervention: multi-hop tasks with "Use for:" lines added to 3 core tool descriptions (CTXBENCH_TOOL_TEXT=retrieval).
# All three architectures, so the text change is measured fairly. 180 runs. Look-alike tools unchanged.
set -euo pipefail
cd "$(dirname "$0")"
ENV_FILE="${ENV_FILE:-../Red-teaming challenge/work/agent-guardrail-eval/.env}"
MODEL="${MODEL:-gpt-4.1-mini}"
CTXBENCH_TOOL_TEXT=retrieval .venv/bin/ctxbench run --model "$MODEL" --env-file "$ENV_FILE" --shapes multi \
  --repeats 3 --workers "${WORKERS:-8}" --max-prompt-tokens 15000000 --transcripts \
  --out "results/$MODEL-hints/runs.jsonl"
cat "results/$MODEL-hints/summary.md"
