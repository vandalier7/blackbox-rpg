"""The game's own window: a terminal that can also draw high-res art.

    python demo.py            plays the game in it

The game still builds every screen as a grid of characters. Where that grid
would go to the terminal, tui.core.backend (this window) draws it instead, and
then paints any art the screens left on their layers on top. Without a window
nothing changes: the same screens run in a normal terminal.

app.py   the window, keys and the frame loop (main thread; the game runs in
         a second thread)
text.py  the character grid
art.py   the high-res layer
Needs pygame (or pygame-ce).
"""
