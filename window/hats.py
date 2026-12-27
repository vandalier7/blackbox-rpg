"""Clest wears the headgear she has equipped: her pictures with it on.

Every kind of headgear is a folder in images/clest with all five of her
pictures (stand, low, dip, back, back_hand), drawn with it on; the same names
in images/clest itself are without. To change a look, edit those PNGs. To give
another kind a look: a folder, and a line in LOOKS. Vests, leggings and boots
never show, and at home in the Lotus she takes it off.

icons.portrait() asks worn() which of them to use, and so does attacks.py.
"""
import threading
from contextlib import contextmanager
from functools import lru_cache, wraps

import icons
from . import wield

# an item by its name, or all headgear of a kind (items/armor) -> its folder
LOOKS = {"Leather": "leather_cap", "Chain": "chain_coif", "Metal": "iron_helm"}
_here = threading.local()                    # (the loader draws at the same time)


def worn():
    """The folder of what she has on her head now, or None."""
    if getattr(_here, "off", 0):
        return None
    if hasattr(_here, "other"):
        return _here.other
    try:
        name = wield.game.equipment["Clest"].get("Headgear")
    except (AttributeError, KeyError):       # (no game yet, or something that only looks like one)
        return None
    return folder(name)


def folder(name):
    """The pictures of her with this headgear on, or None."""
    if not name:
        return None
    from items.armor import ARMOR            # (enchanted ones are in it too)
    return LOOKS.get(name) or name in ARMOR and LOOKS.get(ARMOR[name].kind) or None


@contextmanager
def off():
    """Whatever is drawn inside of it shows her without."""
    _here.off = getattr(_here, "off", 0) + 1
    try:
        yield
    finally:
        _here.off -= 1


@contextmanager
def wearing(look):
    """Whatever is drawn inside of it shows her with this folder's headgear
    (None: nothing), whoever plays: the saves on the first menu."""
    _here.other = look
    try:
        yield
    finally:
        del _here.other


def kept(size):
    """lru_cache for a picture of her: one for everything she can wear."""
    def wrap(make):
        cached = lru_cache(size)(lambda hat, *args, **more: make(*args, **more))
        return wraps(make)(lambda *args, **more: cached(worn(), *args, **more))
    return wrap


icons.worn = worn
