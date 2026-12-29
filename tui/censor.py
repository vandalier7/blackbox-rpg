"""tui.censor - milder words instead of the curse words, in builds.

What is written in the quests stays as it is: the words change as they are
shown. WORDS says which, and CENSOR whether."""

import re

from . import core

# The censorship flag. None: on in every build (the .exe and the APK), off when
# the game runs from its files. True: always on. False: always off, in builds too.
CENSOR = None

# curse -> what is said instead. A longer one goes before one it begins with.
# Endings stay (shitheads -> idiots, bullshit -> bullcrap, shitty -> crappy).
WORDS = {
    "shithead": "idiot",
    "shitt": "crapp",
    "shit": "crap",
}
BEFORE = "bull|horse|bat"                    # may be stuck to the front of one

_FIND = re.compile(rf"\b(?:(an?)([\s\u00a5]+))?({BEFORE})?({'|'.join(WORDS)})", re.IGNORECASE)


def _like(word, new):
    """The new word with the capitals of the old one."""
    return new.upper() if word.isupper() else new.capitalize() if word[0].isupper() else new


def _milder(found):
    article, gap, front, curse = found.groups()
    new = _like(curse, WORDS[curse.lower()])
    if not article:
        return (front or "") + new
    fits = "an" if (front or new)[0].lower() in "aeiou" else "a"
    return article[0] + (fits[1:].upper() if curse.isupper() and article[0].isupper() else fits[1:]) + gap + (front or "") + new


def clean(text):
    """The text as it may be shown."""
    if not (core.BUILT if CENSOR is None else CENSOR):
        return text
    return _FIND.sub(_milder, text)
