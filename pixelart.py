"""
pixelart.py - draw real pixel art images in the terminal.

Each character cell shows two pixels stacked vertically using the
half-block character, so one image pixel is roughly one square on screen.
Images show at their real size (or a whole-number scale).

Works on its own, no other files needed:

    python pixelart.py sprite.png              print an image (greyscale)
    python pixelart.py sprite.png 2            print it at 2x
    python pixelart.py sprite.png 1 color      full color
    python pixelart.py walk-4.png              play a 4-frame animation

Animations (sprite sheets)
--------------------------
Frames sit side by side in one row, like Godot's hframes. The file name
says how many:
    slime.png / slime-1.png    a still image
    slime-6.png                6 frames, each width/6 pixels wide
Every frame lasts 100 ms (10 fps), Aseprite's default frame duration.

Color modes:
    "bw"     dark pixels white, light pixels black
    "grey"   dark pixels white, midtones grey, light black (the default)
    "color"  the image's real colors
    (bw and grey are inverted so dark art shows up on dark terminals;
    transparent pixels always stay empty)

    import pixelart
    img = pixelart.load("sprite.png")
    print(pixelart.render(img))

PNG files are read by a built-in decoder, so nothing has to be installed.
If Pillow is installed, other formats (GIF, BMP...) work too.

For tui.py, to_cells() gives the same picture as a grid of
(char, (fg, bg, bold)) cells, with None where the image is transparent.
"""

import os
import re
import struct
import sys
import time
import zlib

FRAME_MS = 100   # Aseprite's default frame duration (10 fps)

UPPER = "▀"
LOWER = "▄"


class PixelImage:
    """width, height and pixels[y][x] = (r, g, b, a)."""

    def __init__(self, width, height, pixels):
        self.width = width
        self.height = height
        self.pixels = pixels

    def scaled(self, factor):
        """Nearest-neighbour upscale by a whole number."""
        factor = max(1, int(factor))
        if factor == 1:
            return self
        rows = []
        for row in self.pixels:
            big = [p for p in row for _ in range(factor)]
            rows.extend([list(big) for _ in range(factor)])
        return PixelImage(self.width * factor, self.height * factor, rows)

    def crop(self, x, y, w, h):
        """Cut out a region, e.g. one frame of a sprite sheet."""
        rows = [row[x:x + w] for row in self.pixels[y:y + h]]
        return PixelImage(len(rows[0]) if rows else 0, len(rows), rows)

    @property
    def cell_size(self):
        """(columns, rows) of terminal cells this image needs."""
        return self.width, (self.height + 1) // 2


