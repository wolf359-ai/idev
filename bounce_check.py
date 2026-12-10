"""Read "couldn't deliver" bounce reports from the sending mailbox. Standard
library only.

idev tags every email it sends with its own Message-ID. A bounce report
(RFC 3464, what Gmail, Yahoo, iCloud and AOL send) names the address that
failed, why, and usually quotes the original message's headers, so each
bounce can be matched to the email it answers. The mailbox is opened
read-only and messages are fetched with BODY.PEEK, so nothing in it changes:
bounces stay unread and in place.
"""

from __future__ import annotations

import email
import imaplib
import re
import ssl
from dataclasses import dataclass
from datetime import date
from email import policy
from email.message import Message

IMAP_PORT = 993
MAX_FETCH = 200

# Sending servers whose mailbox can be read with the same app password.
IMAP_HOSTS = {
    "smtp.gmail.com": "imap.gmail.com",
    "smtp.googlemail.com": "imap.gmail.com",
    "smtp.mail.yahoo.com": "imap.mail.yahoo.com",
    "smtp.mail.me.com": "imap.mail.me.com",
    "smtp.aol.com": "imap.aol.com",
}
# Microsoft turned off app-password (basic) sign-in for reading mail, so
# these need a Microsoft sign-in that idev doesn't have yet.
UNSUPPORTED = ("outlook.", "office365.", "hotmail.", "live.com")

