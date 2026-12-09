# Context Bloat Crossover

![Eager MCP, Tool Search and Code Mode side by side: what fills the context at each step, and the measured multi-hop and fan-out results](docs/context-strategies.png)

Interactive results: https://ramaswaa.github.io/context-bloat-bench/ · [interactive diagram](https://ramaswaa.github.io/context-bloat-bench/context-strategies.html) (made with [Archify](https://github.com/tt-a1i/archify))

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

## Results (gpt-4.1-mini, 2026-12-09)

540 runs: 3 architectures x 5 tiers x 3 shapes x 4 tasks x 3 repeats (12 runs per cell), provider-default temperature, 0 infra errors, **$2.11 total**. Full table: [`results/gpt-4.1-mini/summary.md`](results/gpt-4.1-mini/summary.md); every run's transcript is in `runs.jsonl`.

**Accuracy, pooled over all tiers (60 runs each; Wilson 95% CI):**

| Shape | Eager | Tool Search | Code Mode |
|---|---|---|---|
| single lookup | 60/60 | 60/60 | 60/60 |
| multi-hop (6-8 dependent calls) | **45/60** (63-84%) | 1/60 (0-9%) | 19/60 (21-44%) |
| fan-out (23-38 items) | 0/60 (0-6%) | 0/60 (0-6%) | **40/60** (54-77%) |

1. **Fan-out: only Code Mode works.** 40/60 vs 0/60 for both direct-calling strategies (Fisher p < 1e-12). Eager fetched every shipment in all 60 runs and still answered wrong every time, undercounting in 54: the data was in context; counting ~30 date pairs there is what failed. Code Mode does the comparison in Python.
2. **Multi-hop: Eager wins, Tool Search collapses.** Eager 45/60 vs Code Mode 19/60 (p < 1e-5) vs Tool Search 1/60 (p < 1e-12). Tool Search's queries were long ("support ticket TK-5089 customer account manager overdue invoices recent order"); BM25's top 5 for "customer account manager" includes the `crm__get_account_owner` confuser but not `hr__get_employee`, so the model used what it had loaded. Even at 8 tools (no confusers) it got 1/12: needed tools were not loaded and it improvised (looking up employee IDs as customer IDs). Code Mode degraded once confusers appeared: 12/24 at 8-16 tools vs 7/36 at 32-120 (p = 0.02).
3. **Single lookups: everything works, and caching moves the crossover.** Eager's prompt grows from 1.6k tokens (8 tools) to 13.3k (120), but 88-96% of it is a cached prefix from 32 tools up. On raw tokens, Tool Search is already cheaper at 8 tools; on cost, the reliable crossover is **64 tools** (Eager $0.00094 vs Tool Search $0.00058 per run at 64; $0.00153 vs $0.00058 at 120).
4. **Latency (p50 wall time):** Eager is fastest on single (2.1 s) and multi-hop (9.5 s); Code Mode is slowest on multi-hop (25.7 s, ~12 model calls). On fan-out all three take 16-19 s.
5. **Hard ceiling:** OpenAI rejects a request with more than 128 tools, so Eager cannot exceed that (first pilot: all 128-tool Eager runs failed with HTTP 400).

**Crossover tiers vs Eager** (smallest tier from which the alternative is reliably cheaper at every larger tier; bootstrap CI of the difference below zero):

| Shape | Tool Search (tokens / cost) | Code Mode (tokens / cost) |
|---|---|---|
| single | 8 / 64 | 16 / 64 |
| multi | none / none | 120 / none |
| fan-out | 32 / none | 8 / none |

Cost crossovers for fan-out and multi-hop are not meaningful where the cheaper strategy fails: Code Mode is the only strategy with any correct fan-out answers ($0.0062-0.0080 per correct answer), and Eager has the lowest cost per correct multi-hop answer at every tier.

**What this does and does not show.** One model, one synthetic domain, 12 tasks, client-side BM25 retrieval. Tool Search's multi-hop collapse is a statement about *this* retriever and tool text: loading more per search did not help, rewriting three tool descriptions for search lifted it from 1/60 to 24/60 (next sections). No architecture wins everywhere: the shape of the task decides.


## Limitations

- **Synthetic tools, in-process.** Tools are deterministic Python functions with MCP-style names and JSON-Schema inputs; the MCP transport is not measured. Results are compact JSON (real servers often return pretty-printed text, which would favour Code Mode further).
### Sensitivity: Tool Search loading 10 tools per search

