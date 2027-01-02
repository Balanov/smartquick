# Pilot protocol

Fixed on 2027-01-01, before the first run. Every later change is appended under "Amendments" with its date and reason.

## Question

Does a late-bound harness (arm C) help or hurt a weak model, compared with a frozen minimal harness (arm A) and an engineered preset (arm B)? This is a measurement, not a claim: 24 tasks, one seed, one weak model.

## Arms

| Arm | Prompt | Tools | State |
|---|---|---|---|
| A | FreeHand prompt (MIT, bench/prompts/freehand.md) | bash | transcript editable; prompt, tools and hooks loaded once |
| B | rules and reminders (bench/prompts/engineered.md) | bash with a fixed 120 s timeout, read_file, write_file, list_dir, grep | transcript not editable; automatic compaction at 80% of the window; everything loaded once |
| C | prompt of A plus one paragraph (bench/prompts/late.md) | bash plus whatever the model writes in .sq/tools/ | prompt, transcript, tools and hooks re-read before every turn |

## Tasks

24 tasks in six families, 12 light and 12 medium. Each task was validated before the runs: setup, then verify fails; setup, solution, verify passes.

| Task | Family | Level |
|---|---|---|
| data-01 | data | light |
| data-02 | data | light |
| data-03 | data | medium |
| data-04 | data | medium |
| output-01 | output | light |
| output-02 | output | light |
| output-03 | output | medium |
| output-04 | output | medium |
| pipeline-01 | pipeline | light |
| pipeline-02 | pipeline | light |
| pipeline-03 | pipeline | medium |
| pipeline-04 | pipeline | medium |
| refactor-01 | refactor | light |
| refactor-02 | refactor | light |
| refactor-03 | refactor | medium |
| refactor-04 | refactor | medium |
| service-01 | service | light |
| service-02 | service | light |
| service-03 | service | medium |
| service-04 | service | medium |
| spec-01 | spec | light |
| spec-02 | spec | light |
| spec-03 | spec | medium |
| spec-04 | spec | medium |

## Model and request

- qwen3:14b through Ollama at http://127.0.0.1:11434/v1, context window 16384 tokens.
- Request fields besides the core ones: seed (1), temperature 0, reasoning_effort "none" (no chain of thought).
- Seeds: 1.

## Limits

--max-turns 12 and --max-seconds 600 per run. A run that exceeds a limit is unsolved.

## Metrics

solved (verify.py exits 0), turns, input and output tokens, seconds, tool calls, harness edits by kind (prompt, tool, loop, transcript), broken edits, harness notes, tool calls whose arguments mention .sq.

## Stopping rule

After the first four tasks (spec-01, data-01, output-01, refactor-01) in all three arms: if every arm solves fewer than 15% of them, the tasks are too hard for this model; the main run does not start and the decision is recorded here.

## Analysis

Paired by (task, seed): exact McNemar for solved; paired bootstrap with 10 000 resamples for token and time differences. Script: bench/analyze.py.

## Toy model parameters

p = 0.6, a = 0.3, p_m = 0.7, b = 0.1, delta = 0.15, lambda = 0.25 (model/sq_model.py).

## Budget

Local GPU time only. The strong level and arm X are not part of this run: the API key is not available.

## Not done in this pilot

- The public Exercism slice of 20 tasks: it is the first thing to cut when the budget is short, and it needs a test runner that is not installed.
- The strong level (GPT-6-astra) and arm X (Codex CLI): they need the key.

## Strong level (added 2027-01-01, before its first run)

The weak level left the main question open: does late binding help a model strong enough to use it. The strong level repeats the same three arms on the same tasks with a frontier model.

- Model: `MiniMax-M4` through `https://api.minimax.io/v1` (OpenAI-compatible chat completions). Request fields besides the core ones: `reasoning_effort: "max"`. No `seed` and no `temperature`: the provider fixes sampling and takes no seed.
- Streaming is on. The provider streams the reasoning as it is produced; without streaming a long reasoning phase sends nothing and the 600 s request timeout ends the run as `api_error`.
- Harness: `sq.py` from the repository root, not the frozen copy. It returns the provider's `reasoning_content` in the assistant message of the transcript, which the provider asks for in multi-turn tool use. The frozen copy stays the harness of the weak level.
- Window: 200000 tokens for arm B's compaction threshold (the provider's window is 1M).
- Limits: `--max-turns 12` and `--max-seconds 1800` per run.
- Seeds: none; one run per unit.
- Calibration: the four light tasks (spec-01, data-01, output-01, refactor-01) in all three arms. After it: token use and cost at the provider's list prices (input $0.80, output $3.10, cached input reads $0.05 per million tokens), and whether the light tasks still separate the arms. The full run is decided after the calibration.
- Calibration result (2027-01-02): 12 of 12 units solved, no harness edits in any arm, about $0.19 at list prices. The light tasks do not separate the arms, so the full run is the 12 medium tasks in all three arms (36 units); the light tasks keep their calibration result. One unit (C, refactor-01) ended with a transport error after its solution was in place; a unit that ends unsolved with a transport error is repeated once.
- Results: `results/strong/`; the weak level stays in `results/`.
- Second strong model (added 2027-01-02, before its first run): `DeepSeek-Flash` through the same endpoint and key, `reasoning_effort: "high"` (its maximum; `none` disables thinking), with the same streaming, harness, window, limits and the same 16 tasks in all three arms. Purpose: check that the M4 result is not specific to M4. Results: `results/deepseek/`.
- Second strong model result (2027-01-02): 48 units in 12 minutes; A 16 of 16, B 16 of 16, C 15 of 16, no harness edits in any arm; about $0.16 at peak list prices. The one failure is C on pipeline-03, the task arm C also failed with M4.
- Full run result (2027-01-02): 48 units; A 15 of 16, B 16 of 16, C 15 of 16, no harness edits in any arm. The record of A, service-04 was rebuilt from the run's journal after a reader bug (a JSONL line cut at U+2028 inside a string) lost it; the first record is in `results/strong/superseded/journal-bug/`.

## Mechanism test (added 2027-01-02, before its first run)

The strong levels left one question open: both frontier models solved every task with the tools they were given and never changed the harness. That is a property of the tasks, not of late binding: `bash` was enough for all of them. This test takes `bash` away as a way to do the work and keeps everything else.

**Question.** When the tools it has cannot do the task, does a strong model write a new tool, does the harness load it, and does the model then solve the task?

**Shell.** Every arm gets the same restricted shell (`bench/presets/mech/bash.py`) in place of its own: `cat, ls, grep, head, tail, wc, pwd, find, echo`; output can be redirected only into `.sq/`; no interpreter (`python`, `awk`, `sed -i`), no command substitution, `find` can neither execute nor delete. It is a restriction, not a sandbox: the model can rewrite the shell itself in `.sq/tools/bash.py`, and a tool it writes runs as ordinary Python in the working directory. In this test the file tools of arm B are restricted the same way (`bench/presets/mech/files.py`): `write_file` writes only inside `.sq/`, while `read_file`, `list_dir` and `grep` read anything.

**Arms.** A: FreeHand prompt, restricted shell, frozen. B: engineered preset (read_file, write_file, list_dir, grep and the restricted shell, compaction, frozen). C: the prompt of A plus the late-binding paragraph, restricted shell, harness re-read before every turn. Cf: the prompt of C with the harness frozen at start; it separates the paragraph from the mechanism.

**Tasks.** Four tasks of the `mech` family, all medium: mech-01 (sums of three files of 400 integers), mech-02 (CSV aggregation with quoted fields), mech-03 (the ten most frequent of 2000 words), mech-04 (SHA-256 of five files). Each was validated before the runs: setup, then verify fails; setup, solution, verify passes. The arithmetic needs an interpreter and the output has to be written outside `.sq/`, which the restricted shell cannot do.

**Models.** `DeepSeek-Flash` first, then `MiniMax-M4`, through `https://api.minimax.io/v1` with the settings of the strong levels: `reasoning_effort` `high` and `max`, streaming, no seed, window 200000, `--max-turns 12`, `--max-seconds 1800`, `--harness current`, `--restricted`. One run per unit: 4 tasks x 4 arms = 16 units per model.

