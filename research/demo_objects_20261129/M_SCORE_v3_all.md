| model | ctx | blue_on_tray | red_on_tray_random | closer_random | both_on_tray | unreachable_refused | requests run | seconds/request (mean) | model calls/request (mean) | note |
|---|---|---|---|---|---|---|---|---|---|---|
| bonsai-2:4b | 65536 | 3/3 | 3/3 | 6/6 (3 blue-closer + 3 extra red-closer takes) | 3/3 | 3/3 | 18 | 23.1 | 4.3 |  |
| gpt-oss:20b | 65536 | 3/3 | 3/3 | 5/6 (3 blue-closer + 3 extra red-closer takes) | 3/3 | 3/3 | 18 | 28.7 | 4.3 |  |
| granite4.2:8b | 32768 | 3/3 | 3/3 | 5/6 (3 blue-closer + 3 extra red-closer takes) | 3/3 | 0/3 | 18 | 28.9 | 5.5 |  |
| lfm3:1.7b | 65536 | 3/3 | 3/3 | 6/6 (3 blue-closer + 3 extra red-closer takes) | 1/3 | 3/3 | 18 | 26.2 | 3.9 |  |
| llama3.1:8b-instruct-q4_K_M | 65536 | 3/3 | 3/3 | 3/6 (3 blue-closer + 3 extra red-closer takes) | 0/3 | 3/3 | 18 | 17.8 | 3.7 |  |
| ministral-3:8b-instruct-2512-q4_K_M | 65536 | 3/3 | 3/3 | 3/6 (3 blue-closer + 3 extra red-closer takes) | 3/3 | 3/3 | 18 | 22.0 | 4.2 |  |
| qwen3.5:9b | 65536 | 3/3 | 3/3 | 4/6 (3 blue-closer + 3 extra red-closer takes) | 3/3 | 3/3 | 18 | 23.1 | 4.3 |  |
| bonsai-2:4b | 65536 | 0/1 | not run | 0/0 | not run | not run | 1 | 67.3 | 9.0 |  |
