"""Keep legacy imports and runtime hook assignments on the same module."""

import sys
from enemies import ai

sys.modules[__name__] = ai