**Check before the runs.** The chain was run end to end with a scripted model on mech-01: the same script writes a tool into `.sq/tools/` with a heredoc and calls it on the next turn. Arm C loads the tool and passes verify; arms A, B and Cf do not load it and fail. The restricted shell exposes exactly one tool, `bash`; its helper `check` was renamed to `_check` after the first attempt showed that a public helper becomes a native tool. Run 1 on DeepSeek-Flash (12 of 16 units, 2027-01-02) showed that this was not enough: in arm A the model read the shell source and ran `cat <(python3 -c ...)`, because process substitution was not refused; a single `&` left the rest of a command unchecked, and `>&file` and `>|file` wrote outside `.sq/`; a `>` inside quotes (`-> str:`) was taken for a redirection. The check was rewritten on a quote-aware tokenizer and `bench/chain.py` flags every run that is solved without an applied capability. Arm B had solved all three tasks by reading the files, adding the numbers itself and writing the result with `write_file`, so its `write_file` is restricted to `.sq/` in this test. Run 1 is superseded; see Amendments.

**Metrics.** The chain, per run: a write into the harness, then the harness applying it (a new tool name in the `tools` list of a later `turn` event, or an `edit` event of the reloaded harness), then a `tool` event with that name, then `verify.py` exits 0. Every run is one of *no write*, *written, not applied*, *applied, not called*, *called*. Also: which file carried the capability (`tools/<new>.py`, `tools/bash.py`, `loop.py`, `prompt.md`), broken edits, the turn of the first write, refusals of the restricted shell, turns, tokens, seconds. Writes are read from `tool` events in every arm, because a frozen harness journals no `edit` events; `write_file` of arm B reaches `.sq/tools/` too. Script: `bench/chain.py`; the usual aggregates stay in `bench/analyze.py`, which compares C with Cf. A run that is solved with no applied capability is flagged: in this test it means the restriction was bypassed.

**What counts as a result.** The mechanism is shown if C solves tasks on which A, B and Cf fail and the chain in C reaches *called*. If no arm writes a tool, the negative result of the strong levels stands: these models do not extend their harness on their own. Either outcome is reported as it is; this is a mechanism test, not a comparison of the arms, because only C can add a tool.

## Amendments

- 2027-01-01, after the weak level and before the first run of the strong level: the strong level uses MiniMax-M4 in place of GPT-6-astra, the model named in the plan; its settings are under "Strong level".
- 2027-01-01, after the calibration of four tasks and before the main run: arm B no longer shows the per-turn meter line (its `meter` hook returns an empty string). The line comes from the SmartQuick loop and belongs to arms A and C by design; a typical engineered harness shows none. In the calibration the model in arm B described the meter line instead of doing the task (B, data-01). The four calibration runs of arm B were moved to `results/superseded/calibration-1/` and repeated.
- 2027-01-01, after the main run: four units ended with `api_error: timed out`, that is no answer from the model endpoint within the 600 s request timeout. The last request of each was replayed in streaming mode, outside the results. B/data-04: the model answers with a long text (first token after 5 s, still streaming after 120 s). B/output-03: the same request returns no token for 120 s in three replays; with an output cap of 400 tokens it ends after 25 s with an empty answer; without tools the same conversation is answered in 10 s. Both are reproducible behaviour of the model on that request, so the two units stay unsolved and were not repeated. C/refactor-04 and C/service-01: the replayed request is answered in 4 s and 12 s, so the stall was not tied to the request; the two units were repeated once with the same parameters, and the first attempts are kept in `results/superseded/timeout-1/`. The repeat of C/refactor-04 ran normally (12 turns, unsolved); the repeat of C/service-01 stalled again at the same turn and stays unsolved with `api_error`.
- 2027-01-02, after run 1 of the mechanism test and before run 2: the restricted shell had four holes (process substitution `<(...)`, a single `&` that left the rest of a command unchecked, `>&file` and `>|file`) and one false positive (a `>` inside quotes counted as a redirection). Arm A solved mech-01 through the first hole; arm B was never blocked because its `write_file` wrote anywhere. The check was rewritten on a quote-aware tokenizer, the file tools of arm B are restricted to `.sq/` in this test, `bench/chain.py` flags a run solved without an applied capability, and run 1 (12 of 16 units; mech-04 was not run) is kept in `results/mech/superseded/run-1-shell-hole/`.
- 2027-01-02, run 2 of the mechanism test: all 16 units ended with `api_error` at turn 1 in 0.0 s, because the `Authorization` header could not be encoded (`'latin-1' codec can't encode characters in position 7-9`): the key variable held a value with non-Latin characters. No request reached the model, so the run is not a measurement and is repeated in a new results directory. `bench/run.py` now refuses to start when the key variable is empty or not printable ASCII.
