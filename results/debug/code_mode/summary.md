| model | shape | tier | arch | n | accuracy (95% CI) | prompt tok | cached | $/run | $/correct | p50 s | p95 s | failures |
|---|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| gpt-4.1-mini | fanout | 8 | code_mode | 2 | 50% (9%-91%) | 11,506 | 56% | 0.00472 | 0.00944 | 25.1 | 32.9 | wrong_answer:1 |
| gpt-4.1-mini | fanout | 120 | code_mode | 2 | 100% (34%-100%) | 6,408 | 48% | 0.00294 | 0.00294 | 12.2 | 31.2 | - |
| gpt-4.1-mini | multi | 8 | code_mode | 2 | 0% (0%-66%) | 23,322 | 71% | 0.00611 | - | 28.4 | 38.8 | no_answer:2 |
| gpt-4.1-mini | multi | 120 | code_mode | 2 | 0% (0%-66%) | 12,844 | 54% | 0.00394 | - | 8.9 | 29.5 | no_answer:1, wrong_answer:1 |

| model | shape | alternative | crossover tier (vs eager, cost) |
|---|---|---|---:|
| gpt-4.1-mini | fanout | tool_search | none |
| gpt-4.1-mini | fanout | code_mode | none |
| gpt-4.1-mini | multi | tool_search | none |
| gpt-4.1-mini | multi | code_mode | none |