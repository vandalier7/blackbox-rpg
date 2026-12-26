"""Hit reactions stepped by the battle renderer's existing animation clock."""
from tui.core import BLANK

# Horizontal and vertical cell offsets. Flash only on the contact frame.
CRITICAL = ((2, 0), (-2, 1), (1, -1), (-1, 0), (0, 0))
NORMAL = (1, -1, 1, 0)


def screen_frame(dx, dy, band=None):
    """Transform the final composite without moving panels or changing their cells."""
    def apply(rows):
        h, w = len(rows), len(rows[0])
        shifted = []
        for y in range(h):
            row = rows[y-dy] if 0 <= y-dy < h else [BLANK] * w
            if dx > 0:
                row = ([BLANK] * dx + row)[:w]
            elif dx < 0:
                row = (row + [BLANK] * -dx)[-w:]
            if band and band[0] <= y < band[1]:
                row = [(" ", ("#ffffff", "#ffffff", False))] * w
            shifted.append(row)
        return shifted
    apply.shift, apply.band = (dx, dy), band      # for a window's own picture
    return apply


class Reaction:
    """A newer impact can take over without an older chain clearing it."""
    def __init__(self, view, target, crit):
        self.view, self.target, self.crit = view, target, crit

    def step(self, frame):
        v = self.view
        if frame == 0:
            old = getattr(v, "_reaction", None)
            if old:
                old.close()
            v._reaction = self
        if getattr(v, "_reaction", None) is not self:
            return
        if self.crit:
            dx, dy = CRITICAL[min(frame, len(CRITICAL)-1)]
            band = None
            if frame == 0:
                _, top = v._corner(self.target)
                _, height = v._size(self.target)
                band = (top, top + height)
            v.scr.frame_effect = screen_frame(dx, dy, band) if dx or dy else None
        else:
            v._shift_receiver(self.target, NORMAL[min(frame, len(NORMAL)-1)])

    def close(self):
        v = self.view
        if getattr(v, "_reaction", None) is self:
            v._reaction = None
            if self.crit:
                v.scr.frame_effect = None
            else:
                v._shift_receiver(self.target, 0)
