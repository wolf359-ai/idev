"""Spot email addresses that won't get mail: common domain misspellings
(gmial.com) and domains with no mail server. Standard library only.

The mail-server lookup asks DNS for the domain's MX records over UDP. When DNS
can't be reached the answer is "unknown" and the address is never flagged, so a
network that blocks DNS never stops a send.
"""

from __future__ import annotations

import random
import re
import socket
import struct
import threading
import time

from app_identity import setting

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

COMMON_DOMAINS = (
    "gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com", "aol.com",
    "live.com", "msn.com", "me.com", "mac.com", "comcast.net", "att.net", "sbcglobal.net",
    "verizon.net", "cox.net", "charter.net", "bellsouth.net", "earthlink.net", "ymail.com",
    "rocketmail.com", "protonmail.com", "proton.me", "googlemail.com", "frontier.com",
    "optonline.net", "mail.com", "gmx.com", "zoho.com", "yahoo.ca", "hotmail.ca",
    "yahoo.co.uk", "hotmail.co.uk", "btinternet.com",
)

# Misspellings too far from the real name for the distance check below.
KNOWN_TYPOS = {
    "gamil.com": "gmail.com", "gmai.com": "gmail.com", "gmial.com": "gmail.com",
    "gnail.com": "gmail.com", "gmaill.com": "gmail.com", "gmail.co": "gmail.com",
    "gmail.cm": "gmail.com", "gmal.com": "gmail.com", "gmali.com": "gmail.com",
    "yaho.com": "yahoo.com", "yahooo.com": "yahoo.com", "yhoo.com": "yahoo.com",
    "yahoo.co": "yahoo.com", "hotmial.com": "hotmail.com", "hotmai.com": "hotmail.com",
    "hotmal.com": "hotmail.com", "hotnail.com": "hotmail.com", "outlok.com": "outlook.com",
    "outllook.com": "outlook.com", "iclod.com": "icloud.com", "icloud.co": "icloud.com",
    "iclould.com": "icloud.com",
}

# Real domains one letter away from a common one.
REAL_LOOKALIKES = {"email.com", "love.com", "mail.com", "ymail.com", "gmx.com", "aim.com", "mail.ru"}

TLD_TYPOS = {
    "con": "com", "cmo": "com", "ocm": "com", "comm": "com", "coom": "com", "vom": "com",
    "xom": "com", "cpm": "com", "om": "com", "c0m": "com", "nte": "net", "ner": "net",
    "nett": "net", "ogr": "org", "orgg": "org",
}

FALLBACK_RESOLVERS = ("1.1.1.1", "8.8.8.8")
CACHE_SECONDS = 6 * 3600
DNS_TIMEOUT = 2.0

_cache: dict[str, tuple[float, str]] = {}
_cache_lock = threading.Lock()


def _distance(a: str, b: str) -> int:
    """Edit distance, counting a swap of two neighbouring letters as one edit."""
    rows = [list(range(len(b) + 1))]
    for i, ca in enumerate(a, 1):
        row = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            row[j] = min(rows[-1][j] + 1, row[j - 1] + 1, rows[-1][j - 1] + (ca != cb))
            if i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                row[j] = min(row[j], rows[-2][j - 2] + 1)
        rows.append(row)
    return rows[-1][-1]


def suggest_domain(domain: str) -> str:
    """The domain the person most likely meant, or "" when it looks right."""
    domain = domain.lower().strip(".")
    if not domain or domain in COMMON_DOMAINS or domain in REAL_LOOKALIKES:
        return ""
    if domain in KNOWN_TYPOS:
        return KNOWN_TYPOS[domain]
    name, _, tld = domain.rpartition(".")
    if name and tld in TLD_TYPOS:
        fixed = f"{name}.{TLD_TYPOS[tld]}"
        return fixed if fixed != domain else ""
    best, best_score = "", 3
    for known in COMMON_DOMAINS:
        # Short names sit one letter away from real domains (me.com, mi.com),
        # so they rely on KNOWN_TYPOS instead.
        if len(known) <= 8:
            continue
        score = _distance(domain, known)
        limit = 1 if len(known) <= 10 else 2
        if score <= limit and score < best_score:
            best, best_score = known, score
    return best


