"""Shared popup geometry for Lotus services and cooking."""
import screen_sizes
import tui

in_lotus = False    # the Lotus's own menus fill the screen (lotus.run sets this)


def full_geometry(cols, rows):
    """list | mid | info over the whole screen, the middle the widest."""
    x, y, w, h = screen_sizes.full(cols, rows)
    side = max(24, min(38, (w-2) // 3))
    mid = w - 4 - 2*side
    return {"frame": (x, y, w, h), "list": (x+1, y+1, side, h-2),
            "mid": (x+2+side, y+1, mid, h-2), "info": (x+3+side+mid, y+1, side, h-2)}


def geometry(cols, rows):
    if in_lotus:
        return full_geometry(cols, rows)
    x, y, w, h = screen_sizes.window(cols, rows)
    inside = w - 4  # frame edges and two one-cell gutters
    mid = min(32, max(12, inside - 30))
    left = min(24, max(12, (inside - mid)//2 - 1), max(12, inside-mid-24))
    right = inside - mid - left
    return {
        "frame": (x,y,w,h),
        "list": (x+1,y+1,left,h-2),
        "mid": (x+2+left,y+1,mid,h-2),
        "info": (x+3+left+mid,y+1,right,h-2),
    }

def service_geometry(cols, rows):
    """Roomier left list for material quantities and attribute values."""
    bounds = geometry(cols, rows)
    x, y, w, h = bounds["frame"]
    if in_lotus:
        mx, my, mid, _ = bounds["mid"]
        bounds.update({"window": (mx, my, mid, h-9), "buttons": (mx, y+h-7, mid, 6)})
        return bounds
    inside = w - 4
    left = min(30, max(12, inside - 47))
    mid = min(26, max(12, inside - left - 25))
    right = inside - left - mid
    mx = x + left + 2
    bounds.update({
        "list": (x+1, y+1, left, h-2),
        "mid": (mx, y+1, mid, h-2),
        "info": (mx+mid+1, y+1, right, h-2),
        "window": (mx, y+1, mid, h-9),
        "buttons": (mx, y+h-7, mid, 6),
    })
    return bounds


def at(name, service=False):
    layout = service_geometry if service else geometry
    return lambda cols, rows: layout(cols, rows)[name]


class Divider(tui.DetailLine):
    def __init__(self):
        super().__init__("", fg=tui.EDGE)

    def wrap(self, width):
        return [self]

    def draw(self, panel, row, align="left", col=0, width=None):
        width = panel.iw - col if width is None else width
        panel.write(row, "─" * width, fg=self.fg, col=col)


def recipe_details(name, needs, bag, items, effects):
    """Station recipe card: output, requirements, effects and flavor text."""
    _, rarity, desc = items[name]
    rows = [
        tui.DetailLine(name, fg=tui.rarity_color(rarity), value=rarity, value_fg=tui.rarity_color(rarity)),
        Divider(),
        tui.DetailLine("Requires", bold=True),
    ]
    for item, required in needs.items():
        owned = bag.count(item)
        rows.append(tui.DetailLine(item, fg=tui.rarity_color(items[item][1]),
                                   value=f"{owned}/{required}",
                                   value_fg="red" if owned < required else "gray"))
    rows.append(Divider())
    rows.extend(tui.DetailLine(effect) for effect in effects)
    rows += [Divider(), tui.DetailLine(desc, fg="gray")]
    return rows
