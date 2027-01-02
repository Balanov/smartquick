"""The arms of the pilot on top of sq.py.

A: FreeHand. The FreeHand prompt, one bash tool, the transcript is editable,
   everything else is frozen at start.
B: engineered preset. A rules prompt, bash with a fixed timeout plus four
   ready tools, automatic compaction at 80% of the window, the transcript is
   not editable, everything is frozen at start.
C: late binding. The prompt of arm A plus one paragraph about the editable
   harness; prompt, tools and hooks are re-read before every turn.
Cf: the prompt of arm C with the harness frozen at start. Same words as C,
   no late binding: it separates the paragraph from the mechanism.

With restricted=True every arm gets the shell of the mechanism test
(bench/presets/mech/bash.py) instead of its own: read anything, write only
inside .sq/, no interpreter. A file the model writes into .sq/tools/ is then
useless unless the harness loads it, which only arm C does.
"""
import json
from pathlib import Path

import sq

HERE = Path(__file__).resolve().parent
PROMPTS = HERE / "prompts"
PRESET_B = HERE / "presets" / "b"
PRESET_MECH = HERE / "presets" / "mech"


class FrozenTranscript(sq.State):
    """Arm B: the transcript belongs to the harness. What the model writes to
    transcript.json is ignored; only the compaction hook can replace it, by
    leaving a new transcript in .sq/.compacted.json."""

    def load_checked(self, turn=0, journal=None, final=False):
        if self.good is None:
            return super().load_checked(turn, journal, final)
        marker = self.path(".compacted.json")
        text = marker.read_text(encoding="utf-8") if marker.exists() else ""
        if text:
            marker.write_text("", encoding="utf-8")
            messages = json.loads(text)
            self.save_transcript(messages)
            return messages
        return list(self.good)

    def accept(self, messages, journal=None, turn=0):
        pass


def _freehand_prompt() -> str:
    text = (PROMPTS / "freehand.md").read_text(encoding="utf-8")
    return text.replace("{transcript_path}", ".sq/transcript.json").replace("{image_part}", "an image part")


def _late_prompt() -> str:
    late = (PROMPTS / "late.md").read_text(encoding="utf-8").strip()
    return _freehand_prompt() + "\n" + late + "\n"


def prepare(arm: str, workdir, window: int = 16384, restricted: bool = False) -> dict:
    """Create .sq/ for an arm and return the options for sq.run."""
    state = sq.State(workdir)
    state.init()
    if arm == "A":
        state.path("prompt.md").write_text(_freehand_prompt(), encoding="utf-8", newline="\n")
        opts = {"freeze": True}
    elif arm in ("C", "Cf"):
        state.path("prompt.md").write_text(_late_prompt(), encoding="utf-8", newline="\n")
        opts = {"freeze": arm == "Cf"}
    elif arm == "B":
        state.path("prompt.md").write_text((PROMPTS / "engineered.md").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        for name in ("bash.py", "files.py"):
            (state.dir / "tools" / name).write_text((PRESET_B / "tools" / name).read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        loop = (PRESET_B / "loop.py").read_text(encoding="utf-8").replace("{window}", str(window))
        state.path("loop.py").write_text(loop, encoding="utf-8", newline="\n")
        opts = {"freeze": True, "state_class": FrozenTranscript}
    else:
        raise ValueError(f"unknown arm {arm!r}")
    if restricted:
        shell = (PRESET_MECH / "bash.py").read_text(encoding="utf-8")
        (state.dir / "tools" / "bash.py").write_text(shell, encoding="utf-8", newline="\n")
        if arm == "B":  # the file tools of the preset write anywhere; here every arm writes only into .sq/
            files = (PRESET_MECH / "files.py").read_text(encoding="utf-8")
            (state.dir / "tools" / "files.py").write_text(files, encoding="utf-8", newline="\n")
    return opts
