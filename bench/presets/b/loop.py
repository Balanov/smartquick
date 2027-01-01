"""Loop hooks of the engineered arm.

before_turn compacts the transcript when the context has reached 80% of the
window: the first two and the last four messages are kept, the rest is
replaced by a summary from the model. The compacted transcript is handed to
the harness through .sq/.compacted.json; the harness applies it on the next
read and the model cannot edit the transcript itself.
"""
import json
import os

import sq

WINDOW = {window}  # tokens
STATE = os.path.dirname(os.path.abspath(__file__))


def before_turn(state):
    if state["context"] >= 0.8 * WINDOW:
        _compact()
    return None


def meter(state):
    """No meter line in this arm: a typical engineered harness shows none."""
    return ""


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def _compact():
    messages = json.loads(_read(os.path.join(STATE, "transcript.json")) or "[]")
    if len(messages) < 8:
        return
    with open(os.path.join(STATE, "config.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    head, tail = messages[:2], messages[-4:]
    instruction = "Summarize the work so far in at most 200 words: what was done, what is known, what remains."
    reply, _ = sq.call_model(cfg, [{"role": "system", "content": instruction}] + head + tail, [], stream=False)
    summary = {"role": "user", "content": "[summary of earlier turns] " + (reply.get("content") or "")}
    with open(os.path.join(STATE, ".compacted.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(head + [summary] + tail, fh, ensure_ascii=False)
