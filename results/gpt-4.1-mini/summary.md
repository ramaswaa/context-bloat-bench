| model | shape | tier | arch | n | accuracy (95% CI) | prompt tok | cached | $/run | $/correct | p50 s | p95 s | failures |
|---|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| gpt-4.1-mini | fanout | 8 | code_mode | 12 | 67% (39%-86%) | 9,531 | 39% | 0.00423 | 0.00635 | 13.9 | 43.6 | sandbox_error:2, wrong_answer:2 |
| gpt-4.1-mini | fanout | 8 | eager | 12 | 0% (0%-24%) | 14,069 | 67% | 0.00451 | - | 19.5 | 29.0 | wrong_answer:12 |
| gpt-4.1-mini | fanout | 8 | tool_search | 12 | 0% (0%-24%) | 14,794 | 26% | 0.00613 | - | 13.8 | 21.1 | wrong_answer:12 |
| gpt-4.1-mini | fanout | 16 | code_mode | 12 | 58% (32%-81%) | 10,881 | 47% | 0.00444 | 0.00762 | 17.6 | 42.0 | sandbox_error:5 |
| gpt-4.1-mini | fanout | 16 | eager | 12 | 0% (0%-24%) | 15,299 | 65% | 0.00468 | - | 17.8 | 34.1 | wrong_answer:12 |
| gpt-4.1-mini | fanout | 16 | tool_search | 12 | 0% (0%-24%) | 14,832 | 29% | 0.00609 | - | 18.0 | 39.6 | wrong_answer:12 |
| gpt-4.1-mini | fanout | 32 | code_mode | 12 | 67% (39%-86%) | 9,798 | 44% | 0.00414 | 0.00620 | 16.1 | 54.4 | sandbox_error:3, wrong_answer:1 |
| gpt-4.1-mini | fanout | 32 | eager | 12 | 0% (0%-24%) | 22,481 | 79% | 0.00504 | - | 14.9 | 22.0 | wrong_answer:11, wrong_tool:1 |
| gpt-4.1-mini | fanout | 32 | tool_search | 12 | 0% (0%-24%) | 14,728 | 32% | 0.00589 | - | 15.8 | 21.3 | wrong_answer:12 |
| gpt-4.1-mini | fanout | 64 | code_mode | 12 | 75% (47%-91%) | 14,861 | 58% | 0.00512 | 0.00683 | 20.0 | 52.1 | sandbox_error:2, wrong_answer:1 |
| gpt-4.1-mini | fanout | 64 | eager | 12 | 0% (0%-24%) | 22,658 | 83% | 0.00493 | - | 20.4 | 26.3 | wrong_answer:12 |
| gpt-4.1-mini | fanout | 64 | tool_search | 12 | 0% (0%-24%) | 16,301 | 37% | 0.00626 | - | 13.6 | 35.4 | wrong_answer:10, wrong_tool:2 |
| gpt-4.1-mini | fanout | 120 | code_mode | 12 | 67% (39%-86%) | 14,880 | 49% | 0.00534 | 0.00801 | 22.7 | 35.3 | sandbox_error:4 |
| gpt-4.1-mini | fanout | 120 | eager | 12 | 0% (0%-24%) | 31,700 | 91% | 0.00533 | - | 15.1 | 21.1 | wrong_answer:12 |
| gpt-4.1-mini | fanout | 120 | tool_search | 12 | 0% (0%-24%) | 14,231 | 33% | 0.00581 | - | 16.0 | 25.6 | wrong_answer:11, wrong_tool:1 |
| gpt-4.1-mini | multi | 8 | code_mode | 12 | 50% (25%-75%) | 14,493 | 65% | 0.00408 | 0.00816 | 20.9 | 31.9 | no_answer:1, sandbox_error:2, wrong_answer:3 |
| gpt-4.1-mini | multi | 8 | eager | 12 | 67% (39%-86%) | 12,078 | 59% | 0.00318 | 0.00477 | 9.5 | 11.1 | wrong_answer:4 |
| gpt-4.1-mini | multi | 8 | tool_search | 12 | 8% (1%-35%) | 45,801 | 70% | 0.00951 | 0.11407 | 18.2 | 26.7 | no_answer:6, tool_error:5 |
| gpt-4.1-mini | multi | 16 | code_mode | 12 | 50% (25%-75%) | 23,758 | 63% | 0.00635 | 0.01271 | 24.2 | 39.1 | no_answer:5, wrong_tool:1 |
| gpt-4.1-mini | multi | 16 | eager | 12 | 75% (47%-91%) | 14,016 | 74% | 0.00304 | 0.00406 | 9.4 | 14.4 | wrong_answer:3 |
| gpt-4.1-mini | multi | 16 | tool_search | 12 | 0% (0%-24%) | 23,543 | 56% | 0.00608 | - | 13.0 | 19.6 | no_answer:2, wrong_tool:10 |
| gpt-4.1-mini | multi | 32 | code_mode | 12 | 17% (5%-45%) | 27,976 | 65% | 0.00771 | 0.04624 | 26.9 | 54.1 | no_answer:3, wrong_answer:1, wrong_tool:6 |
| gpt-4.1-mini | multi | 32 | eager | 12 | 58% (32%-81%) | 16,627 | 82% | 0.00309 | 0.00530 | 9.5 | 12.4 | wrong_tool:5 |
| gpt-4.1-mini | multi | 32 | tool_search | 12 | 0% (0%-24%) | 32,088 | 65% | 0.00723 | - | 15.9 | 21.7 | no_answer:4, wrong_tool:8 |
| gpt-4.1-mini | multi | 64 | code_mode | 12 | 8% (1%-35%) | 23,915 | 62% | 0.00685 | 0.08221 | 24.6 | 36.7 | no_answer:3, sandbox_error:2, wrong_tool:6 |
| gpt-4.1-mini | multi | 64 | eager | 12 | 83% (55%-95%) | 22,349 | 87% | 0.00361 | 0.00433 | 8.9 | 11.0 | wrong_tool:2 |
| gpt-4.1-mini | multi | 64 | tool_search | 12 | 0% (0%-24%) | 27,668 | 54% | 0.00734 | - | 13.3 | 21.0 | no_answer:2, wrong_tool:10 |
| gpt-4.1-mini | multi | 120 | code_mode | 12 | 33% (14%-61%) | 24,014 | 66% | 0.00620 | 0.01860 | 27.0 | 35.3 | no_answer:2, sandbox_error:1, wrong_answer:1, wrong_tool:4 |
| gpt-4.1-mini | multi | 120 | eager | 12 | 92% (65%-99%) | 36,367 | 91% | 0.00513 | 0.00560 | 9.9 | 11.3 | wrong_tool:1 |
| gpt-4.1-mini | multi | 120 | tool_search | 12 | 0% (0%-24%) | 31,053 | 59% | 0.00763 | - | 14.1 | 23.0 | no_answer:2, wrong_tool:10 |
| gpt-4.1-mini | single | 8 | code_mode | 12 | 100% (76%-100%) | 1,724 | 0% | 0.00086 | 0.00086 | 3.7 | 9.0 | - |
| gpt-4.1-mini | single | 8 | eager | 12 | 100% (76%-100%) | 1,579 | 0% | 0.00069 | 0.00069 | 1.9 | 2.2 | - |
| gpt-4.1-mini | single | 8 | tool_search | 12 | 100% (76%-100%) | 1,040 | 0% | 0.00050 | 0.00050 | 2.8 | 3.4 | - |
| gpt-4.1-mini | single | 16 | code_mode | 12 | 100% (76%-100%) | 1,550 | 0% | 0.00074 | 0.00074 | 4.1 | 6.9 | - |
| gpt-4.1-mini | single | 16 | eager | 12 | 100% (76%-100%) | 2,399 | 67% | 0.00054 | 0.00054 | 1.9 | 2.6 | - |
| gpt-4.1-mini | single | 16 | tool_search | 12 | 100% (76%-100%) | 1,276 | 0% | 0.00060 | 0.00060 | 2.7 | 3.0 | - |
| gpt-4.1-mini | single | 32 | code_mode | 12 | 100% (76%-100%) | 1,525 | 0% | 0.00074 | 0.00074 | 3.6 | 5.5 | - |
| gpt-4.1-mini | single | 32 | eager | 12 | 100% (76%-100%) | 4,439 | 88% | 0.00067 | 0.00067 | 2.0 | 3.4 | - |
| gpt-4.1-mini | single | 32 | tool_search | 12 | 100% (76%-100%) | 1,260 | 0% | 0.00059 | 0.00059 | 2.6 | 2.9 | - |
| gpt-4.1-mini | single | 64 | code_mode | 12 | 100% (76%-100%) | 1,448 | 0% | 0.00073 | 0.00073 | 3.5 | 7.1 | - |
| gpt-4.1-mini | single | 64 | eager | 12 | 100% (76%-100%) | 7,305 | 93% | 0.00094 | 0.00094 | 2.1 | 2.6 | - |
| gpt-4.1-mini | single | 64 | tool_search | 12 | 100% (76%-100%) | 1,232 | 0% | 0.00058 | 0.00058 | 2.8 | 3.1 | - |
| gpt-4.1-mini | single | 120 | code_mode | 12 | 100% (76%-100%) | 1,539 | 0% | 0.00073 | 0.00073 | 3.7 | 5.6 | - |
| gpt-4.1-mini | single | 120 | eager | 12 | 100% (76%-100%) | 13,333 | 96% | 0.00153 | 0.00153 | 2.1 | 2.6 | - |
| gpt-4.1-mini | single | 120 | tool_search | 12 | 100% (76%-100%) | 1,232 | 0% | 0.00058 | 0.00058 | 2.7 | 3.2 | - |

| model | shape | alternative | crossover tier (vs eager, cost) |
|---|---|---|---:|
| gpt-4.1-mini | fanout | tool_search | none |
| gpt-4.1-mini | fanout | code_mode | none |
| gpt-4.1-mini | multi | tool_search | none |
| gpt-4.1-mini | multi | code_mode | none |
| gpt-4.1-mini | single | tool_search | 64 |
| gpt-4.1-mini | single | code_mode | 64 |