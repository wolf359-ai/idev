"""Read contacts exported from Google Contacts (Gmail), Yahoo Mail, Outlook,
iPhone or Mac Contacts, or a club spreadsheet: CSV files by their column
names and vCard (.vcf) files card by card. Uses the standard library only."""

from __future__ import annotations

import csv
import io
import quopri
import re

MAX_IMPORT_BYTES = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 2000
IMPORT_TYPES = (".csv", ".vcf", ".txt")


class ImportError_(ValueError):
    pass


def _key(header: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (header or "").casefold())


FIRST = {"firstname", "first", "givenname", "fname", "parentfirstname", "guardianfirstname", "contactfirstname"}
LAST = {"lastname", "last", "familyname", "surname", "lname", "parentlastname", "guardianlastname", "contactlastname"}
NAME = {"name", "fullname", "displayname", "contactname", "parentname", "guardianname", "parent", "guardian",
        "contact", "parentguardian", "parentguardianname", "fileas"}
PLAYER = {"player", "playername", "players", "playerfullname", "child", "childname", "children", "athlete",
          "athletename", "kid", "student", "son", "daughter"}
PLAYER_FIRST = {"playerfirstname", "childfirstname", "athletefirstname"}
PLAYER_LAST = {"playerlastname", "childlastname", "athletelastname"}
RELATIONSHIP = {"relationship", "relation", "relationtoplayer", "relationshiptoplayer", "role"}
NOTES = {"notes", "note"}
ORGANIZATION = {"organization", "organizationname", "organization1name", "company"}
NOT_THEIRS = ("player", "child", "athlete", "kid", "student")


def _first_value(value: str) -> str:
    """Google puts several values in one cell joined by " ::: "."""
    return (value or "").split(":::")[0].strip()


