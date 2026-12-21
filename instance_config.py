"""Settings for one organization's copy of the program.

Each organization runs from its own program folder. An optional instance.json
in that folder says which organization it is and keeps it apart from the
others on the same computer:

    {
      "name": "Foothill",
      "port": 8766,
      "data_folder": "~/Documents/Foothill data",
      "public_url": "https://foothill.cutnine.app"
    }

Only "name" is required. Without "data_folder" the data goes in
Documents/CutNine data - <name>. A folder with no instance.json runs exactly as
before (port 8765, Documents/CutNine data). CUTNINE_ settings set by hand (or the
older IDEV_ ones) still win over the file.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import IO, MutableMapping

from app_identity import SETTING_PREFIX, has_setting

FILE_NAME = "instance.json"
FIELDS = ("name", "port", "data_folder", "public_url")
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .&'_-]{0,59}")
LOCK_NAME = ".in-use.lock"


class InstanceError(ValueError):
    pass


def load(root: Path) -> dict:
    """The checked settings from root/instance.json, or {} when there is none."""
    path = root / FILE_NAME
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as exc:
        raise InstanceError(f"Couldn't read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise InstanceError(f"{path} isn't valid JSON (line {exc.lineno}): {exc.msg}") from exc
    if not isinstance(raw, dict):
        raise InstanceError(f"{path} should hold one {{...}} block of settings")
    unknown = sorted(set(raw) - set(FIELDS))
    if unknown:
        raise InstanceError(f"{path} has a setting this version doesn't know: {', '.join(unknown)}. "
                            f"Use {', '.join(FIELDS)}.")
    name = raw.get("name")
    if not isinstance(name, str) or not NAME_RE.fullmatch(name.strip()):
        raise InstanceError(f'{path} needs a "name" of up to 60 letters, numbers, spaces or . & \' _ -')
    settings: dict = {"name": name.strip()}
    if "port" in raw:
        port = raw["port"]
        if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535:
            raise InstanceError(f'{path}: "port" should be a number from 1024 to 65535')
        settings["port"] = port
    if "data_folder" in raw:
        folder = raw["data_folder"]
        if not isinstance(folder, str) or not folder.strip():
            raise InstanceError(f'{path}: "data_folder" should be a folder path')
        folder_path = Path(folder.strip()).expanduser()
        settings["data_folder"] = folder_path if folder_path.is_absolute() else root / folder_path
    if "public_url" in raw:
        url = raw["public_url"]
        if not isinstance(url, str) or not re.fullmatch(r"https?://[^\s/]+(/\S*)?", url.strip()):
            raise InstanceError(f'{path}: "public_url" should look like https://foothill.cutnine.app')
        settings["public_url"] = url.strip().rstrip("/")
    return settings


def apply(settings: dict, environ: MutableMapping[str, str] = os.environ) -> None:
    """Fill in the CUTNINE_ settings the program reads, leaving any already set."""
    if not settings:
        return
    values = {"INSTANCE": settings["name"]}
    if "port" in settings:
        values["PORT"] = str(settings["port"])
    if "data_folder" in settings:
        values["DATA"] = str(settings["data_folder"] / "data.json")
    if "public_url" in settings:
        values["PUBLIC_URL"] = settings["public_url"]
    for name, value in values.items():
        if not has_setting(name, environ):
            environ[SETTING_PREFIX + name] = value


def lock_data_folder(folder: Path) -> IO | None:
    """Claim `folder` for this process; None if another running copy holds it.
    Keep the returned file open: the claim ends when it closes or the process
    exits, so a crash never leaves the folder stuck."""
    folder.mkdir(parents=True, exist_ok=True)
    handle = open(folder / LOCK_NAME, "a+")
    try:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle
