| model | shape | tier | arch | n | accuracy (95% CI) | prompt tok | cached | $/run | $/correct | p50 s | p95 s | failures |
|---|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| gpt-4.1-mini | multi | 8 | code_mode | 12 | 50% (25%-75%) | 7,469 | 50% | 0.00275 | 0.00550 | 14.4 | 34.0 | sandbox_error:2, wrong_answer:4 |
| gpt-4.1-mini | multi | 8 | eager | 12 | 67% (39%-86%) | 12,376 | 46% | 0.00374 | 0.00561 | 11.7 | 14.7 | wrong_answer:4 |
| gpt-4.1-mini | multi | 8 | tool_search | 12 | 58% (32%-81%) | 24,809 | 60% | 0.00614 | 0.01052 | 14.0 | 74.3 | wrong_answer:5 |
| gpt-4.1-mini | multi | 16 | code_mode | 12 | 33% (14%-61%) | 11,376 | 59% | 0.00358 | 0.01075 | 13.1 | 37.3 | no_answer:2, sandbox_error:2, wrong_answer:4 |
| gpt-4.1-mini | multi | 16 | eager | 12 | 83% (55%-95%) | 13,650 | 70% | 0.00310 | 0.00372 | 8.4 | 12.6 | wrong_answer:2 |
| gpt-4.1-mini | multi | 16 | tool_search | 12 | 50% (25%-75%) | 16,814 | 51% | 0.00476 | 0.00951 | 12.1 | 17.3 | tool_error:2, wrong_answer:4 |
| gpt-4.1-mini | multi | 32 | code_mode | 12 | 8% (1%-35%) | 12,630 | 55% | 0.00390 | 0.04681 | 18.6 | 34.3 | no_answer:3, sandbox_error:3, wrong_answer:5 |
| gpt-4.1-mini | multi | 32 | eager | 12 | 67% (39%-86%) | 19,740 | 81% | 0.00361 | 0.00542 | 9.5 | 15.2 | wrong_answer:3, wrong_tool:1 |
| gpt-4.1-mini | multi | 32 | tool_search | 12 | 33% (14%-61%) | 22,547 | 61% | 0.00552 | 0.01657 | 16.8 | 30.7 | no_answer:2, tool_error:1, wrong_answer:2, wrong_tool:3 |
| gpt-4.1-mini | multi | 64 | code_mode | 12 | 25% (9%-53%) | 13,762 | 58% | 0.00393 | 0.01573 | 15.0 | 29.2 | no_answer:2, sandbox_error:1, wrong_answer:3, wrong_tool:3 |
| gpt-4.1-mini | multi | 64 | eager | 12 | 67% (39%-86%) | 29,342 | 82% | 0.00509 | 0.00764 | 10.7 | 18.3 | wrong_answer:3, wrong_tool:1 |
| gpt-4.1-mini | multi | 64 | tool_search | 12 | 17% (5%-45%) | 19,768 | 57% | 0.00514 | 0.03084 | 11.6 | 27.3 | no_answer:1, tool_error:1, wrong_answer:6, wrong_tool:2 |
| gpt-4.1-mini | multi | 120 | code_mode | 12 | 25% (9%-53%) | 15,189 | 61% | 0.00442 | 0.01770 | 17.1 | 34.8 | no_answer:2, sandbox_error:1, wrong_answer:4, wrong_tool:2 |
| gpt-4.1-mini | multi | 120 | eager | 12 | 58% (32%-81%) | 42,157 | 89% | 0.00613 | 0.01052 | 11.0 | 18.2 | wrong_answer:5 |
| gpt-4.1-mini | multi | 120 | tool_search | 12 | 42% (19%-68%) | 24,498 | 56% | 0.00633 | 0.01518 | 14.2 | 30.5 | tool_error:2, wrong_answer:3, wrong_tool:2 |

| model | shape | alternative | crossover tier (vs eager, cost) |
|---|---|---|---:|
| gpt-4.1-mini | multi | tool_search | none |
| gpt-4.1-mini | multi | code_mode | 120 |