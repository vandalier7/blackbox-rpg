"""
tui.py - layered terminal UI for text games.

How it works
------------
- Every Layer is a 2D array of cells. A cell is either None (transparent)
  or (char, style). Style is (fg, bg, bold), with an optional fourth
  entry for underline. Text writers accept underline=True.
- The Screen stacks layers by z. To draw, it composes them: for each
  position on screen it takes the topmost non-transparent cell.
- It then diffs that against what is already on the terminal and only
  writes the cells that changed. No full clears (only once at start, and
  again if the terminal gets resized).
- After every render the cursor goes back to (0, 0). It is also hidden.

Colors: None (terminal default), a name ('red', 'gray', 'bright_cyan'...),
a 256-color int (0-255), or a hex string '#ff8800'.

Basic use
---------
    import tui

    with tui.Terminal() as scr:
        menu = tui.Menu(scr, 2, 2, 24, 8, title="Main", options=[
            tui.Option("Say hi", lambda: tui.notify(scr, "hi")),
            tui.Option("Quit",   lambda: -1),      # negative = close menu
        ])
        menu.run()

Rule for option functions: return a negative number to close the menu
(run() returns that number). Return anything else to stay in the menu.
Don't print() while the UI is running, use panels/notify instead.
"""

# tui is a package now; everything is still reachable as tui.Name.
#   core    colours, layers, screen, terminal, keys
#   panel   Panel, Bar, WaitBar
#   clock   game clock and jobs
#   popups  toast, report, wait, notify, confirm, text_input
#   talk    Speaker, Conversation, ConversationPanel
#   menus   InfoPanel, NumberTicker, Option, Menu, HMenu, TabbedMenu
#   images  load_image, load_frames, image_panel
from . import core
from .core import *
from .core import _sfx, _centered
from .popups import _flush_input
from .panel import *
from .clock import *
from .popups import *
from .talk import *
from .menus import *
from .images import *
