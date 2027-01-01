# Measuring SmartQuick against FreeHand

`measure/compare.py` produces every number in `measure/results.json`. It is standard library only
(plus the optional `tiktoken` for the `o200k_base` token counts). Nothing in `results.json` is typed
by hand: a metric that cannot be measured is left `null` and the exact reason is written to `notes`
(and to `freehand.not_measured_reason` when FreeHand is the missing side).

## What is compared

| | SmartQuick | FreeHand |
|---|---|---|
| what | `sq.py`, one file, in the repository root | the latest `freehand-ai` wheel from PyPI, version **0.2.2** (`freehand_ai-0.2.2-py3-none-any.whl`, 1 563 985 bytes, sha256 `e2b02cd005f9c6ff311c2256e4246b0020878a5a1c0ac9014f3a3b2e92989ef1`), unpacked into `F:/.tmp/smartquick/freehand-env` |
| how it is started | `python sq.py run "<task>" --base-url <mock> --model mock --api-key-env MOCK_KEY --no-stream --quiet` | `python -m freehand -p "<task>" --provider openai-chat --api-base <mock> --model mock --api-key-env MOCK_KEY` |
| tiktoken is used for | the first request's system message + `tools` array, `o200k_base` | the same |

Both harnesses get the same task text and the same mock script. The mock is an OpenAI Chat
Completions server inside `compare.py` (`http.server`, `127.0.0.1`, random port). It answers the first
four requests with one `bash` tool call whose arguments are `{"command": "echo ok"}`, and the fifth
with the final reply `done`. Each harness gets a fresh working directory per run; FreeHand also gets
a fresh `FREEHAND_HOME` per run. Both run with `PYTHONDONTWRITEBYTECODE=1` so that neither writes
bytecode (the FreeHand tree being measured stays the unpacked wheel).

## How to reproduce

From the repository root (`F:\\GitHub\\smartquick`):

```
python measure/compare.py --offline all
```

`--offline` skips every network step: it reuses the already unpacked wheel in
`F:/.tmp/smartquick/freehand-env` and the cached PyPI metadata, and only talks to the local mock on
`127.0.0.1`. Without `--offline`, a missing wheel is fetched from PyPI through the workspace paced
client (`C:\\Users\\Admin\\.minimax\\hooks\\net-pace-fetch.py`): first
`https://pypi.org/pypi/freehand-ai/json`, then the wheel URL, its sha256 verified against the PyPI
digest, then unpacked with `zipfile`.

Single parts (each merges its numbers into `measure/results.json`):

```
python measure/compare.py --offline size
python measure/compare.py --offline prefix
python measure/compare.py --offline startup
python measure/compare.py --offline overhead
```

Add `--fresh` before the subcommand to ignore an existing `results.json` and start from empty.

Scratch layout (`F:/.tmp/smartquick/`, override with the `SMARTQUICK_MEASURE_TMP` environment variable):

| path | what |
|---|---|
| `freehand-env/` | the unpacked `freehand_ai-0.2.2` wheel; this is what `size` measures |
| `freehand-deps/` | unpacked dependency wheels needed to start FreeHand's CLI (see below), kept apart so they never enter FreeHand's size |
| `freehand_ai-0.2.2-py3-none-any.whl` | the wheel itself (sha256, `wheel_bytes`) |
| `pypi-freehand-ai.json` | cached PyPI JSON metadata |
| `deps/` | the dependency wheels as downloaded |
| `freehand-home/` | `FREEHAND_HOME`, cleared before every FreeHand run |
| `work/` | the per-run working directories, cleared before every run |
| `evidence/` | `<harness>-first-request.json`: the first request body exactly as received by the mock |

### FreeHand dependencies (unpacked, never `pip install`-ed)

The wheel is unpacked, not installed, so `rich` and `prompt_toolkit` (declared dependencies of
`freehand-ai`, used by its CLI even in headless mode) were not importable from the system Python.
They were downloaded as wheels from PyPI the same paced way and unpacked into `freehand-deps/`,
which is put on `PYTHONPATH` together with `freehand-env/`. Six wheels, all `py3-none-any`:

| wheel | version | bytes |
|---|---|---|
| `rich` | 15.0.0 | 310 654 |
| `markdown-it-py` | 4.4.0 | 100 181 |
| `mdurl` | 0.1.2 | 9 979 |
| `pygments` | 2.21.1 | 1 256 096 |
| `prompt-toolkit` | 3.0.53 | 392 288 |
| `wcwidth` | 0.9.7 | 333 927 |

The other two declared dependencies of FreeHand are not needed for `--provider openai-chat`:
`anthropic` is imported lazily by the Anthropic provider only, and `pillow` is already present in the
system Python. FreeHand's own `openai-chat` provider uses `urllib.request` from the standard library.

## What each number is