BOUNCE_SENDER_RE = re.compile(r"mailer-daemon|postmaster|mail delivery", re.I)
BOUNCE_SUBJECT_RE = re.compile(
    r"undeliver|delivery status notification|delivery (has )?failed|failure notice|returned mail|"
    r"mail delivery failed|could not be delivered|delivery failure",
    re.I,
)
EMAIL_IN_TEXT_RE = re.compile(r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
MESSAGE_ID_RE = re.compile(r"<[^<>\s]+@[^<>\s]+>")


@dataclass
class Bounce:
    recipient: str
    status: str
    reason: str
    message_ids: tuple[str, ...]

    @property
    def permanent(self) -> bool:
        """5.x.x means the address itself is wrong (no such mailbox); 4.x.x
        (mailbox full, try later) may still work next time."""
        return not self.status.startswith("4")


def imap_host_for(smtp_host: str) -> str | None:
    """The mailbox server that goes with a sending server, or None when it
    can't be read with an app password."""
    host = (smtp_host or "").strip().casefold()
    if not host or any(mark in host for mark in UNSUPPORTED):
        return None
    if host in IMAP_HOSTS:
        return IMAP_HOSTS[host]
    if host.startswith("smtp."):
        return "imap." + host[len("smtp."):]
    return None


def _text(part: Message) -> str:
    try:
        content = part.get_content()
    except (LookupError, ValueError, AttributeError):
        payload = part.get_payload(decode=True)
        content = payload.decode("utf-8", "replace") if isinstance(payload, bytes) else str(payload or "")
    if isinstance(content, bytes):
        return content.decode("utf-8", "replace")
    if isinstance(content, Message):
        return content.as_string()
    return str(content)


def _status_blocks(part: Message) -> list[dict]:
    """The per-recipient field blocks of a message/delivery-status part."""
    payload = part.get_payload()
    blocks: list[dict] = []
    if isinstance(payload, list):
        for sub in payload:
            blocks.append({k.casefold(): str(v) for k, v in sub.items()})
    else:
        for chunk in re.split(r"\n\s*\n", str(payload or "")):
            fields = {}
            for line in chunk.splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    fields[key.strip().casefold()] = value.strip()
            if fields:
                blocks.append(fields)
    return blocks


def _address(value: str) -> str:
    """'rfc822; Name@Example.com' -> 'name@example.com'."""
    value = value.split(";", 1)[-1].strip().strip("<>")
    found = EMAIL_IN_TEXT_RE.search(value)
    return found.group(0).casefold() if found else ""


def _reason(diagnostic: str, status: str) -> str:
    text = re.sub(r"^\s*smtp;\s*", "", diagnostic or "", flags=re.I)
    text = " ".join(text.split())
    if not text:
        return {"5.1.1": "that mailbox doesn't exist", "5.2.2": "that mailbox is full"}.get(status, "the mail server couldn't deliver it")
    return text[:240]


def is_bounce(msg: Message) -> bool:
    if msg.get_content_type() == "multipart/report" and msg.get_param("report-type", "").casefold() == "delivery-status":
        return True
    return bool(BOUNCE_SENDER_RE.search(str(msg.get("From", ""))) and BOUNCE_SUBJECT_RE.search(str(msg.get("Subject", ""))))


def parse_bounce(raw: bytes) -> list[Bounce]:
    """Failed recipients in a bounce report ([] when it isn't one). Delayed
    ("still trying") reports are ignored."""
    msg = email.message_from_bytes(raw, policy=policy.default)
    if not is_bounce(msg):
        return []
    ids: list[str] = []
    found: list[Bounce] = []
    blocks: list[dict] = []
    texts: list[str] = []
    for part in msg.walk():
        kind = part.get_content_type()
        if kind == "message/delivery-status":
            blocks.extend(_status_blocks(part))
        elif kind == "message/rfc822":
            inner = part.get_payload()
            inner = inner[0] if isinstance(inner, list) and inner else inner
            if isinstance(inner, Message) and inner.get("Message-ID"):
                ids.append(str(inner["Message-ID"]).strip())
        elif kind == "text/rfc822-headers":
            header = re.search(r"(?im)^message-id:\s*(.+)$", _text(part))
            if header:
                ids += MESSAGE_ID_RE.findall(header.group(1))
        elif kind == "text/plain":
            texts.append(_text(part))
    for header in ("In-Reply-To", "References"):
        ids += MESSAGE_ID_RE.findall(str(msg.get(header, "")))
    if not ids:
        for text in texts:
            match = re.search(r"(?im)^\s*message-id:\s*(<[^>]+>)", text)
            if match:
                ids.append(match.group(1))
    ids = list(dict.fromkeys(i.strip() for i in ids if i.strip()))
    for block in blocks:
        recipient = _address(block.get("final-recipient") or block.get("original-recipient") or "")
        action = block.get("action", "failed").casefold()
        if not recipient or action != "failed":
            continue
        status = (block.get("status") or "5.0.0").split()[0]
        found.append(Bounce(recipient, status, _reason(block.get("diagnostic-code", ""), status), tuple(ids)))
    if not found and not blocks:
        failed = [a.strip() for a in str(msg.get("X-Failed-Recipients", "")).split(",") if a.strip()]
        reason = ""
        for text in texts:
            line = next((ln.strip() for ln in text.splitlines() if re.search(r"\b5\d\d\b|does not exist|unknown user|no such user", ln, re.I)), "")
            if line:
                reason = " ".join(line.split())[:240]
                break
        for recipient in failed:
            found.append(Bounce(recipient.casefold(), "5.0.0", reason or "the mail server couldn't deliver it", tuple(ids)))
        if not failed and ids:
            for text in texts:
                for address in dict.fromkeys(a.casefold() for a in EMAIL_IN_TEXT_RE.findall(text)):
                    found.append(Bounce(address, "5.0.0", reason or "the mail server couldn't deliver it", tuple(ids)))
    return found


def fetch_bounces(host: str, user: str, password: str, after_uid: int, uidvalidity: str, since: date,
                  connect=None) -> dict:
    """Bounce reports in INBOX newer than `after_uid`, read-only. When the
    mailbox's UIDVALIDITY changed (or on the first check) it starts again from
    `since`. Returns {"uidvalidity", "last_uid", "reports": [(uid, raw)]}."""
    box = connect() if connect else imaplib.IMAP4_SSL(host, IMAP_PORT, ssl_context=ssl.create_default_context(), timeout=30)
    try:
        box.login(user, password)
        typ, _ = box.select("INBOX", readonly=True)
        if typ != "OK":
            raise OSError("Couldn't open the inbox")
        validity = ""
        typ, data = box.response("UIDVALIDITY")
        if data and data[0]:
            validity = data[0].decode() if isinstance(data[0], bytes) else str(data[0])
        start = after_uid if validity and validity == uidvalidity else 0
        criteria = ["SINCE", since.strftime("%d-%b-%Y")] if not start else ["UID", f"{start + 1}:*"]
        typ, data = box.uid("SEARCH", *criteria, "OR", "FROM", "mailer-daemon", "FROM", "postmaster")
        uids = sorted(int(u) for u in (data[0].split() if data and data[0] else []) if int(u) > start)
        last = max([start, *uids])
        reports = []
        for uid in uids[-MAX_FETCH:]:
            typ, parts = box.uid("FETCH", str(uid), "(BODY.PEEK[])")
            raw = next((p[1] for p in parts or [] if isinstance(p, tuple) and len(p) > 1), None)
            if raw:
                reports.append((uid, raw))
        return {"uidvalidity": validity, "last_uid": last, "reports": reports}
    finally:
        try:
            box.logout()
        except Exception:  # noqa: BLE001 - the connection may already be gone
            pass
