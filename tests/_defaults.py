"""Tests must not depend on the live data/settings.yml (a maintainer may tune it). Importing this pins the defaults."""
import os
import sys
from pathlib import Path

os.environ["CHECK_ALLOW_PRIVATE"] = "1"   # must be set before checklib is imported (tests talk to localhost only)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import checklib as C
import settings as ST


def pin():
    C.SETTINGS.clear()
    C.SETTINGS.update(ST.DEFAULTS)


pin()
