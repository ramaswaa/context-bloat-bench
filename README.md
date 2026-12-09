# Context Bloat Crossover

A reproducible benchmark of three ways to give an agent many MCP-style tools:

| Architecture | What the model sees each turn |
|---|---|
| **Eager** | Every tool schema, plus every raw JSON tool result so far |
| **Tool Search** | A `search_tools` tool; each search loads the top 5 matching schemas (BM25) for later turns |
| **Code Mode** | `search_tools` (returns Python signatures) and `execute_python`; tools are functions inside a sandbox, so loops and intermediate payloads stay out of the context |

Each is run across **5 tool-count tiers** (8, 16, 32, 64, 120 tools; OpenAI rejects requests with more than 128 tools, so Eager cannot go higher) and **3 workload shapes**:

| Shape | Task | Calls |
|---|---|---|
| `single` | Priority of one support ticket | 1 |
| `multi` | Ticket → customer → account manager; overdue invoices; most recent order → product prices | 6-8, dependent |
| `fanout` | Late shipments and their total for one customer over a date range | 1 + 23-38 |

The question is where each strategy's overhead stops costing and starts paying: the **crossover tier**, per workload shape.

Prior work found a crossover too ([Towards Data Science, ~16 tools](https://towardsdatascience.com/code-mode-vs-tool-calling-benchmarks-find-a-16-tool-crossover/); [Pydantic, 5,276 runs](https://pydantic.dev/articles/why-code-mode-is-the-future)). This repo is an independent, open reproduction with ground-truth answers, confidence intervals, a failure taxonomy and cache metrics.

## Design choices

- **Ground truth from code.** A seeded synthetic company (customers, tickets, orders, shipments, invoices) backs every tool. Answers are computed from the same data and graded exactly (numbers within 0.01). Single-hop tasks use one ticket per priority level, so a constant guess scores at most 25%.
- **Realistic payloads.** Records carry addresses, contacts, history and tracking events. A 2-month order list is ~3k tokens; the 120-tool catalogue is ~12k tokens of schemas.
- **Confusers.** Larger tiers add plausible near-miss tools: `crm__get_account_owner` next to the account *manager*, `support__get_ticket_summary` with a different severity scale, `orders__list_recent_orders` that returns only 10. Tier 16 has 2, 32 has 4, 64 has 6, 120 has all 8. Calling one and answering wrong is classed `wrong_tool`.
- **Documented return fields.** Every tool description lists the fields it returns (what an MCP `outputSchema` provides), identically in all architectures. Pilot v2 transcripts showed Code Mode, which only sees what it prints, guessing field names (`first_name`, `account_manager`) and burning turns; typed interfaces are standard in Code Mode implementations.
- **Same task prompt for every architecture.** Only the system prompt explains the architecture's own tools.
- **Telemetry per run:** correctness, prompt / cached / completion tokens, peak prompt size, model calls, tool calls (including calls inside the sandbox), time to first token per turn, wall time, and a per-turn trace.
- **Failure taxonomy** (first match): `infra_error`, `no_answer`, `wrong_tool`, `sandbox_error`, `tool_error`, `wrong_answer`.
- **Statistics.** Accuracy: Wilson 95% interval. Cost and tokens: bootstrap 95% intervals. A crossover is the smallest tier from which the alternative is cheaper than Eager at every larger tier, with the bootstrap interval of the difference entirely below zero.
- **Sampling.** Provider-default temperature, 3 repeats per cell, so the intervals reflect real run-to-run variance.

## Run

```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest                                 # 18 tests, offline
.venv/bin/ctxbench run --oracle --repeats 1      # offline scripted agent: tests the harness, not models
.venv/bin/ctxbench estimate                      # token floor and worst-case cost before paying
ENV_FILE=path/to/.env ./pilot.sh                 # 36 runs on gpt-4.1-mini
ENV_FILE=path/to/.env ./run_sweep.sh             # 540 runs; resumable; stops at a token cap
.venv/bin/ctxbench report results/gpt-4.1-mini/runs.jsonl
```

Any OpenAI-compatible endpoint works (`--base-url`, e.g. vLLM or Ollama serving an open model).

## Results

Pending. This section is filled only from `results/*/summary.json`.

## Limitations

- **Synthetic tools, in-process.** Tools are deterministic Python functions with MCP-style names and JSON-Schema inputs; the MCP transport is not measured. Results are compact JSON (real servers often return pretty-printed text, which would favour Code Mode further).
- **Tool Search is client-side BM25**, not a provider's native tool search. Retrieval quality is part of what is measured.
- **Code Mode is a persistent REPL per run**: variables persist across `execute_python` calls and a final expression is echoed, like a notebook. The first pilot used a fresh interpreter per call; transcripts showed the model reusing variables and burning its 16-turn budget on `NameError`s, which measured our sandbox, not Code Mode. That pilot is kept in `results/debug/code_mode/`.
- **The Code Mode sandbox** is a separate `python -I` process with a minimal environment, temp directory, timeout and capped output. It does **not** block network or filesystem access; production Code Mode needs a container or seccomp.
- **One fixed tool ordering.** Which confusers appear at which tier is fixed, so tier effects include confuser effects (as in a growing real catalogue).
- **Latency** is measured from one client location against a hosted API; treat it as relative between architectures.
- **12 tasks.** Enough to show crossovers with intervals, not to rank architectures on every workload.
