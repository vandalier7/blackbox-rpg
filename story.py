"""Compatibility imports for game content and saved speaker names."""
from quests.story import *
from quests.skips import *
from quests.main import FIRST_QUEST, QUESTS as _main_quests

# Content installers extend this list without changing the main catalogue.
QUESTS = list(_main_quests)
from quests import story as _story, skips as _skips


def __getattr__(name):
    if hasattr(_story, name):
        return getattr(_story, name)
    return getattr(_skips, name)
