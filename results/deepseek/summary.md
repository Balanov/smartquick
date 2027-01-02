# Pilot summary

## DeepSeek-Flash (DeepSeek-Flash)

| Arm | N | Solved | Light | Medium | Turns | Input tokens | Output tokens | Seconds | Tool calls | Edits p/t/l/tr | Broken | Notes | .sq mentions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| A | 16 | 16 (1.00) | 4/4 | 12/12 | 4.0 | 11295 | 1670 | 13.5 | 3.1 | 0/0/0/0 | 0 | 0 | 0 |
| B | 16 | 16 (1.00) | 4/4 | 12/12 | 5.9 | 27318 | 2459 | 19.3 | 6.6 | 0/0/0/0 | 0 | 0 | 4 |
| C | 16 | 15 (0.94) | 4/4 | 11/12 | 3.8 | 12080 | 1769 | 13.6 | 2.8 | 0/0/0/0 | 0 | 0 | 1 |

| Comparison | Pairs | First only | Second only | McNemar p | Token diff (95% CI) | Time diff, s (95% CI) |
|---|---:|---:|---:|---:|---|---|
| A vs C | 16 | 1 | 0 | 1.000 | 884 (-4348, 8255) | 0.1 (-3.0, 3.9) |
| A vs B | 16 | 0 | 0 | 1.000 | 16811 (9107, 25415) | 5.8 (2.3, 9.8) |
| B vs C | 16 | 1 | 0 | 1.000 | -15927 (-24962, -8156) | -5.6 (-9.9, -2.1) |
