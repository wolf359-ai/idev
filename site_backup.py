"""Full-site backups for Site Admin → Backups.

A backup is a zip of the live data (data.json) plus every file folder next to
it: photos, attachments, cards, resources, store and social images. With a
password it is wrapped in an encrypted container instead, so a copy sitting
in OneDrive or Google Drive can't be read without that password.

OneDrive and Google Drive are reached through their desktop apps' sync
folders on this computer, so no cloud sign-in or API keys are needed.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

from app_identity import APP_NAME

ARCHIVE_FORMAT = 1
MANIFEST_NAME = "idev-backup.json"
DATA_NAME = "data.json"
FILES_PREFIX = "files/"
# Data-folder entries that are never copied: the live file (written from
# memory instead), the per-save snapshots, the support log, leftovers and
# downloaded programs (cloudflared for the public link).
SKIP_NAMES = {"data.json", "data.json.tmp", "data.json.moved", "data_backups", "support_log.json", ".restore-staging", ".restore-old", "tools"}
BACKUP_FOLDER_NAME = "CutNine backups"
# Names from before the program was called CutNine; still read, never written.
LEGACY_BACKUP_FOLDER_NAME = "idev backups"
BACKUP_NAME_RE = re.compile(
    r"(?:cutnine|idev)-backup-(\d{4}-\d{2}-\d{2}-\d{6})(?:-(\d+))?\.(?:zip|cutninebackup|idevbackup)"
)
PLAIN_SUFFIX = ".zip"
ENCRYPTED_SUFFIX = ".cutninebackup"
ENCRYPTED_SUFFIXES = (ENCRYPTED_SUFFIX, ".idevbackup")

MAGIC = b"IDEVBAK1"
SALT_BYTES = 16
NONCE_BYTES = 16
TAG_BYTES = 32
KDF_ITERATIONS = 600_000
HEADER_BYTES = len(MAGIC) + SALT_BYTES + 4 + NONCE_BYTES
CHUNK = 1024 * 1024
MIN_PASSWORD = 8

FREQUENCIES = ("off", "daily", "weekly", "monthly")
DESTINATIONS = ("local", "onedrive", "google", "folder")
KEEP_CHOICES = (5, 10, 20, 30, 0)


class BackupPasswordError(ValueError):
    """The password doesn't open this backup (or the file was changed)."""


# --- Encryption -------------------------------------------------------------
# PBKDF2-HMAC-SHA256 stretches the password; SHAKE-256 keyed with a per-file
# subkey is the stream cipher and HMAC-SHA256 authenticates the whole file
# (encrypt-then-MAC). Everything is in the standard library, so a coach's
# computer needs nothing extra installed.


def derive_master_key(password: str, salt: bytes, iterations: int = KDF_ITERATIONS) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, 32)


def new_key_record(password: str) -> dict:
    """What Backups settings keep so scheduled runs can encrypt without the
    password itself."""
    salt = secrets.token_bytes(SALT_BYTES)
    return {
        "salt": base64.b64encode(salt).decode("ascii"),
        "iterations": KDF_ITERATIONS,
        "key": base64.b64encode(derive_master_key(password, salt)).decode("ascii"),
    }


def _subkeys(master: bytes, nonce: bytes) -> tuple[bytes, bytes]:
    enc = hmac.new(master, b"idev-backup-enc" + nonce, hashlib.sha256).digest()
    mac = hmac.new(master, b"idev-backup-mac" + nonce, hashlib.sha256).digest()
    return enc, mac


def _xor_chunk(data: bytes, enc_key: bytes, index: int) -> bytes:
    stream = hashlib.shake_256(enc_key + index.to_bytes(8, "big")).digest(len(data))
    return (int.from_bytes(data, "little") ^ int.from_bytes(stream, "little")).to_bytes(len(data), "little")


def encrypt_file(src: Path, dst: Path, key_record: dict) -> None:
    salt = base64.b64decode(key_record["salt"])
    iterations = int(key_record["iterations"])
    master = base64.b64decode(key_record["key"])
    nonce = secrets.token_bytes(NONCE_BYTES)
    enc_key, mac_key = _subkeys(master, nonce)
    header = MAGIC + salt + iterations.to_bytes(4, "big") + nonce
    mac = hmac.new(mac_key, header, hashlib.sha256)
    with open(src, "rb") as reader, open(dst, "wb") as writer:
        writer.write(header)
        index = 0
        while True:
            chunk = reader.read(CHUNK)
            if not chunk:
                break
            out = _xor_chunk(chunk, enc_key, index)
            mac.update(out)
            writer.write(out)
            index += 1
        writer.write(mac.digest())


def is_encrypted(path: Path) -> bool:
    try:
        with open(path, "rb") as handle:
            return handle.read(len(MAGIC)) == MAGIC
    except OSError:
        return False


