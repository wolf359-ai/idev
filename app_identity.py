"""The program's name as people see it, and the names it gives to things on disk.

Change APP_NAME here to rename the program on screen, and APP_NAME at the top
of static/app.js to match. Installs from before the rename to CutNine still
work: their IDEV_ settings are read when no CUTNINE_ one is set, and their
"idev data" and "idev backups" folders are renamed the first time they're used.
"""

import os
from typing import Mapping

APP_NAME = "CutNine"

SETTING_PREFIX = "CUTNINE_"
LEGACY_SETTING_PREFIX = "IDEV_"

DATA_DIR_NAME = "CutNine data"
LEGACY_DATA_DIR_NAME = "idev data"


def setting(name: str, default: str | None = None, environ: Mapping[str, str] | None = None) -> str | None:
    """CUTNINE_<name>, else the older IDEV_<name>, else `default`."""
    environ = os.environ if environ is None else environ
    for prefix in (SETTING_PREFIX, LEGACY_SETTING_PREFIX):
        value = environ.get(prefix + name)
        if value is not None:
            return value
    return default


def has_setting(name: str, environ: Mapping[str, str] | None = None) -> bool:
    return setting(name, environ=environ) is not None