- **bytes** (SmartQuick): size of `sq.py` on disk. **wheel_bytes**: the wheel file. **unpacked_bytes**:
  the sum of all files under `freehand-env/` (the whole wheel: the `freehand` package, its web/JS/CSS
  assets and its `.dist-info`; bytecode `__pycache__` directories written by earlier manual probes are
  excluded).
- **lines_total / lines_code**: over `.py` files only (one file `sq.py`; the 62 `.py` files of the
  unpacked wheel). `lines_code` counts lines that are neither blank nor start with `#` after leading
  whitespace; docstrings and inline comments on a code line count as code.
- **py_files**: 1 for SmartQuick; number of `.py` files in the unpacked wheel for FreeHand.
- **runtime_dependencies**: for `sq.py`, the distinct top-level modules it imports that are not in
  `sys.stdlib_module_names` (0: the standard library only). For FreeHand, the `Requires-Dist` entries of
  the wheel's `METADATA` that are not conditional on an extra (4: `prompt_toolkit>=3.0.43`, `rich>=13.7`,
  `anthropic<2,>=1.13`, `pillow>=13.0.0; python_version >= "3.11"`).
- **static_prefix_tokens**: `o200k_base` tokens (tiktoken) of the counted text
  `system message + "\n" + compact JSON of the tools array` of the first request that reached the mock
  (compact = `json.dumps(tools, separators=(",", ":"))`). Only the system message and the tools are
  counted, not the user message. If `tiktoken` cannot be imported the number is UTF-8 bytes of the same
  text and a note says so; `environment.tiktoken` records which one it is. The same subcommand sends a
  second identical run and records in `notes` whether the counted text was byte-identical and how many
  tokens it gave: FreeHand's system prompt contains its session directory path (a timestamp and a random
  suffix), so its prefix moves by a few tokens from run to run, while SmartQuick's is fixed.
- **startup_ms_median**: median over 10 full runs of the milliseconds from `subprocess.Popen` to the
  mock receiving the first request (`time.perf_counter()` on both sides, the mock in a thread of the
  same process).
- **per_turn_overhead_ms_median**: median over 5 runs of `(wall time - time spent inside the mock
  handler) / 5`, where wall time is `Popen` to process exit and the mock handler time is the sum, over
  all 5 requests, of the time from the handler starting to read the request until it has written and
  flushed the response.
- **ratios**: FreeHand divided by SmartQuick (how many times larger FreeHand is): `lines` uses
  `lines_total`, `bytes` uses `unpacked_bytes` against `sq.py` bytes, `dependencies`, `prefix`,
  `startup`, `per_turn`. `null` when the denominator is missing or zero.

## Adaptations and deviations, recorded

- FreeHand is started as `python -m freehand` (its `freehand.__main__:main` entry point) because no
  console script is installed: the wheel is unpacked into the scratch directory, never pip-installed.
  The arguments are exactly the README's headless form.
- The mock always answers with a plain `application/json` Chat Completions body, even though FreeHand
  asks for `"stream": true`. FreeHand accepts a non-streamed JSON answer to a stream request (its
  `_post` checks the response `Content-Type`); SmartQuick is started with `--no-stream`. This keeps one
  mock script for both harnesses.
- The tool call shape is read from the harness's first request: `bash` with `{"command": "echo ok"}`.
  Both harnesses declare a single `bash` tool with a `command` parameter, so no shape adaptation was
  needed; the shape used is recorded in `notes`.
- `FREEHAND_HOME`, the FreeHand working directory and the SmartQuick working directory are recreated
  before every run, and the FreeHand session state FreeHand writes (`~/.freehand` equivalent) therefore
  never accumulates between runs.
- Both harnesses execute `echo ok` through Git Bash (`C:\\Program Files\\Git\\bin\\bash.exe`) on Windows:
  FreeHand always does, SmartQuick does when Git Bash is installed. That process spawn is part of the
  per-turn wall time of both.
- `_sq_fingerprints` in `results.json` and the `sq.py when <step> ran` notes record the sha256, size
  and modification time of `sq.py` for each step, because `sq.py` may still be edited while
  measurements run. A note states whether every step of the last run saw the same `sq.py`.

## Numbers that could not be obtained

- `ratios.dependencies` is `null`: SmartQuick has 0 runtime dependencies, so the ratio would divide by
  zero. The two counts themselves (`smartquick.runtime_dependencies = 0`,
  `freehand.runtime_dependencies = 4`) are measured.
- All other fields in the current `results.json` were measured; see `notes` inside it for the raw
  samples and the exact `sq.py` fingerprint of each step. If a later run cannot measure something, the
  field becomes `null` and `notes` / `freehand.not_measured_reason` carry the reason (for example: wheel
  not unpacked and `--offline` given, `sq.py` missing, a harness exiting non-zero, or the mock not
  receiving the expected 5 requests).