def decrypt_file(src: Path, dst: Path, password: str) -> None:
    size = src.stat().st_size
    if size < HEADER_BYTES + TAG_BYTES:
        raise ValueError(f"This file isn't a {APP_NAME} backup")
    with open(src, "rb") as reader:
        header = reader.read(HEADER_BYTES)
        if not header.startswith(MAGIC):
            raise ValueError(f"This file isn't a {APP_NAME} backup")
        offset = len(MAGIC)
        salt = header[offset:offset + SALT_BYTES]
        iterations = int.from_bytes(header[offset + SALT_BYTES:offset + SALT_BYTES + 4], "big")
        nonce = header[offset + SALT_BYTES + 4:]
        if not 1 <= iterations <= 10_000_000:
            raise ValueError(f"This file isn't a {APP_NAME} backup")
        enc_key, mac_key = _subkeys(derive_master_key(password, salt, iterations), nonce)
        body = size - HEADER_BYTES - TAG_BYTES
        mac = hmac.new(mac_key, header, hashlib.sha256)
        remaining = body
        while remaining:
            chunk = reader.read(min(CHUNK, remaining))
            if not chunk:
                raise ValueError("This backup file is cut short")
            mac.update(chunk)
            remaining -= len(chunk)
        if not hmac.compare_digest(mac.digest(), reader.read(TAG_BYTES)):
            raise BackupPasswordError("That password doesn't open this backup")
        reader.seek(HEADER_BYTES)
        remaining = body
        index = 0
        with open(dst, "wb") as writer:
            while remaining:
                chunk = reader.read(min(CHUNK, remaining))
                writer.write(_xor_chunk(chunk, enc_key, index))
                remaining -= len(chunk)
                index += 1


# --- Archives ---------------------------------------------------------------


def _included_entries(data_dir: Path, skip: set[Path]) -> list[Path]:
    if not data_dir.is_dir():
        return []
    entries = []
    for entry in sorted(data_dir.iterdir()):
        if entry.name in SKIP_NAMES or entry.name.endswith(".tmp") or entry.resolve() in skip:
            continue
        entries.append(entry)
    return entries


def build_archive(data_json: str, data_dir: Path, out_path: Path, manifest: dict, skip: set[Path] | None = None) -> dict:
    """Write a backup zip. Returns counts for the manifest/history."""
    skip = {p.resolve() for p in (skip or set())}
    files = 0
    total = 0
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.writestr(DATA_NAME, data_json)
        for entry in _included_entries(data_dir, skip):
            paths = [entry] if entry.is_file() else sorted(p for p in entry.rglob("*") if p.is_file())
            for path in paths:
                if path.name.endswith(".tmp") or any(parent.resolve() in skip for parent in [path, *path.parents]):
                    continue
                rel = path.relative_to(data_dir).as_posix()
                try:
                    archive.write(path, FILES_PREFIX + rel)
                except OSError:
                    continue
                files += 1
                total += path.stat().st_size
        archive.writestr(MANIFEST_NAME, json.dumps({**manifest, "format": ARCHIVE_FORMAT, "files": files}, indent=2))
    return {"files": files, "file_bytes": total}


def read_archive(zip_path: Path) -> tuple[dict, dict]:
    """The manifest and parsed data.json of a backup zip, or ValueError."""
    try:
        with zipfile.ZipFile(zip_path) as archive:
            names = set(archive.namelist())
            if MANIFEST_NAME not in names or DATA_NAME not in names:
                raise ValueError(f"This file isn't a {APP_NAME} backup")
            manifest = json.loads(archive.read(MANIFEST_NAME).decode("utf-8"))
            data = json.loads(archive.read(DATA_NAME).decode("utf-8"))
    except (zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError, KeyError) as exc:
        raise ValueError(f"This file isn't a {APP_NAME} backup, or it is damaged") from exc
    if not isinstance(manifest, dict) or not isinstance(data, dict):
        raise ValueError(f"This file isn't a {APP_NAME} backup")
    if int(manifest.get("format") or 0) > ARCHIVE_FORMAT:
        raise ValueError(f"This backup was made by a newer version of {APP_NAME}. Update {APP_NAME}, then restore it.")
    return manifest, data


def extract_files(zip_path: Path, dest: Path) -> int:
    """Unpack the backup's files/ into `dest`, refusing paths that escape it."""
    dest.mkdir(parents=True, exist_ok=True)
    root = dest.resolve()
    count = 0
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            if info.is_dir() or not info.filename.startswith(FILES_PREFIX):
                continue
            rel = info.filename[len(FILES_PREFIX):]
            target = (dest / rel).resolve()
            if not rel or root not in target.parents:
                raise ValueError("This backup has a file outside the data folder and wasn't restored")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as reader, open(target, "wb") as writer:
                shutil.copyfileobj(reader, writer, CHUNK)
            count += 1
    return count