Same 180 Tool Search runs with the top 10 loaded per search instead of 5 (`./run_k10.sh`, results in `results/gpt-4.1-mini-ts-k10/`, $0.99, 1 API error). Code Mode and Eager unchanged.

| Task | k=5 | k=10 |
|---|---|---|
| Single lookup | 60/60 | 60/60 |
| Multi-hop | 1/60 | 3/59 |
| Fan-out | 0/60 | 0/60 |

**What this shows:** loading 10 instead of 5 did not rescue Tool Search. 3/59 vs 1/60 is too small to call an improvement, and it is still far below Eager's 45/60. On fan-out it doubled prompt tokens (about 15k to 30k per run) with no gain, as expected: Eager sees every tool and also scores 0/60, because the model cannot total about 30 dates held in its prompt.

**What it does not show on its own:** why the search misses. The rerun changed k, not the queries. What the runs record:
- A bigger k made the look-alike easier to grab: `crm__get_account_owner` was called in 46/60 runs (38 at k=5) and `hr__get_employee` loaded in 7 (9 at k=5).
- From 16 tools up, the main failure is using a look-alike. At 8 tools there is no account-owner look-alike, and multi-hop still failed (1/12 at k=5, 2/12 at k=10), mostly by never loading a needed tool or calling a loaded one with the wrong ID. One cause does not cover the table.
- Of the model's actual 159 search queries (k=5), 9 returned `hr__get_employee`; at k=10, 7 of 120. The top 10 does not contain the employee tool for the queries the model actually sends.

### Cause test: tool text written for search

`scripts/replay_queries.py` (offline, free) replays every recorded multi-hop query against BM25 with a "Use for:" line added to three core tools (`hr__get_employee`, `orders__list_orders`, `catalog__get_product`; look-alikes unchanged, `CTXBENCH_TOOL_TEXT=retrieval`):

| Recorded queries, k=5 | Baseline text | With "Use for:" lines |
|---|---|---|
| Runs whose searches return `hr__get_employee` | 9/60 | 60/60 |
| Runs whose searches return all three needed tools | 5/60 | 37/60 |

This isolates retrieval: the same queries find the tool once its description names the question it answers. It is a replay, not a run (the model's later queries depended on what earlier searches returned), so on its own it says nothing about accuracy.

### Accuracy with the new tool text

`./run_hints.sh`: multi-hop only, all three architectures with the "Use for:" lines, top 5 per search, 180 runs, $0.82, 0 API errors (`results/gpt-4.1-mini-hints/`).

| Multi-hop, correct of 60 | Original text | "Use for:" lines | Fisher p |
|---|---|---|---|
| Eager | 45 | 41 | 0.54 |
| Tool Search | 1 | **24** | 1e-7 |
| Code Mode | 19 | 17 | 0.84 |

- **Tool Search recovered most of the gap.** The employee lookup was called in 59/60 runs (was 9) and the account-owner look-alike in 2 (was 38). Wrong account manager fell from 36 runs to 1. It is still below Eager (24 vs 41 on the same text).
- **What remains is a different error.** 29 of its 36 misses get the highest unit price on the latest order wrong, the same field Eager misses (19 runs). Mean prompt tokens per run fell from 32k to 22k.
- **Eager and Code Mode did not change** within noise. Code Mode's errors are the ones seen in the pilots: guessed function names and placeholder answers.

So for this model and catalogue, Tool Search's multi-hop collapse was mostly a retrieval failure caused by tool text that did not name the question the tool answers. It is one model, one domain and one wording of the fix; the three "Use for:" lines are in `src/ctxbench/tools.py`.

- **Tool Search is client-side BM25**, not a provider's native tool search. Retrieval quality is part of what is measured.
- **Code Mode is a persistent REPL per run**: variables persist across `execute_python` calls and a final expression is echoed, like a notebook. The first pilot used a fresh interpreter per call; transcripts showed the model reusing variables and burning its 16-turn budget on `NameError`s, which measured our sandbox, not Code Mode. That pilot is kept in `results/debug/code_mode/`.
- **The Code Mode sandbox** is a separate `python -I` process with a minimal environment, temp directory, timeout and capped output. It does **not** block network or filesystem access; production Code Mode needs a container or seccomp.
- **One fixed tool ordering.** Which confusers appear at which tier is fixed, so tier effects include confuser effects (as in a growing real catalogue).
- **Latency** is measured from one client location against a hosted API; treat it as relative between architectures.
- **12 tasks.** Enough to show crossovers with intervals, not to rank architectures on every workload.
