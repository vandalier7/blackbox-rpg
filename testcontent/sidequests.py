"""Keep the original content installer and imports pointing to one registry."""
import sys
from quests import side

sys.modules[__name__] = side
