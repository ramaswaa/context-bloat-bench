| model | shape | tier | arch | n | accuracy (95% CI) | prompt tok | cached | $/run | $/correct | p50 s | p95 s | failures |
|---|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| gpt-4.1-mini | fanout | 8 | code_mode | 2 | 50% (9%-91%) | 9,332 | 55% | 0.00391 | 0.00781 | 11.4 | 30.5 | sandbox_error:1 |
| gpt-4.1-mini | fanout | 8 | eager | 2 | 0% (0%-66%) | 14,442 | 32% | 0.00606 | - | 17.3 | 26.6 | wrong_answer:2 |
| gpt-4.1-mini | fanout | 8 | tool_search | 2 | 0% (0%-66%) | 20,018 | 36% | 0.00774 | - | 16.6 | 30.0 | tool_error:1, wrong_answer:1 |
| gpt-4.1-mini | fanout | 120 | code_mode | 2 | 50% (9%-91%) | 4,509 | 37% | 0.00235 | 0.00470 | 11.0 | 15.9 | wrong_answer:1 |
| gpt-4.1-mini | fanout | 120 | eager | 2 | 0% (0%-66%) | 32,072 | 71% | 0.00716 | - | 10.7 | 15.8 | wrong_answer:2 |
| gpt-4.1-mini | fanout | 120 | tool_search | 2 | 0% (0%-66%) | 15,019 | 12% | 0.00729 | - | 18.3 | 22.6 | wrong_answer:2 |
| gpt-4.1-mini | multi | 8 | code_mode | 2 | 50% (9%-91%) | 16,179 | 68% | 0.00493 | 0.00986 | 18.7 | 32.2 | sandbox_error:1 |
| gpt-4.1-mini | multi | 8 | eager | 2 | 50% (9%-91%) | 10,760 | 48% | 0.00333 | 0.00666 | 10.1 | 10.9 | wrong_answer:1 |
| gpt-4.1-mini | multi | 8 | tool_search | 2 | 0% (0%-66%) | 42,664 | 74% | 0.00856 | - | 18.3 | 19.0 | tool_error:2 |
| gpt-4.1-mini | multi | 120 | code_mode | 2 | 0% (0%-66%) | 29,114 | 78% | 0.00723 | - | 33.0 | 34.2 | sandbox_error:1, wrong_tool:1 |
| gpt-4.1-mini | multi | 120 | eager | 2 | 100% (34%-100%) | 31,728 | 89% | 0.00476 | 0.00476 | 7.8 | 9.0 | - |
| gpt-4.1-mini | multi | 120 | tool_search | 2 | 0% (0%-66%) | 30,290 | 69% | 0.00651 | - | 10.9 | 16.7 | no_answer:1, wrong_tool:1 |
| gpt-4.1-mini | single | 8 | code_mode | 2 | 100% (34%-100%) | 1,448 | 0% | 0.00069 | 0.00069 | 3.3 | 3.8 | - |
| gpt-4.1-mini | single | 8 | eager | 2 | 100% (34%-100%) | 1,584 | 0% | 0.00069 | 0.00069 | 2.3 | 2.5 | - |
| gpt-4.1-mini | single | 8 | tool_search | 2 | 100% (34%-100%) | 1,046 | 0% | 0.00051 | 0.00051 | 2.6 | 2.6 | - |
| gpt-4.1-mini | single | 120 | code_mode | 2 | 100% (34%-100%) | 2,238 | 0% | 0.00112 | 0.00112 | 5.3 | 5.5 | - |
| gpt-4.1-mini | single | 120 | eager | 2 | 100% (34%-100%) | 13,338 | 71% | 0.00255 | 0.00255 | 2.2 | 2.6 | - |
| gpt-4.1-mini | single | 120 | tool_search | 2 | 100% (34%-100%) | 1,238 | 0% | 0.00058 | 0.00058 | 2.4 | 2.5 | - |

| model | shape | alternative | crossover tier (vs eager, cost) |
|---|---|---|---:|
| gpt-4.1-mini | fanout | tool_search | none |
| gpt-4.1-mini | fanout | code_mode | 120 |
| gpt-4.1-mini | multi | tool_search | none |
| gpt-4.1-mini | multi | code_mode | none |
| gpt-4.1-mini | single | tool_search | 8 |
| gpt-4.1-mini | single | code_mode | 120 |