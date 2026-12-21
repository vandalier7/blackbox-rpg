"""Enemy data is available before combat finishes importing."""

from .catalog import ENEMIES


def install(game_module=None):
    from .ai import install as register
    register(game_module)