def _decode(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def parse_contacts(filename: str, data: bytes) -> tuple[str, list[dict]]:
    """The file's kind and its contacts, each with first_name, last_name,
    name, email, phone, player, relationship, notes and organization (any
    of which can be blank)."""
    if not data or not data.strip():
        raise ImportError_("That file is empty")
    if len(data) > MAX_IMPORT_BYTES:
        raise ImportError_("That file is too big to import (5 MB at most)")
    if data[:2] == b"PK" or (filename or "").lower().endswith((".xlsx", ".xls", ".numbers")):
        raise ImportError_("Save the spreadsheet as CSV (File, Save as or Download, CSV) and import that")
    text = _decode(data)
    if re.search(r"^BEGIN:VCARD", text, re.I | re.M):
        rows = parse_vcards(text)
        kind = "vCard"
    else:
        kind, rows = parse_csv(text)
    rows = [r for r in rows if r["name"] or r["first_name"] or r["last_name"] or r["email"] or r["phone"]]
    if not rows:
        raise ImportError_("No contacts found in that file. Check it has a header row with names, emails or phones.")
    if len(rows) > MAX_IMPORT_ROWS:
        raise ImportError_(f"That file has more than {MAX_IMPORT_ROWS} contacts. Split it into smaller files.")
    return kind, rows


def _blank() -> dict:
    return {k: "" for k in ("first_name", "last_name", "name", "email", "phone", "player", "relationship", "notes", "organization")}


def parse_csv(text: str) -> tuple[str, list[dict]]:
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    try:
        header = next(reader)
    except StopIteration:
        raise ImportError_("That file is empty") from None
    keys = [_key(h) for h in header]
    known = FIRST | LAST | NAME | PLAYER | {"email", "emailaddress", "phone", "mobile"}
    if not any(k in known or "email" in k or "phone" in k for k in keys):
        raise ImportError_("Couldn't find the column names. The first row should name the columns, like First Name, Last Name, Email, Phone.")
    if "email1value" in keys or "phone1value" in keys:
        kind = "Google Contacts"
    elif "emailaddress" in keys and ("mobilephone" in keys or "businessphone" in keys):
        kind = "Outlook"
    elif "first" in keys and "last" in keys and "email" in keys:
        kind = "Yahoo Mail"
    else:
        kind = "Spreadsheet"

    def col(names: set[str]) -> int | None:
        return next((i for i, k in enumerate(keys) if k in names), None)

    def theirs(k: str) -> bool:
        return not any(w in k for w in NOT_THEIRS) and not k.endswith(("type", "label"))

    email_cols = [i for i, k in enumerate(keys) if ("email" in k or k == "mail") and theirs(k)]
    mobile_cols = [i for i, k in enumerate(keys) if ("mobile" in k or "cell" in k) and theirs(k)]
    phone_cols = [i for i, k in enumerate(keys) if "phone" in k and theirs(k)]
    phone_cols += [i for i, k in enumerate(keys) if k in ("home", "work", "homephone", "businessphone")]
    google_types = {i: keys.index(k[:-5] + "type") for i, k in enumerate(keys) if re.fullmatch(r"phone\d+value", k) and k[:-5] + "type" in keys}
    picks = {
        "first_name": col(FIRST), "last_name": col(LAST), "name": col(NAME), "relationship": col(RELATIONSHIP),
        "notes": col(NOTES), "organization": col(ORGANIZATION), "player": col(PLAYER),
    }
    player_first, player_last = col(PLAYER_FIRST), col(PLAYER_LAST)

    rows = []
    for record in reader:
        if not any(cell.strip() for cell in record):
            continue
        cell = lambda i: _first_value(record[i]) if i is not None and i < len(record) else ""  # noqa: E731
        row = _blank()
        for field, i in picks.items():
            row[field] = " ".join(cell(i).split()) if field != "notes" else cell(i)
        if not row["player"] and (player_first is not None or player_last is not None):
            row["player"] = f"{cell(player_first)} {cell(player_last)}".strip()
        row["email"] = next((cell(i) for i in email_cols if "@" in cell(i)), "")
        mobile = next((cell(i) for i, t in google_types.items() if cell(i) and re.search(r"mobile|cell", cell(t), re.I)), "")
        row["phone"] = mobile or next((cell(i) for i in mobile_cols + phone_cols if cell(i)), "")
        rows.append(row)
    return kind, rows


def _unescape(value: str) -> str:
    return re.sub(r"\\([\\,;nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), value)


def _split_unescaped(value: str, sep: str = ";") -> list[str]:
    parts, buf, i = [], "", 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            buf += value[i:i + 2]
            i += 2
            continue
        if ch == sep:
            parts.append(buf)
            buf = ""
        else:
            buf += ch
        i += 1
    parts.append(buf)
    return [_unescape(p).strip() for p in parts]


def parse_vcards(text: str) -> list[dict]:
    lines: list[str] = []
    for raw in re.split(r"\r\n|\r|\n", text):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        elif raw.endswith("=") and lines and "QUOTED-PRINTABLE" in lines[-1].upper() and lines[-1].endswith("="):
            lines[-1] = lines[-1][:-1] + raw
        else:
            lines.append(raw)
    rows: list[dict] = []
    card: dict | None = None
    for line in lines:
        if ":" not in line:
            continue
        head, value = line.split(":", 1)
        parts = head.split(";")
        prop = parts[0].split(".")[-1].upper()
        params = ";".join(parts[1:]).upper()
        if prop == "BEGIN" and value.strip().upper() == "VCARD":
            card = {**_blank(), "_tel": [], "_email": []}
            continue
        if card is None:
            continue
        if prop == "END":
            phones = card.pop("_tel")
            emails = card.pop("_email")
            card["phone"] = next((v for v, p in phones if re.search(r"CELL|MOBILE|IPHONE", p)), phones[0][0] if phones else "")
            card["email"] = next((v for v, p in emails if "PREF" in p), emails[0][0] if emails else "")
            rows.append(card)
            card = None
            continue
        if "QUOTED-PRINTABLE" in params:
            charset = re.search(r"CHARSET=([\w-]+)", params)
            value = quopri.decodestring(value.encode("latin-1", "replace")).decode(charset.group(1) if charset else "utf-8", "replace")
        if prop == "N":
            names = _split_unescaped(value) + ["", ""]
            card["last_name"], card["first_name"] = " ".join(names[0].split()), " ".join(names[1].split())
        elif prop == "FN":
            card["name"] = " ".join(_unescape(value).split())
        elif prop == "TEL":
            phone = re.sub(r"^tel:", "", _unescape(value).strip(), flags=re.I)
            if phone:
                card["_tel"].append((phone, params))
        elif prop == "EMAIL":
            email = re.sub(r"^mailto:", "", _unescape(value).strip(), flags=re.I)
            if "@" in email:
                card["_email"].append((email, params))
        elif prop == "NOTE":
            card["notes"] = _unescape(value).strip()
        elif prop == "ORG":
            card["organization"] = " ".join(_split_unescaped(value)[0].split())
    return rows