def _resolvers() -> list[str]:
    found: list[str] = []
    try:
        with open("/etc/resolv.conf", encoding="utf-8") as handle:
            for line in handle:
                parts = line.split()
                if len(parts) >= 2 and parts[0] == "nameserver" and ":" not in parts[1]:
                    found.append(parts[1])
    except OSError:
        pass
    return found[:2] + [r for r in FALLBACK_RESOLVERS if r not in found]


def _skip_name(packet: bytes, at: int) -> int:
    while at < len(packet):
        size = packet[at]
        if size == 0:
            return at + 1
        if size & 0xC0 == 0xC0:
            return at + 2
        at += size + 1
    raise ValueError("bad DNS name")


def _read_name(packet: bytes, at: int, depth: int = 0) -> str:
    labels = []
    while at < len(packet) and depth < 10:
        size = packet[at]
        if size == 0:
            break
        if size & 0xC0 == 0xC0:
            labels.append(_read_name(packet, ((size & 0x3F) << 8) | packet[at + 1], depth + 1))
            break
        labels.append(packet[at + 1:at + 1 + size].decode("ascii", "replace"))
        at += size + 1
    return ".".join(label for label in labels if label)


def _query_mx(domain: str, server: str) -> tuple[int, list[str]]:
    """(DNS response code, MX host names) from one resolver."""
    qid = random.randint(0, 0xFFFF)
    question = b"".join(bytes([len(p)]) + p.encode("idna") for p in domain.split(".")) + b"\x00"
    packet = struct.pack(">HHHHHH", qid, 0x0100, 1, 0, 0, 0) + question + struct.pack(">HH", 15, 1)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(DNS_TIMEOUT)
        sock.sendto(packet, (server, 53))
        while True:
            reply, _addr = sock.recvfrom(4096)
            if len(reply) >= 12 and struct.unpack(">H", reply[:2])[0] == qid:
                break
    _qid, flags, qcount, acount, _ns, _ar = struct.unpack(">HHHHHH", reply[:12])
    at = 12
    for _ in range(qcount):
        at = _skip_name(reply, at) + 4
    hosts = []
    for _ in range(acount):
        at = _skip_name(reply, at)
        rtype, _cls, _ttl, size = struct.unpack(">HHIH", reply[at:at + 10])
        at += 10
        if rtype == 15:
            hosts.append(_read_name(reply, at + 2))
        at += size
    return flags & 0x000F, hosts


def _lookup(domain: str) -> str:
    for server in _resolvers():
        try:
            rcode, hosts = _query_mx(domain, server)
        except (OSError, ValueError, struct.error, UnicodeError):
            continue
        if rcode == 3:
            return "none"
        if rcode != 0:
            continue
        if hosts:
            # A lone "." record (null MX) means the domain takes no mail.
            return "ok" if any(hosts) else "none"
        # No MX: mail falls back to the domain's own address, if it has one.
        try:
            socket.getaddrinfo(domain, 25, proto=socket.IPPROTO_TCP)
            return "ok"
        except socket.gaierror:
            return "none"
        except OSError:
            return "unknown"
    return "unknown"


def mail_domain_status(domain: str) -> str:
    """One of ok, none (can't receive email) or unknown (DNS unreachable)."""
    domain = domain.lower().strip(".")
    if setting("SKIP_MX") == "1":
        return "unknown"
    now = time.time()
    with _cache_lock:
        hit = _cache.get(domain)
        if hit and now - hit[0] < CACHE_SECONDS:
            return hit[1]
    status = _lookup(domain)
    if status != "unknown":
        with _cache_lock:
            if len(_cache) > 2000:
                _cache.clear()
            _cache[domain] = (now, status)
    return status


def check_address(email: str) -> dict:
    """{email, ok, reason, suggestion} for one address."""
    email = str(email or "").strip()
    out = {"email": email, "ok": True, "reason": "", "suggestion": ""}
    if not EMAIL_RE.match(email) or len(email) > 254:
        return {**out, "ok": False, "reason": "isn't a complete email address"}
    local, _, domain = email.rpartition("@")
    better = suggest_domain(domain)
    if better:
        return {**out, "ok": False, "reason": f"{domain} looks like a typo", "suggestion": f"{local}@{better}"}
    if mail_domain_status(domain) == "none":
        return {**out, "ok": False, "reason": f"{domain} can't receive email"}
    return out


def check_addresses(emails: list) -> list[dict]:
    seen, out = set(), []
    for email in emails:
        key = str(email or "").strip().casefold()
        if key and key not in seen:
            seen.add(key)
            out.append(check_address(email))
    return out
