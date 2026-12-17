"""Load the original simulator modules with their frozen import names."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# The six locked scripts import one another by unqualified name. Keep one
# simulator instance for both the experiment runners and the offline checks.
sys.path.insert(0, str(ROOT / "src"))
try:
    import fly, protocol, sim
    from . import winds
finally:
    sys.path.pop(0)

__all__ = ["ROOT", "fly", "protocol", "sim", "winds"]
