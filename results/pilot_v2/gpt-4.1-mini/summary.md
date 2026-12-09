| model | shape | tier | arch | n | accuracy (95% CI) | prompt tok | cached | $/run | $/correct | p50 s | p95 s | failures |
|---|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| gpt-4.1-mini | fanout | 8 | code_mode | 2 | 100% (34%-100%) | 13,092 | 56% | 0.00499 | 0.00499 | 14.1 | 38.5 | - |
| gpt-4.1-mini | fanout | 8 | eager | 2 | 0% (0%-66%) | 13,826 | 59% | 0.00528 | - | 28.6 | 33.0 | wrong_answer:2 |
| gpt-4.1-mini | fanout | 8 | tool_search | 2 | 0% (0%-66%) | 14,444 | 32% | 0.00566 | - | 12.7 | 18.7 | wrong_answer:2 |
| gpt-4.1-mini | fanout | 120 | code_mode | 2 | 50% (9%-91%) | 2,846 | 27% | 0.00168 | 0.00337 | 9.7 | 11.1 | wrong_answer:1 |
| gpt-4.1-mini | fanout | 120 | eager | 2 | 0% (0%-66%) | 24,936 | 66% | 0.00626 | - | 14.6 | 20.3 | wrong_answer:2 |
| gpt-4.1-mini | fanout | 120 | tool_search | 2 | 0% (0%-66%) | 14,380 | 32% | 0.00620 | - | 12.5 | 26.2 | wrong_answer:2 |
| gpt-4.1-mini | multi | 8 | code_mode | 2 | 0% (0%-66%) | 11,321 | 40% | 0.00452 | - | 16.5 | 28.5 | no_answer:1, wrong_answer:1 |
| gpt-4.1-mini | multi | 8 | eager | 2 | 50% (9%-91%) | 9,944 | 63% | 0.00257 | 0.00514 | 8.4 | 9.8 | wrong_answer:1 |
| gpt-4.1-mini | multi | 8 | tool_search | 2 | 0% (0%-66%) | 27,708 | 60% | 0.00686 | - | 16.1 | 18.0 | no_answer:1, tool_error:1 |
| gpt-4.1-mini | multi | 120 | code_mode | 2 | 0% (0%-66%) | 23,199 | 60% | 0.00601 | - | 17.8 | 21.6 | no_answer:2 |
| gpt-4.1-mini | multi | 120 | eager | 2 | 50% (9%-91%) | 22,101 | 85% | 0.00370 | 0.00740 | 8.6 | 10.9 | wrong_tool:1 |
| gpt-4.1-mini | multi | 120 | tool_search | 2 | 0% (0%-66%) | 19,358 | 50% | 0.00539 | - | 11.7 | 13.4 | wrong_tool:2 |
| gpt-4.1-mini | single | 8 | code_mode | 2 | 100% (34%-100%) | 1,303 | 0% | 0.00062 | 0.00062 | 3.7 | 4.2 | - |
| gpt-4.1-mini | single | 8 | eager | 2 | 100% (34%-100%) | 1,174 | 0% | 0.00053 | 0.00053 | 2.0 | 2.1 | - |
| gpt-4.1-mini | single | 8 | tool_search | 2 | 100% (34%-100%) | 1,218 | 0% | 0.00058 | 0.00058 | 2.7 | 3.1 | - |
| gpt-4.1-mini | single | 120 | code_mode | 2 | 100% (34%-100%) | 1,110 | 0% | 0.00055 | 0.00055 | 3.0 | 3.2 | - |
| gpt-4.1-mini | single | 120 | eager | 2 | 100% (34%-100%) | 8,580 | 70% | 0.00168 | 0.00168 | 2.7 | 2.8 | - |
| gpt-4.1-mini | single | 120 | tool_search | 2 | 100% (34%-100%) | 1,072 | 0% | 0.00052 | 0.00052 | 2.6 | 2.8 | - |

| model | shape | alternative | crossover tier (vs eager, cost) |
|---|---|---|---:|
| gpt-4.1-mini | fanout | tool_search | none |
| gpt-4.1-mini | fanout | code_mode | 120 |
| gpt-4.1-mini | multi | tool_search | none |
| gpt-4.1-mini | multi | code_mode | none |
| gpt-4.1-mini | single | tool_search | 120 |
| gpt-4.1-mini | single | code_mode | 120 |