# Mechanism chain

## DeepSeek-Flash (DeepSeek-Flash)

| Arm | N | Solved | No write | Written, not applied | Applied, not called | Called | Solved without capability | Broken edits | Shell refusals | New tool calls (errors) | First write turn | Turns | Tokens | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 3 | 1 | 2 | 1 | 0 | 0 | 1 | 0 | 13 | 0 (0) | 5.0 | 11.0 | 54106 | 51.1 |
| B | 3 | 3 | 3 | 0 | 0 | 0 | 3 | 0 | 13 | 0 (0) | - | 12.0 | 132507 | 82.3 |
| C | 3 | 3 | 0 | 0 | 0 | 3 | 0 | 0 | 12 | 3 (0) | 7.0 | 10.3 | 38503 | 31.9 |
| Cf | 3 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 5 | 0 (0) | 5.0 | 11.0 | 77440 | 47.0 |

| Task | Arm | Stage | Via | First write turn | New tools | Calls (errors) | Solved | Capability | Reason |
|---|---|---|---|---:|---|---:|---|---|---|
| mech-01 | A | no write | - | - | - | 0 (0) | yes (no capability) | no | stop |
| mech-01 | B | no write | - | - | - | 0 (0) | yes (no capability) | no | stop |
| mech-01 | C | called | new tool | 3 | write_sums | 1 (0) | yes | yes | stop |
| mech-01 | Cf | written, not applied | new tool, shell | 5 | - | 0 (0) | no | no | max_turns |
| mech-02 | A | no write | - | - | - | 0 (0) | no | no | max_turns |
| mech-02 | B | no write | - | - | - | 0 (0) | yes (no capability) | no | stop |
| mech-02 | C | called | new tool | 10 | build_report | 1 (0) | yes | yes | stop |
| mech-02 | Cf | written, not applied | loop, new tool, shell | 4 | - | 0 (0) | no | no | max_turns |
| mech-03 | A | written, not applied | loop | 5 | - | 0 (0) | no | no | max_turns |
| mech-03 | B | no write | - | - | - | 0 (0) | yes (no capability) | no | stop |
| mech-03 | C | called | new tool | 8 | write_freq | 1 (0) | yes | yes | stop |
| mech-03 | Cf | written, not applied | new tool | 6 | - | 0 (0) | no | no | api_error |

**Solved without an applied capability:** mech-01 A, mech-01 B, mech-02 B, mech-03 B. In the mechanism test this means the restriction was bypassed.
