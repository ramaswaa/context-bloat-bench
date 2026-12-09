| model | shape | tier | arch | n | accuracy (95% CI) | prompt tok | cached | $/run | $/correct | p50 s | p95 s | failures |
|---|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| gpt-4.1-mini | fanout | 8 | tool_search | 12 | 0% (0%-24%) | 15,444 | 31% | 0.00627 | - | 15.5 | 28.6 | wrong_answer:12 |
| gpt-4.1-mini | fanout | 16 | tool_search | 12 | 0% (0%-24%) | 18,896 | 38% | 0.00697 | - | 15.6 | 28.4 | tool_error:1, wrong_answer:11 |
| gpt-4.1-mini | fanout | 32 | tool_search | 12 | 0% (0%-24%) | 63,572 | 63% | 0.01503 | - | 17.5 | 94.0 | tool_error:1, wrong_answer:10, wrong_tool:1 |
| gpt-4.1-mini | fanout | 64 | tool_search | 12 | 0% (0%-24%) | 28,562 | 48% | 0.00867 | - | 15.6 | 24.3 | no_answer:1, wrong_answer:11 |
| gpt-4.1-mini | fanout | 120 | tool_search | 12 | 0% (0%-24%) | 25,076 | 55% | 0.00730 | - | 13.8 | 28.9 | no_answer:1, wrong_answer:11 |
| gpt-4.1-mini | multi | 8 | tool_search | 12 | 17% (5%-45%) | 30,668 | 59% | 0.00755 | 0.04531 | 14.7 | 25.5 | no_answer:1, tool_error:9 |
| gpt-4.1-mini | multi | 16 | tool_search | 12 | 0% (0%-24%) | 21,052 | 64% | 0.00498 | - | 10.4 | 19.1 | infra_error:1, no_answer:1, wrong_tool:10 |
| gpt-4.1-mini | multi | 32 | tool_search | 12 | 8% (1%-35%) | 30,335 | 60% | 0.00746 | 0.08951 | 14.6 | 23.0 | no_answer:3, wrong_tool:8 |
| gpt-4.1-mini | multi | 64 | tool_search | 12 | 0% (0%-24%) | 32,467 | 57% | 0.00827 | - | 14.1 | 24.4 | no_answer:1, wrong_tool:11 |
| gpt-4.1-mini | multi | 120 | tool_search | 12 | 0% (0%-24%) | 31,134 | 61% | 0.00744 | - | 12.5 | 22.0 | no_answer:3, wrong_tool:9 |
| gpt-4.1-mini | single | 8 | tool_search | 12 | 100% (76%-100%) | 1,116 | 0% | 0.00054 | 0.00054 | 2.9 | 3.2 | - |
| gpt-4.1-mini | single | 16 | tool_search | 12 | 100% (76%-100%) | 1,220 | 0% | 0.00058 | 0.00058 | 2.7 | 3.3 | - |
| gpt-4.1-mini | single | 32 | tool_search | 12 | 100% (76%-100%) | 1,232 | 0% | 0.00058 | 0.00058 | 2.6 | 3.0 | - |
| gpt-4.1-mini | single | 64 | tool_search | 12 | 100% (76%-100%) | 1,232 | 0% | 0.00058 | 0.00058 | 2.6 | 3.2 | - |
| gpt-4.1-mini | single | 120 | tool_search | 12 | 100% (76%-100%) | 1,346 | 0% | 0.00063 | 0.00063 | 2.6 | 3.1 | - |

| model | shape | alternative | crossover tier (vs eager, cost) |
|---|---|---|---:|
| gpt-4.1-mini | fanout | tool_search | none |
| gpt-4.1-mini | fanout | code_mode | none |
| gpt-4.1-mini | multi | tool_search | none |
| gpt-4.1-mini | multi | code_mode | none |
| gpt-4.1-mini | single | tool_search | none |
| gpt-4.1-mini | single | code_mode | none |