def swap_in_files(data_dir: Path, staged: Path, skip: set[Path] | None = None) -> None:
    """Replace the data folder's file folders with the staged ones. The old
    ones are set aside first so a failure part-way can be put back."""
    skip = {p.resolve() for p in (skip or set())}
    old = data_dir / ".restore-old"
    if old.exists():
        shutil.rmtree(old, ignore_errors=True)
    old.mkdir()
    moved: list[str] = []
    placed: list[str] = []
    try:
        for entry in _included_entries(data_dir, skip):
            entry.rename(old / entry.name)
            moved.append(entry.name)
        for entry in sorted(staged.iterdir()) if staged.is_dir() else []:
            if (data_dir / entry.name).exists():
                continue
            entry.rename(data_dir / entry.name)
            placed.append(entry.name)
    except OSError:
        for name in placed:
            (data_dir / name).rename(staged / name)
        for name in moved:
            (old / name).rename(data_dir / name)
        raise
    shutil.rmtree(old, ignore_errors=True)


# --- Where backups go -------------------------------------------------------


def _first_dir(candidates: list[Path]) -> Path | None:
    for path in candidates:
        try:
            if path.is_dir():
                return path
        except OSError:
            continue
    return None


def cloud_folders(home: Path | None = None, env: dict | None = None) -> dict:
    """The OneDrive and Google Drive folders their desktop apps keep in sync
    on this computer, or None when the app isn't installed and signed in."""
    home = home or Path.home()
    env = os.environ if env is None else env
    cloud = home / "Library" / "CloudStorage"
    onedrive = [Path(env[k]) for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial") if env.get(k)]
    try:
        onedrive += sorted(cloud.glob("OneDrive*")) + sorted(home.glob("OneDrive*"))
    except OSError:
        pass
    google: list[Path] = []
    try:
        for root in sorted(cloud.glob("GoogleDrive*")):
            google += [root / "My Drive", root]
    except OSError:
        pass
    google += [home / "Google Drive" / "My Drive", home / "My Drive", home / "Google Drive"]
    if os.name == "nt":
        google += [Path(f"{letter}:/My Drive") for letter in "GHIJKLMNOPQRSTUVWXYZDEF"]
    return {"onedrive": _first_dir(onedrive), "google": _first_dir(google)}


def backup_filename(when: datetime, encrypted: bool, folder: Path) -> str:
    stem = "cutnine-backup-" + when.strftime("%Y-%m-%d-%H%M%S")
    suffix = ENCRYPTED_SUFFIX if encrypted else PLAIN_SUFFIX
    name = stem + suffix
    n = 2
    while (folder / name).exists():
        name = f"{stem}-{n}{suffix}"
        n += 1
    return name


def adopt_old_folder(folder: Path, old_name: str) -> Path:
    """`folder`, after renaming its sibling `old_name` to it the first time.
    The old folder when the rename isn't possible."""
    old = folder.with_name(old_name)
    if folder.exists() or not old.is_dir():
        return folder
    try:
        old.rename(folder)
    except OSError:
        return old
    return folder


def _backup_order(path: Path) -> tuple[str, int]:
    match = BACKUP_NAME_RE.fullmatch(path.name)
    return (match.group(1), int(match.group(2) or 1)) if match else ("", 0)


def list_backups(folder: Path | None) -> list[Path]:
    """Backups in `folder`, newest first."""
    if not folder or not folder.is_dir():
        return []
    try:
        found = [p for p in folder.iterdir() if p.is_file() and BACKUP_NAME_RE.fullmatch(p.name)]
    except OSError:
        return []
    return sorted(found, key=_backup_order, reverse=True)


def prune(folder: Path, keep: int) -> int:
    if keep <= 0:
        return 0
    removed = 0
    for old in list_backups(folder)[keep:]:
        try:
            old.unlink()
            removed += 1
        except OSError:
            pass
    return removed


# --- Schedule ---------------------------------------------------------------


def next_run(schedule: dict, after: datetime) -> datetime | None:
    """The next scheduled time strictly after `after`. Both are naive local
    wall-clock times, so 2:00 stays 2:00 across daylight-saving changes."""
    frequency = schedule.get("frequency")
    if frequency not in ("daily", "weekly", "monthly"):
        return None
    hour, minute = (int(x) for x in str(schedule.get("time") or "02:00").split(":"))
    after = after.replace(tzinfo=None)
    candidate = after.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if frequency == "daily":
        if candidate <= after:
            candidate += timedelta(days=1)
        return candidate
    if frequency == "weekly":
        weekday = int(schedule.get("weekday", 0))
        candidate += timedelta(days=(weekday - candidate.weekday()) % 7)
        if candidate <= after:
            candidate += timedelta(days=7)
        return candidate
    day = int(schedule.get("day", 1))
    candidate = candidate.replace(day=day)
    if candidate <= after:
        year, month = (candidate.year + 1, 1) if candidate.month == 12 else (candidate.year, candidate.month + 1)
        candidate = candidate.replace(year=year, month=month)
    return candidate
