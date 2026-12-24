"""The three sizes every big screen is drawn at (owner, 2026-12-24).

    full    the whole terminal: skill webs, black narration, conversations
    window  a small centered window: cook, craft, crucible, enchant,
            consume, attributes, loadouts, help
    frame   the centered dashboard frame: everything else

Each takes the terminal's (cols, rows) and returns (x, y, w, h). New big
screens should use one of these instead of working out their own size.
"""

FRAME_W, FRAME_H = 138, 44
WINDOW_W, WINDOW_H = 91, 26


def centered(cols, rows, w, h):
    return (cols - w) // 2, (rows - h) // 2, w, h


def full(cols, rows):
    return 0, 0, cols, rows


def frame(cols, rows):
    return centered(cols, rows, min(FRAME_W, cols), min(FRAME_H, rows))


def window(cols, rows):
    return centered(cols, rows, min(WINDOW_W, cols - 2), min(WINDOW_H, rows - 2))
