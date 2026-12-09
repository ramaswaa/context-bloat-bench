| model | shape | tier | arch | n | accuracy (95% CI) | prompt tok | cached | $/run | $/correct | p50 s | p95 s | failures |
|---|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| gpt-4.1-mini | fanout | 8 | code_mode | 2 | 100% (34%-100%) | 2,250 | 0% | 0.00170 | 0.00170 | 9.9 | 12.7 | - |
| gpt-4.1-mini | fanout | 8 | eager | 2 | 0% (0%-66%) | 13,826 | 12% | 0.00656 | - | 16.0 | 31.3 | wrong_answer:2 |
| gpt-4.1-mini | fanout | 8 | tool_search | 2 | 0% (0%-66%) | 14,395 | 32% | 0.00562 | - | 12.2 | 23.3 | wrong_answer:2 |
| gpt-4.1-mini | fanout | 128 | code_mode | 2 | 0% (0%-66%) | 23,720 | 70% | 0.00725 | - | 37.5 | 49.3 | no_answer:1, sandbox_error:1 |
| gpt-4.1-mini | fanout | 128 | eager | 2 | 0% (0%-66%) | 0 | 0% | 0.00000 | - | 0.3 | 0.3 | infra_error:2 |
| gpt-4.1-mini | fanout | 128 | tool_search | 2 | 0% (0%-66%) | 14,257 | 31% | 0.00581 | - | 15.2 | 17.2 | wrong_answer:2 |
| gpt-4.1-mini | multi | 8 | code_mode | 2 | 0% (0%-66%) | 14,696 | 67% | 0.00461 | - | 17.5 | 33.8 | no_answer:1, wrong_answer:1 |
| gpt-4.1-mini | multi | 8 | eager | 2 | 50% (9%-91%) | 9,868 | 49% | 0.00302 | 0.00604 | 10.0 | 11.8 | wrong_answer:1 |
| gpt-4.1-mini | multi | 8 | tool_search | 2 | 50% (9%-91%) | 41,623 | 58% | 0.01039 | 0.02078 | 19.4 | 25.0 | no_answer:1 |
| gpt-4.1-mini | multi | 128 | code_mode | 2 | 0% (0%-66%) | 14,910 | 49% | 0.00525 | - | 24.6 | 28.0 | no_answer:1, wrong_tool:1 |
| gpt-4.1-mini | multi | 128 | eager | 2 | 0% (0%-66%) | 0 | 0% | 0.00000 | - | 0.3 | 0.3 | infra_error:2 |
| gpt-4.1-mini | multi | 128 | tool_search | 2 | 0% (0%-66%) | 36,635 | 50% | 0.01018 | - | 17.4 | 20.3 | no_answer:1, wrong_tool:1 |
| gpt-4.1-mini | single | 8 | code_mode | 2 | 100% (34%-100%) | 1,510 | 0% | 0.00073 | 0.00073 | 3.3 | 4.5 | - |
| gpt-4.1-mini | single | 8 | eager | 2 | 100% (34%-100%) | 1,174 | 0% | 0.00053 | 0.00053 | 3.1 | 3.6 | - |
| gpt-4.1-mini | single | 8 | tool_search | 2 | 100% (34%-100%) | 1,218 | 0% | 0.00058 | 0.00058 | 2.6 | 3.6 | - |
| gpt-4.1-mini | single | 128 | code_mode | 2 | 100% (34%-100%) | 1,768 | 0% | 0.00088 | 0.00088 | 3.9 | 6.9 | - |
| gpt-4.1-mini | single | 128 | eager | 2 | 0% (0%-66%) | 0 | 0% | 0.00000 | - | 0.2 | 0.3 | infra_error:2 |
| gpt-4.1-mini | single | 128 | tool_search | 2 | 100% (34%-100%) | 1,070 | 0% | 0.00052 | 0.00052 | 2.5 | 3.2 | - |

| model | shape | alternative | crossover tier (vs eager, cost) |
|---|---|---|---:|
| gpt-4.1-mini | fanout | tool_search | none |
| gpt-4.1-mini | fanout | code_mode | none |
| gpt-4.1-mini | multi | tool_search | none |
| gpt-4.1-mini | multi | code_mode | none |
| gpt-4.1-mini | single | tool_search | none |
| gpt-4.1-mini | single | code_mode | none |