class Animation:
    """A list of same-size PixelImage frames that each last frame_ms."""

    def __init__(self, frames, frame_ms=FRAME_MS):
        if not frames:
            raise ValueError("an animation needs at least one frame")
        self.frames = frames
        self.frame_ms = frame_ms

    def __len__(self):
        return len(self.frames)

    @property
    def width(self):
        return self.frames[0].width

    @property
    def height(self):
        return self.frames[0].height

    def scaled(self, factor):
        return Animation([f.scaled(factor) for f in self.frames], self.frame_ms)

    def index_at(self, seconds, loop=True):
        """Which frame shows `seconds` after the animation started."""
        i = int(seconds * 1000 // self.frame_ms)
        return i % len(self.frames) if loop else min(i, len(self.frames) - 1)

    def frame_at(self, seconds, loop=True):
        return self.frames[self.index_at(seconds, loop)]


def frame_count(path):
    """hframes from the file name: name-6.png -> 6, name.png -> 1."""
    stem = os.path.splitext(os.path.basename(path))[0]
    m = re.search(r"-(\d+)$", stem)
    return max(1, int(m.group(1))) if m else 1


def load_animation(path, frames=None, frame_ms=FRAME_MS):
    """Load a horizontal sprite sheet as an Animation. The frame count comes
    from the file name unless you pass frames. Stills give 1 frame."""
    sheet = load(path)
    n = frames or frame_count(path)
    if sheet.width % n:
        raise ValueError(
            f"{os.path.basename(path)} is {sheet.width}px wide, which doesn't "
            f"split evenly into {n} frames")
    fw = sheet.width // n
    return Animation([sheet.crop(i * fw, 0, fw, sheet.height)
                      for i in range(n)], frame_ms)


# ------------------------------------------------------------------ loading

def load(path):
    """Load an image file into a PixelImage."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        try:
            return _decode_png(data)
        except NotImplementedError:
            pass   # e.g. interlaced PNG, let Pillow try
    return _load_with_pillow(path)


def _load_with_pillow(path):
    try:
        from PIL import Image
    except ImportError:
        raise RuntimeError(
            f"Can't read {os.path.basename(path)} without Pillow. "
            "Save it as a normal (non-interlaced) PNG, or: pip install pillow")
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    flat = list(im.getdata())
    return PixelImage(w, h, [flat[y * w:(y + 1) * w] for y in range(h)])


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _decode_png(data):
    pos = 8
    idat = []
    palette = []
    trns = None
    while pos < len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            palette = [tuple(chunk[i:i + 3]) for i in range(0, len(chunk), 3)]
        elif ctype == b"tRNS":
            trns = chunk
        elif ctype == b"IDAT":
            idat.append(chunk)
        elif ctype == b"IEND":
            break

    if interlace:
        raise NotImplementedError("interlaced PNG")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    bits = channels * depth
    bpp = max(1, bits // 8)                 # bytes per pixel, for filters
    stride = (w * bits + 7) // 8
    raw = zlib.decompress(b"".join(idat))

    # undo the per-row filters
    rows = []
    prev = bytearray(stride)
    i = 0
    for _ in range(h):
        ftype = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        if ftype == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 255
        elif ftype == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 255
        elif ftype == 3:
            for x in range(stride):
                left = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((left + prev[x]) >> 1)) & 255
        elif ftype == 4:
            for x in range(stride):
                left = line[x - bpp] if x >= bpp else 0
                upleft = prev[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + _paeth(left, prev[x], upleft)) & 255
        rows.append(line)
        prev = line

    # read samples out of each row
    def samples(line):
        if depth == 8:
            return list(line)
        if depth == 16:
            return [line[k] for k in range(0, len(line), 2)]  # high byte
        mask = (1 << depth) - 1
        out = []
        for byte in line:
            for shift in range(8 - depth, -1, -depth):
                out.append((byte >> shift) & mask)
        return out

    scale = 255 // ((1 << depth) - 1) if depth < 8 else 1
    if trns is not None and color in (0, 2):
        key = struct.unpack(">" + "H" * (len(trns) // 2), trns)
    pixels = []
    for line in rows:
        s = samples(line)
        row = []
        for x in range(w):
            if color == 6:
                row.append(tuple(s[x * 4:x * 4 + 4]))
            elif color == 2:
                r, g, b = s[x * 3:x * 3 + 3]
                a = 0 if trns is not None and (r, g, b) == tuple(
                    k >> 8 if depth == 16 else k for k in key) else 255
                row.append((r, g, b, a))
            elif color == 3:
                idx = s[x]
                r, g, b = palette[idx] if idx < len(palette) else (0, 0, 0)
                a = trns[idx] if trns is not None and idx < len(trns) else 255
                row.append((r, g, b, a))
            elif color == 0:
                v = s[x]
                a = 0 if trns is not None and v == (key[0] >> 8 if depth == 16
                                                    else key[0]) else 255
                v *= scale
                row.append((v, v, v, a))
            elif color == 4:
                v, a = s[x * 2:x * 2 + 2]
                row.append((v, v, v, a))
        pixels.append(row)
    return PixelImage(w, h, pixels)


# ------------------------------------------------------------------ modes

DEFAULT_MODE = "grey"
_MODE_NAMES = {
    "bw": "bw", "bnw": "bw", "b&w": "bw", "mono": "bw",
    "grey": "grey", "gray": "grey", "greyscale": "grey", "grayscale": "grey",
    "color": "color", "colour": "color", "full": "color",
}


def _mode(mode):
    m = _MODE_NAMES.get(str(mode).lower())
    if m is None:
        raise ValueError(f"Unknown mode {mode!r}. Use 'bw', 'grey' or 'color'.")
    return m


def recolor(p, mode):
    """One (r, g, b, a) pixel converted for a mode.
    bw/grey are made for dark terminals, so they are inverted:
    dark pixels draw white, midtones grey, light pixels black.
    Transparent pixels stay transparent."""
    if mode == "color":
        return p
    r, g, b, a = p
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    if mode == "bw":
        v = 255 if lum < 128 else 0
    else:
        v = 255 if lum < 85 else 128 if lum < 170 else 0
    return (v, v, v, a)


# ------------------------------------------------------------------ cells

def _hex(p):
    return "#%02x%02x%02x" % p[:3]


_hex_cache = {}


def to_cells(img, mode=DEFAULT_MODE, alpha_cutoff=128, transparent_bg=None):
    """Turn an image into rows of cells for a terminal grid.
    A cell is None (both pixels transparent) or (char, (fg, bg, bold)).
    mode: 'bw', 'grey' (default) or 'color'.
    transparent_bg is what a cell uses as background when only its
    bottom or top pixel is transparent (None = terminal default)."""
    mode = _mode(mode)
    hexes = _hex_cache
    if len(hexes) > 65536:
        hexes.clear()

    def hx(p):
        key = p[:3]
        h = hexes.get(key)
        if h is None:
            h = hexes[key] = "#%02x%02x%02x" % key
        return h

    color = mode == "color"
    cells = []
    pixels = img.pixels
    for y in range(0, img.height, 2):
        top_row = pixels[y]
        bot_row = pixels[y + 1] if y + 1 < img.height else None
        row = []
        add = row.append
        for x in range(img.width):
            top = top_row[x] if color else recolor(top_row[x], mode)
            if bot_row is not None:
                bot = bot_row[x] if color else recolor(bot_row[x], mode)
                bot_on = bot[3] >= alpha_cutoff
            else:
                bot_on = False
            if top[3] >= alpha_cutoff:
                add((UPPER, (hx(top), hx(bot) if bot_on else transparent_bg, False)))
            elif bot_on:
                add((LOWER, (hx(bot), transparent_bg, False)))
            else:
                add(None)
        cells.append(row)
    return cells


def render(img, mode=DEFAULT_MODE, alpha_cutoff=128):
    """The image as one printable string (24-bit color escapes)."""
    out = []
    for row in to_cells(img, mode, alpha_cutoff):
        line = []
        for cell in row:
            if cell is None:
                line.append("\033[0m ")
                continue
            ch, (fg, bg, _) = cell
            code = "38;2;%d;%d;%d" % tuple(int(fg[i:i + 2], 16) for i in (1, 3, 5))
            if bg:
                code += ";48;2;%d;%d;%d" % tuple(int(bg[i:i + 2], 16) for i in (1, 3, 5))
            line.append(f"\033[0;{code}m{ch}")
        out.append("".join(line) + "\033[0m")
    return "\n".join(out)


def show(path, scale=1, mode=DEFAULT_MODE):
    """Load and print an image. Animated files (name-N.png) play instead."""
    if frame_count(path) > 1:
        play(path, scale, mode)
        return
    if os.name == "nt":
        os.system("")   # turn on color escapes in old Windows consoles
    print(render(load(path).scaled(scale), mode))


def play(source, scale=1, mode=DEFAULT_MODE, loops=None):
    """Play an animation in place in the terminal. Ctrl+C stops it.
    source: a file path or an Animation. loops=None plays forever."""
    if os.name == "nt":
        os.system("")
    anim = load_animation(source) if isinstance(source, str) else source
    frames = [render(f, mode) for f in anim.scaled(scale).frames]
    rows = (anim.height * max(1, int(scale)) + 1) // 2
    out = sys.stdout
    out.write("\033[?25l")
    start = time.monotonic()
    shown = -1
    try:
        while True:
            elapsed = time.monotonic() - start
            done = int(elapsed * 1000 // anim.frame_ms)
            if loops is not None and done >= loops * len(frames):
                break
            i = done % len(frames)
            if i != shown:
                if shown != -1:
                    out.write(f"\033[{rows - 1}A\r" if rows > 1 else "\r")
                out.write(frames[i])
                out.flush()
                shown = i
            next_at = start + (done + 1) * anim.frame_ms / 1000
            time.sleep(max(0.0, next_at - time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        out.write("\033[0m\033[?25h\n")
        out.flush()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python pixelart.py image.png [scale] [bw|grey|color]")
    else:
        show(sys.argv[1],
             int(sys.argv[2]) if len(sys.argv) > 2 else 1,
             sys.argv[3] if len(sys.argv) > 3 else DEFAULT_MODE)
