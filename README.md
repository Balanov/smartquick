# SmartQuick (SQ)

<a href="https://raw.githubusercontent.com/Balanov/smartquick/main/docs/readme/header.svg"><img width="100%" src="https://raw.githubusercontent.com/Balanov/smartquick/main/docs/readme/header.svg" alt="SmartQuick: the harness is a file. The model writes its own harness. Prompt, transcript, tools, hooks, skills and MCP servers are files, re-read before every turn. Three ways to run it: API, MCode and local models."></a>

**The harness is a file. The model writes it.**

SmartQuick is an agent harness in one Python file with no dependencies. The whole session — system prompt, transcript, native tools and loop hooks — lives as plain files in `.sq/` and is re-read before every turn, so the model can rewrite its own harness while it works. FreeHand (Microsoft Research) lets the model edit only its transcript and freezes the prompt and the tools at start. SmartQuick binds all of it late, inside the task.

**[Play a recorded run](https://balanov.github.io/smartquick/)** · [The idea](#the-idea) · [Skills and MCP servers](#skills-and-mcp-servers) · [Subscription agents](#subscription-agents-claude-code-codex-mcode) · [Measured against FreeHand](#measured-against-freehand) · [Limits](#limits)

By [Anton Balanov](https://github.com/Balanov/) · MIT · Python 3.10+ · No dependencies, no telemetry, no install script.

> **No sandbox.** Commands run with your permissions and nothing asks first. Use a container or a VM for code you do not trust.

## Quick start

Copy `sq.py` anywhere. There is nothing to install.

```sh
# a local model in Ollama
python sq.py run "fix the failing test" --base-url http://127.0.0.1:11434/v1 --model qwen3:14b

# a local model in LM Studio
python sq.py run "fix the failing test" --base-url http://127.0.0.1:1234/v1 --model <model id>

# any paid OpenAI-compatible API
OPENAI_API_KEY=... python sq.py run "fix the failing test" --base-url https://api.openai.com/v1 --model <model id>

python sq.py doctor                                   # state, harness and endpoint
python sq.py trace .sq/journal.jsonl -o trace.html    # one HTML file: what the model changed
python sq.py rollback 3                               # restore checkpoint 0003
```

The first run creates `.sq/` in the working directory; it holds the whole session in clear text, so keep it out of version control. `--model` and `--base-url` are remembered in `.sq/config.json`; the API key is read from the environment variable named by `--api-key-env` and never written to disk. `--freeze` runs the same code with early binding (the harness is loaded once, as FreeHand does) for comparison.

## The idea

A harness is the loop around a model: what the model is told, which tools it has, when it must stop and what stays in its context. Mainstream harnesses bind those decisions when they are built. FreeHand went the other way — a prompt of about 200 words, one `bash` tool, and a transcript the model edits itself — and its authors report better scores at lower cost than first-party harnesses on five benchmarks with three frontier models, and the opposite with smaller models.

SmartQuick takes the same rule one step further: nothing in the harness is frozen. The prompt, the tools, the hooks and the transcript are files in `.sq/`, and the loop re-reads them before every turn. A model that needs a tool writes the tool. A model that needs a stop rule ("do not finish until the tests pass") writes the rule. A model that wants a shorter prompt edits the prompt. There is no validator and no gate: the edit lives inside the task, and the harness keeps a checkpoint of every turn.

Because the harness is a file, it is also portable. The same `.sq/` directory can be served over MCP to a subscription agent, which then gets the tools and hooks the previous agent wrote, reloaded when the file changes.

<a href="https://raw.githubusercontent.com/Balanov/smartquick/main/docs/readme/architecture.svg"><img width="100%" src="https://raw.githubusercontent.com/Balanov/smartquick/main/docs/readme/architecture.svg" alt="Architecture: three ways to run SmartQuick — an OpenAI-compatible API, MCode over MCP, or local models in Ollama or LM Studio — all sharing one .sq/ folder with prompt.md, transcript.json, tools, loop.py, skills and mcp.json, re-read before every turn while the model edits them."></a>

## What the model can rewrite

| File | What it is | What an edit does |
|---|---|---|
| `.sq/prompt.md` | the system prompt | the next request uses the new text |
| `.sq/transcript.json` | the conversation, one message per line, in API format | the next request sends the version on disk |
| `.sq/tools/*.py` | native tools: a public function with a docstring and type hints | the function is a tool on the next turn; `bash` itself is one of these files |
| `.sq/loop.py` | the hooks `before_turn`, `after_tool`, `should_stop`, `meter` | the new hooks run from the next turn |

The `bash` tool runs the command in bash when bash is installed (Git Bash on Windows) and in the system shell otherwise.

A file that fails to load, a hook that raises and a transcript that is no longer valid are each rolled back to the last working version. The broken attempt is kept in `.sq/broken/` and the model is told. `.sq/checkpoints/NNNN/` holds the state after every turn, `.sq/journal.jsonl` is the append-only trace, and `sq.py trace` turns a journal into one HTML file.

## What the harness still decides

The order of a turn (read the files, call the model, run the tools, append the results, meter, checkpoint), the transport (one POST to `/chat/completions`), the rollback of broken edits, the limits (`--max-turns`, `--max-seconds`) and the text of the task.

## Skills and MCP servers

Two more parts of the harness are plain files in `.sq/`, and the agent reaches them through two ordinary tools.

| File | What it is | Tool |
|---|---|---|
| `.sq/skills/<name>/SKILL.md` | instructions for a kind of task, with a `description` in the front matter | `skill()` lists them, `skill(query="...")` searches, `skill(name="...")` reads one in full |
| `.sq/mcp.json` | stdio MCP servers: `{"servers": {"<name>": {"command": "...", "args": [...]}}}` | `mcp_tools(server="...")` lists the tools of a server, `mcp_call(server, tool, arguments_json)` calls one |

`python sq.py extend` writes those two tools into `.sq/tools/`. With `--profile <dir>` it also imports, from an agent profile, the skills of plugins that ship a permissive license (MIT, Apache-2.0, BSD, ISC, CC0, Unlicense) and their stdio MCP servers; `--own` adds the profile's own skills and `--dry-run` writes nothing. The plugin's license file is copied next to each of its skills. A server starts on first use and stops when the harness exits.

## Subscription agents: Claude Code, Codex, MCode

`python sq.py mcp` serves the same `.sq/` directory over MCP (stdio). The agent gets every function in `.sq/tools/*.py` as a native tool, plus `sq_state`, `sq_read`, `sq_write`, `sq_check`, `sq_checkpoint`, `sq_rollback`, `sq_call`, `sq_meter` and `sq_reload`.

The server reloads a tool file as soon as it changes and sends `tools/list_changed`. A client that does not refresh its tool list on that notification can still call a new tool at once through `sq_call`, or see it as a first-class tool after a restart.

`sq_reload` runs the unit tests next to `sq.py` and, if they pass, rebuilds the server from the code on disk: `sq.py` is loaded again and the tools and hooks are re-read, in the same process, so the connection stays open. If a test fails, the running harness stays as it is and the test output comes back. This is how an agent that edited `sq.py` itself picks up its own change.

Tools are ordinary files, so a project adds its own. This repository's `.sq/tools/project.py` gives the agent `run_tests`, `measure` and `pilot`: run the unit tests, re-measure SmartQuick against FreeHand, summarize the pilot runs.

```sh
python sq.py install --agent claude   # claude mcp add smartquick -- python "/path/sq.py" mcp
python sq.py install --agent codex    # codex mcp add smartquick -- python "/path/sq.py" mcp
python sq.py install --agent json     # {"mcpServers": {"smartquick": {"command": "python", "args": ["/path/sq.py", "mcp"]}}}
```

MCode: add a stdio MCP server named `smartquick` with command `python` and arguments `/path/to/sq.py mcp`.

What a subscription agent does not get: its host owns the system prompt and the transcript. SmartQuick gives it tools, hooks and checkpoints, not control of the loop.

## Measured against FreeHand

Every number comes from `measure/compare.py` and is stored in [`measure/results.json`](measure/results.json). [How it is measured and how to reproduce it](measure/README.md).

<!-- measure:start -->
Measured 2027-01-01 on Windows, Python 3.14.7, against the freehand-ai 0.2.2 wheel from PyPI.

| | SmartQuick | FreeHand 0.2.2 | FreeHand is |
|---|---:|---:|---:|
| Python files | 1 | 62 | 62× |
| Lines of Python | 1,885 | 29,759 | 15.8× |
| Runtime dependencies | 0 | 4 | — |
| Unpacked bytes | 80,434 | 6,333,580 | 78.7× |
| Static prefix, o200k_base tokens | 219 | 428 | 2.0× |
| Start to first request, median of 10 | 190 ms | 1208 ms | 6.4× |
| Harness overhead per turn, median of 5 | 84 ms | 426 ms | 5.0× |
<!-- measure:end -->

Notes on the table. FreeHand bytes are the unpacked wheel (package, web assets and metadata); SmartQuick bytes are `sq.py`. The static prefix is the system message plus the tool schema of the first request. The per-turn figure is the wall time of a five-turn run minus the time inside the mock model server; both run commands through Git Bash on Windows, and that process spawn is included for both. The two times move by up to a quarter between runs on the same machine (SmartQuick start: 151 ms and 190 ms in two runs of the same file); the ratios move less. The table says nothing about which harness solves more tasks: for that, see the pilot under Limits.

## Limits

- **No sandbox.** The model runs commands as you, with your files, network and credentials.
- **Measured on 24 tasks with one weak model, and no winner.** A pilot with qwen3:14b (24 tasks, one seed) gave 2 of 24 for the FreeHand prompt with a frozen harness, 3 of 24 for an engineered preset and 0 of 24 for late binding. The differences are not significant (McNemar p ≥ 0.25), and late binding cost more tokens and about 80 s more per run than the frozen harness. [Report](results/pilot-report.md), in Russian.
- **Measured with a strong model too, and still no winner.** The same arms on 16 of the tasks with MiniMax-M4 at maximum reasoning effort solved 15 of 16 (FreeHand prompt, frozen harness), 16 of 16 (engineered preset) and 15 of 16 (late binding), and the model never edited its harness in any arm. Every task is solvable with the `bash` the harness already has, so late binding was never needed. The same 16 tasks on a second strong model, DeepSeek-Flash-1214, gave 16 of 16, 16 of 16 and 15 of 16, again without a single harness edit. [Reports](results/strong/pilot-report.md) ([second model](results/deepseek/pilot-report.md)), in Russian.
- **One loop, one model.** No subagents, no built-in compaction, no retries, no background jobs. The model can write those for itself; they are not provided.
- **Subscription agents get tools and hooks, not the prompt or the transcript.**

## Tests

```sh
python -m unittest discover -s tests -v
python sq.py selftest                               # the same tests, run by sq.py itself
```

The tests run the loop against a scripted OpenAI-compatible server and check the claims above: a tool written by the model is native on the next turn, a prompt edit is picked up, a `should_stop` hook keeps the loop running, a broken tool, a failing hook and an invalid transcript are rolled back and reported, `--freeze` ignores new tools, and the MCP bridge gives a stdio client the same harness. `tests/test_reload.py` checks that `sq_reload` picks up an edited `sq.py` only when the tests pass.

## Credits

Inspired by FreeHand: Zeng et al., *Freehand: The Bitter Lesson Comes to Agent Harnesses*, [arXiv:2612.02442](https://arxiv.org/abs/2612.02442), MIT. No FreeHand code is used; the default prompts were written for SmartQuick. The pilot under `bench/` uses FreeHand's system prompt for its arm A, under the MIT license, with attribution (`bench/prompts/FREEHAND-NOTICE.md`). The README pictures are generated by `docs/readme/build.py` from Outfit and JetBrains Mono (SIL Open Font License 1.1, licence texts in `docs/readme/fonts/`), with every letter converted to an outline.
