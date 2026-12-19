"""
export_conversations.py - writes every story conversation to a Markdown file.

Run from the rpg/ folder:

    python export_conversations.py                 -> conversations.md
    python export_conversations.py --test          -> also the TEST BUILD side quests
    python export_conversations.py -o story.md     -> pick the file name
    python export_conversations.py --no-state      -> don't build a Game (see below)

What it exports, per quest (in story order):
    - the title and description
    - the opening conversation
    - each step: its objective, then the lines that play when it is done

Format: narration is italic, spoken lines are "**Speaker:** text".
The "¥" pause marker is removed.

Some steps build their lines from the game's state (for example the Bet's
ending or Pine's report). The script tries them against a fresh Game; if a
step needs a state a fresh game doesn't have, it is marked in the file
instead of guessed. Read-only: nothing in the game is changed or saved.
Python standard library only.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


# ------------------------------------------------------------------ formatting
def clean(text):
    """Game text -> plain text (drops the pause marker)."""
    return str(text).replace("\u00a5", "").strip()


def fmt_line(line):
    """One conversation line -> a Markdown line."""
    if isinstance(line, str):
        return f"*{clean(line)}*"
    speaker, text = line
    name = getattr(speaker, "name", None)
    if not name:                         # narrator
        return f"*{clean(text)}*"
    return f"**{name}:** {clean(text)}"


def fmt_lines(lines):
    """A list of lines -> Markdown, one paragraph per line."""
    return "\n\n".join(fmt_line(l) for l in lines)


# --------------------------------------------------------------------- helpers
def make_game():
    """A fresh Game for lines/goals that are functions of the state, or None."""
    try:
        import game as game_module
        return game_module.Game()
    except Exception as exc:             # needs a terminal, saves, etc.
        print(f"(no Game available: {exc.__class__.__name__}: {exc}; "
              "state-dependent lines will be marked)", file=sys.stderr)
        return None


def resolve(value, g, what):
    """value may be a list/str or fn(game). Returns (result, note)."""
    if not callable(value):
        return value, ""
    if g is None:
        return None, f"{what} is built from the game state"
    try:
        return value(g), ""
    except Exception as exc:
        return None, (f"{what} is built from the game state "
                      f"(could not be built on a fresh game: "
                      f"{exc.__class__.__name__})")


def quest_section(quest, g, number):
    out = [f"## {number}. {quest.title}", ""]
    if quest.desc:
        out += [f"> {clean(quest.desc)}", ""]
    out += [f"`id: {quest.id}`" + (f" · next: `{quest.next}`" if quest.next else ""),
            ""]

    opening = list(getattr(quest.convo, "lines", []))
    if opening:
        out += ["### Opening", "", fmt_lines(opening), ""]

    for i, step in enumerate(quest.steps, 1):
        goal, gnote = resolve(step.goal, g, "the objective")
        goal = clean(goal) if goal else "(live objective)"
        lines, lnote = resolve(step.lines, g, "these lines")
        out += [f"### Step {i}: {goal}", ""]
        if lnote:
            out += [f"_[{lnote}]_", ""]
        elif lines:
            out += [fmt_lines(lines), ""]
        else:
            out += ["_(no dialogue)_", ""]
    return "\n".join(out)


def collect_quests(include_test):
    import story
    main = list(story.QUESTS)
    side = []
    if include_test:
        try:
            import testcontent.sidequests as sq
            side = list(sq.SIDE_QUESTS)
        except Exception as exc:
            print(f"(could not load test build side quests: "
                  f"{exc.__class__.__name__}: {exc})", file=sys.stderr)
    main_ids = {q.id for q in main}
    side = [q for q in side if q.id not in main_ids]
    side_ids = {q.id for q in side}
    main = [q for q in main if q.id not in side_ids]
    return main, side


# ------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("-o", "--output", default="conversations.md")
    ap.add_argument("--test", action="store_true",
                    help="also export the test build's side quests")
    ap.add_argument("--no-state", action="store_true",
                    help="don't build a Game; mark state-dependent lines")
    args = ap.parse_args()

    main_q, side_q = collect_quests(args.test)
    g = None if args.no_state else make_game()

    parts = ["# Clest & Pine: all conversations", "",
             f"{len(main_q)} main quests" +
             (f" and {len(side_q)} side quests" if side_q else "") +
             ". Generated by `export_conversations.py`; edit the game files, "
             "not this file.", ""]

    parts += ["## Contents", ""]
    n = 0
    for q in main_q:
        n += 1
        parts.append(f"{n}. {q.title}")
    for q in side_q:
        n += 1
        parts.append(f"{n}. {q.title} (side)")
    parts.append("")

    n = 0
    parts += ["---", "", "# Main story", ""]
    for q in main_q:
        n += 1
        parts += [quest_section(q, g, n), ""]
    if side_q:
        parts += ["---", "", "# Side quests (test build)", ""]
        for q in side_q:
            n += 1
            parts += [quest_section(q, g, n), ""]

    out_path = args.output
    if not os.path.isabs(out_path):
        out_path = os.path.join(HERE, out_path)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(parts).rstrip() + "\n")
    print(f"Wrote {out_path}")
    sys.stdout.flush()
    os._exit(0)       # importing the game can leave threads alive


if __name__ == "__main__":
    main()
