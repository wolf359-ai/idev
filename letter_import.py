"""Turn an uploaded letter (Word, PDF, HTML or pasted text) into an email
template: the text is pulled out with the standard library only, then split
into greeting, letter, closing, signature and footer, and the player's name
is swapped for the {player} fill-in."""

from __future__ import annotations

import io
import re
import zipfile
import zlib
from html.parser import HTMLParser
from xml.etree import ElementTree

MAX_IMPORT_BYTES = 15 * 1024 * 1024
MAX_IMPORT_TEXT = 20000
IMPORT_TYPES = (".docx", ".pdf", ".html", ".htm", ".txt")


class ImportError_(ValueError):
    pass


def extract_text(filename: str, data: bytes) -> str:
    name = (filename or "").lower()
    if name.endswith(".docx") or data[:2] == b"PK":
        text = docx_text(data)
    elif name.endswith(".pdf") or data[:5] == b"%PDF-":
        text = pdf_text(data)
    elif name.endswith((".html", ".htm")) or re.match(rb"\s*<(?:!doctype|html|head|body|div|p|table)\b", data[:200], re.I):
        text = html_text(decode_text(data))
    elif name.endswith(".txt") or not name:
        text = decode_text(data)
    elif name.endswith(".doc"):
        raise ImportError_("Old .doc files can't be read. Save it as .docx (Word: File → Save As → Word Document) and try again.")
    else:
        raise ImportError_("Use a Word (.docx), PDF, HTML or text file, or paste the text.")
    text = tidy(text)
    if not text:
        raise ImportError_("No text found in that file. If it's a scanned image, paste the text instead.")
    return text[:MAX_IMPORT_TEXT]


def decode_text(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def tidy(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ").replace("\u200b", "")
    lines = [" ".join(line.split()) for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


# -- Word ---------------------------------------------------------------------
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_text(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError) as exc:
        raise ImportError_("That doesn't look like a Word (.docx) file.") from exc
    root = ElementTree.fromstring(xml)
    body = root.find(f"{W}body")
    if body is None:
        return ""
    out: list[str] = []

    def paragraph(p) -> str:
        parts = []
        for node in p.iter():
            if node.tag == f"{W}t" and node.text:
                parts.append(node.text)
            elif node.tag in (f"{W}br", f"{W}cr"):
                parts.append("\n")
            elif node.tag == f"{W}tab":
                parts.append(" ")
        return "".join(parts)

    for block in body:
        if block.tag == f"{W}p":
            out.append(paragraph(block))
        elif block.tag == f"{W}tbl":
            for row in block.iter(f"{W}tr"):
                cells = [" ".join(paragraph(p) for p in cell.iter(f"{W}p")).strip() for cell in row.iter(f"{W}tc")]
                out.append(" | ".join(c for c in cells if c))
    # Word keeps one paragraph per line; a blank paragraph separates blocks.
    return "\n".join(out)


# -- HTML ---------------------------------------------------------------------
class _HtmlText(HTMLParser):
    BLOCK = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "table", "blockquote", "section", "article", "header", "footer"}
    SKIP = {"style", "script", "head", "title", "noscript"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag == "br":
            self.parts.append("\n")
        elif tag in self.BLOCK:
            self.parts.append("\n\n" if tag == "p" else "\n")
        elif tag in ("td", "th"):
            self.parts.append(" | ")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self.parts.append("\n\n" if tag == "p" else "\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(re.sub(r"\s+", " ", data))


def html_text(source: str) -> str:
    parser = _HtmlText()
    parser.feed(source)
    parser.close()
    return "".join(parser.parts)


# -- PDF ----------------------------------------------------------------------
# Enough of PDF to read letters saved from Word, Google Docs, Pages or a
# browser: compressed objects and object streams, fonts with ToUnicode maps,
# and the text operators. Line and paragraph breaks come from the text's
# position on the page.
_OBJ_RE = re.compile(rb"(\d+)\s+(\d+)\s+obj\b(.*?)\bendobj", re.S)
_REF_RE = re.compile(rb"(\d+)\s+\d+\s+R")


def _stream(raw: bytes) -> tuple[bytes, bytes | None]:
    m = re.search(rb"\bstream\r?\n", raw)
    if not m:
        return raw, None
    head = raw[: m.start()]
    end = raw.rfind(b"endstream")
    data = raw[m.end() : end if end > m.end() else len(raw)]
    if b"FlateDecode" in head:
        try:
            data = zlib.decompressobj().decompress(data)
        except zlib.error:
            data = b""
    elif re.search(rb"/Filter\s*/\w", head) or re.search(rb"/Filter\s*\[", head):
        data = b""  # images and other encodings carry no text we need
    return head, data


def _pdf_objects(pdf: bytes) -> dict[int, tuple[bytes, bytes | None]]:
    objects: dict[int, tuple[bytes, bytes | None]] = {}
    for m in _OBJ_RE.finditer(pdf):
        objects[int(m.group(1))] = _stream(m.group(3))
    for num, (head, data) in list(objects.items()):
        if data and re.search(rb"/Type\s*/ObjStm", head):
            n = re.search(rb"/N\s+(\d+)", head)
            first = re.search(rb"/First\s+(\d+)", head)
            if not n or not first:
                continue
            nums = [int(x) for x in data[: int(first.group(1))].split()]
            pairs = list(zip(nums[0::2], nums[1::2]))
            base = int(first.group(1))
            for i, (obj, offset) in enumerate(pairs[: int(n.group(1))]):
                end = base + pairs[i + 1][1] if i + 1 < len(pairs) else len(data)
                objects.setdefault(obj, (data[base + offset : end], None))
    return objects


def _value(head: bytes, key: bytes) -> bytes | None:
    m = re.search(rb"/" + key + rb"\s*(\d+\s+\d+\s+R|<<|\[|/\w+|[\d.\-]+)", head)
    if not m:
        return None
    start = m.start(1)
    token = m.group(1)
    if token == b"<<":
        depth, i = 0, start
        while i < len(head) - 1:
            pair = head[i : i + 2]
            if pair == b"<<":
                depth += 1
                i += 2
                continue
            if pair == b">>":
                depth -= 1
                i += 2
                if depth == 0:
                    return head[start:i]
                continue
            i += 1
        return head[start:]
    if token == b"[":
        depth, i = 0, start
        while i < len(head):
            if head[i : i + 1] == b"[":
                depth += 1
            elif head[i : i + 1] == b"]":
                depth -= 1
                if depth == 0:
                    return head[start : i + 1]
            i += 1
        return head[start:]
    return token


def _resolve(objects, value: bytes | None) -> bytes:
    if value is None:
        return b""
    m = re.fullmatch(rb"(\d+)\s+\d+\s+R", value.strip())
    if m:
        return objects.get(int(m.group(1)), (b"", None))[0]
    return value


def _parse_cmap(data: bytes) -> tuple[dict[int, str], int]:
    out: dict[int, str] = {}
    width = 1
    space = re.search(rb"begincodespacerange\s*<([0-9A-Fa-f]+)>", data)
    if space:
        width = max(1, len(space.group(1)) // 2)

    def uni(hexstr: bytes) -> str:
        raw = bytes.fromhex(hexstr.decode())
        try:
            return raw.decode("utf-16-be")
        except UnicodeDecodeError:
            return ""

    for block in re.findall(rb"beginbfchar(.*?)endbfchar", data, re.S):
        for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>", block):
            out[int(src, 16)] = uni(dst)
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", data, re.S):
        for lo, hi, rest in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(\[[^\]]*\]|<[0-9A-Fa-f]+>)", block):
            lo_i, hi_i = int(lo, 16), int(hi, 16)
            if rest.startswith(b"["):
                for i, dst in enumerate(re.findall(rb"<([0-9A-Fa-f]+)>", rest)):
                    out[lo_i + i] = uni(dst)
            else:
                start = int(rest[1:-1], 16)
                digits = len(rest) - 2
                for i in range(min(hi_i - lo_i, 5000) + 1):
                    out[lo_i + i] = uni(format(start + i, f"0{digits}x").encode())
    return out, width


class _Font:
    def __init__(self, objects, head: bytes) -> None:
        self.map: dict[int, str] = {}
        self.width = 1
        self.widths: dict[int, float] = {}
        self.default_width = 500.0
        tounicode = _value(head, b"ToUnicode")
        if tounicode:
            m = re.fullmatch(rb"(\d+)\s+\d+\s+R", tounicode.strip())
            if m:
                data = objects.get(int(m.group(1)), (b"", None))[1] or b""
                self.map, self.width = _parse_cmap(data)
        sub = _value(head, b"Subtype") or b""
        if b"Type0" in sub:
            self.width = 2 if not self.map else self.width
            desc = _resolve(objects, _value(head, b"DescendantFonts"))
            ref = _REF_RE.search(desc)
            cid = objects.get(int(ref.group(1)), (b"", None))[0] if ref else desc
            dw = _value(cid, b"DW")
            self.default_width = float(dw) if dw and re.fullmatch(rb"[\d.]+", dw) else 1000.0
            w = _resolve(objects, _value(cid, b"W"))
            tokens = re.findall(rb"\[|\]|[\d.]+", w[1:-1] if w.startswith(b"[") else w)
            i = 0
            while i < len(tokens):
                if i + 1 < len(tokens) and tokens[i + 1] == b"[":
                    start = int(float(tokens[i]))
                    i += 2
                    k = 0
                    while i < len(tokens) and tokens[i] != b"]":
                        self.widths[start + k] = float(tokens[i])
                        k += 1
                        i += 1
                    i += 1
                elif i + 2 < len(tokens) and tokens[i + 1] not in (b"[", b"]"):
                    lo, hi, wv = int(float(tokens[i])), int(float(tokens[i + 1])), float(tokens[i + 2])
                    for c in range(lo, min(hi, lo + 5000) + 1):
                        self.widths[c] = wv
                    i += 3
                else:
                    i += 1
        else:
            first = _value(head, b"FirstChar")
            ws = _resolve(objects, _value(head, b"Widths"))
            if first and ws:
                for k, v in enumerate(re.findall(rb"[\d.]+", ws)):
                    self.widths[int(float(first)) + k] = float(v)

    def decode(self, raw: bytes) -> tuple[str, float]:
        text, width = [], 0.0
        step = self.width
        for i in range(0, len(raw) - step + 1, step):
            code = int.from_bytes(raw[i : i + step], "big")
            if self.map:
                text.append(self.map.get(code, ""))
            else:
                text.append(bytes([code]).decode("cp1252", "replace") if code < 256 else "")
            width += self.widths.get(code, self.default_width)
        return "".join(text), width / 1000.0


_TOKEN_RE = re.compile(
    rb"\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]*>|\[|\]|/[^\s/\[\]()<>]+|[+-]?(?:\d+\.?\d*|\.\d+)|[A-Za-z'\"*]+",
    re.S,
)


def _pdf_string(token: bytes) -> bytes:
    if token.startswith(b"<"):
        hexs = re.sub(rb"\s", b"", token[1:-1])
        if len(hexs) % 2:
            hexs += b"0"
        return bytes.fromhex(hexs.decode())
    body = token[1:-1]
    out = bytearray()
    i = 0
    escapes = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f", b"(": b"(", b")": b")", b"\\": b"\\"}
    while i < len(body):
        c = body[i : i + 1]
        if c == b"\\" and i + 1 < len(body):
            nxt = body[i + 1 : i + 2]
            if nxt in escapes:
                out += escapes[nxt]
                i += 2
                continue
            m = re.match(rb"[0-7]{1,3}", body[i + 1 : i + 4])
            if m:
                out.append(int(m.group(0), 8) & 255)
                i += 1 + len(m.group(0))
                continue
            if nxt in (b"\n", b"\r"):
                i += 2
                continue
            i += 1
            continue
        out += c
        i += 1
    return bytes(out)


def _page_text(content: bytes, fonts: dict[bytes, _Font]) -> list[tuple[float, float, float, str]]:
    """(y, x, size, text) runs in drawing order."""
    runs = []
    stack: list = []
    font = None
    size = 12.0
    tm = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
    line = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
    leading = 0.0
    x_off = 0.0

    def scale() -> float:
        return abs(tm[3]) or abs(tm[0]) or 1.0

    def show(raw: bytes) -> None:
        nonlocal x_off
        if font is None:
            return
        text, width = font.decode(raw)
        y = tm[5]
        x = tm[4] + x_off * scale()
        if text:
            runs.append((y, x, size * scale(), text, x + width * size * scale()))
        x_off += width * size

    def move(tx: float, ty: float) -> None:
        nonlocal line, tm, x_off
        line = [line[0], line[1], line[2], line[3], line[4] + tx * line[0] + ty * line[2], line[5] + tx * line[1] + ty * line[3]]
        tm = list(line)
        x_off = 0.0

    for m in _TOKEN_RE.finditer(content):
        tok = m.group(0)
        first = tok[:1]
        if first in (b"(", b"<") or first == b"/" or first == b"[" or first == b"]" or re.fullmatch(rb"[+-]?(?:\d+\.?\d*|\.\d+)", tok):
            stack.append(tok)
            continue
        op = tok
        nums = []
        for t in stack:
            try:
                nums.append(float(t))
            except ValueError:
                pass
        if op == b"BT":
            tm = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
            line = list(tm)
            x_off = 0.0
        elif op == b"Tf" and len(stack) >= 2:
            font = fonts.get(stack[-2][1:]) if stack[-2].startswith(b"/") else font
            try:
                size = float(stack[-1])
            except ValueError:
                pass
        elif op == b"TL" and nums:
            leading = nums[-1]
        elif op in (b"Td", b"TD") and len(nums) >= 2:
            if op == b"TD":
                leading = -nums[-1]
            move(nums[-2], nums[-1])
        elif op == b"Tm" and len(nums) >= 6:
            tm = nums[-6:]
            line = list(tm)
            x_off = 0.0
        elif op == b"T*":
            move(0, -leading)
        elif op == b"Tj" and stack:
            show(_pdf_string(stack[-1]) if stack[-1][:1] in (b"(", b"<") else b"")
        elif op in (b"'", b'"') and stack:
            move(0, -leading)
            show(_pdf_string(stack[-1]) if stack[-1][:1] in (b"(", b"<") else b"")
        elif op == b"TJ":
            depth = False
            for t in stack:
                if t == b"[":
                    depth = True
                elif t == b"]":
                    depth = False
                elif depth and t[:1] in (b"(", b"<"):
                    show(_pdf_string(t))
                elif depth:
                    try:
                        adj = float(t)
                    except ValueError:
                        continue
                    if adj < -250 and runs:
                        y, x, s, text, end = runs[-1]
                        if not text.endswith(" "):
                            runs[-1] = (y, x, s, text + " ", end)
                    x_off -= adj / 1000.0 * size
        stack = []
    return runs


def _layout(runs) -> str:
    lines: list[dict] = []
    for y, x, size, text, end in runs:
        current = lines[-1] if lines else None
        if current and abs(current["y"] - y) <= max(2.0, size * 0.35):
            gap = x - current["end"]
            if gap > size * 0.18 and not current["text"].endswith(" ") and not text.startswith(" "):
                current["text"] += " "
            current["text"] += text
            current["end"] = max(current["end"], end)
            current["size"] = max(current["size"], size)
        else:
            lines.append({"y": y, "start": x, "end": end, "size": size, "text": text})
    # Pages may be drawn top-down or bottom-up; a gap noticeably wider than
    # the usual line spacing starts a new paragraph.
    steps = [b["y"] - a["y"] for a, b in zip(lines, lines[1:])]
    direction = -1.0 if sum(1 for s in steps if s < 0) >= sum(1 for s in steps if s > 0) else 1.0
    gaps = sorted(s * direction for s in steps if 0 < s * direction < 3 * max(a["size"] for a in lines))
    usual = gaps[len(gaps) // 4] if gaps else 0.0
    right = max((ln["end"] for ln in lines), default=0.0)
    left = min((ln["start"] for ln in lines), default=0.0)
    out: list[str] = []
    for i, ln in enumerate(lines):
        text = ln["text"].strip()
        if i:
            gap = steps[i - 1] * direction
            prev = lines[i - 1]
            if gap <= 0 or (usual and gap > usual * 1.15 + 0.5):
                out.append("")
            elif out and out[-1] and prev["end"] >= left + (right - left) * 0.8 and text:
                # The line before ran to the margin: it wrapped, so rejoin.
                out[-1] += " " + text
                continue
        out.append(text)
    return "\n".join(out)


def pdf_text(pdf: bytes) -> str:
    if not pdf.startswith(b"%PDF"):
        raise ImportError_("That doesn't look like a PDF file.")
    if b"/Encrypt" in pdf:
        raise ImportError_("That PDF is password-protected. Save an unprotected copy, or paste the text.")
    objects = _pdf_objects(pdf)

    def page_list() -> list[bytes]:
        root = next((h for h, _d in objects.values() if re.search(rb"/Type\s*/Catalog", h)), b"")
        start = _value(root, b"Pages")
        pages: list[bytes] = []

        def walk(head: bytes, seen: set) -> None:
            if re.search(rb"/Type\s*/Pages\b", head):
                for ref in _REF_RE.findall(_resolve(objects, _value(head, b"Kids"))):
                    num = int(ref)
                    if num not in seen:
                        seen.add(num)
                        walk(objects.get(num, (b"", None))[0], seen)
            elif re.search(rb"/Type\s*/Page\b", head):
                pages.append(head)

        if start:
            walk(_resolve(objects, start), set())
        return pages or [h for h, _d in objects.values() if re.search(rb"/Type\s*/Page\b", h)]

    texts = []
    for page in page_list()[:20]:
        resources = _resolve(objects, _value(page, b"Resources"))
        font_dict = _resolve(objects, _value(resources, b"Font"))
        fonts = {}
        for name, ref in re.findall(rb"/([^\s/\[\]()<>]+)\s+(\d+)\s+\d+\s+R", font_dict):
            fonts[name] = _Font(objects, objects.get(int(ref), (b"", None))[0])
        contents = _value(page, b"Contents") or b""
        refs = _REF_RE.findall(_resolve(objects, contents) if contents.startswith(b"[") else contents)
        stream = b"\n".join(objects.get(int(r), (b"", None))[1] or b"" for r in refs)
        # Form XObjects can hold the page's text too (some exporters do that).
        xobjects = _resolve(objects, _value(resources, b"XObject"))
        for ref in _REF_RE.findall(xobjects):
            head, data = objects.get(int(ref), (b"", None))
            if data and re.search(rb"/Subtype\s*/Form", head):
                stream += b"\n" + data
        texts.append(_layout(_page_text(stream, fonts)))
    return "\n\n".join(texts)


# -- Letter parsing -------------------------------------------------------------
_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_DATE_RE = re.compile(
    rf"^(?:(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*,?\s+)?(?:{_MONTHS}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}|\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTHS},?\s+\d{{4}}|\d{{1,2}}/\d{{1,2}}/\d{{2,4}})$",
    re.I,
)
_GREETING_RE = re.compile(r"^(dear|hi|hello|hey|good (?:morning|afternoon|evening))\b\s*(.*?)[,:!]?$", re.I)
_CLOSING_RE = re.compile(
    r"^(best regards|kind regards|warm regards|warmest regards|regards|sincerely(?: yours)?|yours truly|respectfully|best wishes|all the best|best|thank you|thanks|many thanks|cheers|go [a-z]+)[,.!]?$",
    re.I,
)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE_RE = re.compile(r"(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}")
_WEB_RE = re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|org|net|us|club)\b", re.I)


def _names(raw: str) -> list[str]:
    parts = re.split(r"\s*(?:,|&|/|\band\b)\s*", raw, flags=re.I)
    return [p.strip().split(" ")[0] for p in parts if p.strip() and p.strip().lower() not in ("family", "families", "parents", "all", "everyone", "team")]


def guess_kind(body: str) -> str:
    low = body.lower()
    if re.search(r"did not make|didn.t make|not (?:been )?selected|unfortunately|not able to offer|difficult decision", low):
        return "cut"
    if re.search(r"congratulations|has been selected|have been selected|made the team|offer(?:ing)? (?:her|him|you|them) a (?:spot|place)|welcome to", low):
        return "offer"
    return "general"


def parse_letter(text: str) -> dict:
    """Template fields and notes describing what was recognised."""
    lines = tidy(text).split("\n")
    notes: list[str] = []
    fields: dict[str, str] = {}

    greet_at = next((i for i, ln in enumerate(lines[:25]) if _GREETING_RE.match(ln) and len(ln) < 120), None)
    player, parents = "", []
    head_lines = lines[:greet_at] if greet_at is not None else []
    if greet_at is not None:
        m = _GREETING_RE.match(lines[greet_at])
        names = _names(m.group(2))
        if names:
            player, parents = names[-1], names[:-1]
        greeting_word = m.group(1)
        fields["greeting"] = f"{greeting_word[:1].upper()}{greeting_word[1:].lower()} {{family}},"
        notes.append(f"“{lines[greet_at]}” became “{fields['greeting']}”, so each family gets their own names.")
        lines = lines[greet_at + 1 :]
    if any(_DATE_RE.match(ln) for ln in head_lines) or (lines and _DATE_RE.match(lines[0])):
        notes.append("Took out the date; today's date is added when the email is sent.")
    while lines and (not lines[0] or _DATE_RE.match(lines[0])):
        lines.pop(0)

    close_at = None
    for i in range(len(lines) - 1, -1, -1):
        if _CLOSING_RE.match(lines[i]) and len(lines) - i <= 20:
            close_at = i
            break
    tail: list[str] = []
    if close_at is not None:
        fields["closing"] = lines[close_at]
        tail = lines[close_at + 1 :]
        lines = lines[:close_at]
    body = "\n".join(lines).strip()

    if tail:
        title: list[str] = []
        footer: list[str] = []
        for ln in (x.strip(" |") for x in tail):
            clean = ln.rstrip(",").strip()
            if not clean:
                continue
            if footer:
                footer.append(clean)
            elif not fields.get("sign_name"):
                fields["sign_name"] = clean
            elif clean.casefold() == fields["sign_name"].casefold() and not title:
                continue
            elif _EMAIL_RE.fullmatch(clean) and not fields.get("sign_email"):
                fields["sign_email"] = clean
            elif _PHONE_RE.fullmatch(re.sub(r"^(?:phone|cell|mobile|tel)\.?:?\s*", "", clean, flags=re.I)) and not fields.get("sign_phone"):
                fields["sign_phone"] = clean
            elif re.match(r"^\d+\s+\w", clean) or _WEB_RE.search(clean) or _EMAIL_RE.search(clean) or _PHONE_RE.search(clean) or fields.get("sign_email") or fields.get("sign_phone"):
                footer.append(clean)
            else:
                title.append(clean)
        if title:
            fields["sign_title"] = ", ".join(title)[:120]
        address = []
        for ln in footer:
            rest = ln
            for key, rx in (("foot_email", _EMAIL_RE), ("foot_website", _WEB_RE), ("foot_phone", _PHONE_RE)):
                for found in rx.findall(rest):
                    if key == "foot_website" and "@" in found:
                        continue
                    fields.setdefault(key, found)
                    rest = rest.replace(found, " ")
            rest = " ".join(re.sub(r"\s*\|\s*", " | ", rest).split()).strip(" |·•,")
            if rest:
                address.extend(p.strip() for p in rest.split(" | ") if p.strip())
        if address:
            fields["foot_address"] = "\n".join(address[:3])[:160]
        found = [label for key, label in (("sign_name", "name"), ("sign_title", "title"), ("sign_phone", "phone"), ("sign_email", "email")) if fields.get(key)]
        if found:
            notes.append(f"Signature: picked up the {', '.join(found)}.")
        if any(fields.get(k) for k in ("foot_address", "foot_phone", "foot_email", "foot_website")):
            notes.append("Footer: picked up the club's contact details.")
    elif close_at is None:
        notes.append("No closing like “Best regards,” was found, so the whole text is the letter. Fill in the signature below.")

    if player and body:
        count = len(re.findall(rf"\b{re.escape(player)}\b", body))
        if count:
            body = re.sub(rf"\b{re.escape(player)}\b", "{player}", body)
            notes.append(f"Replaced “{player}” with {{player}} in {count} place{'s' if count != 1 else ''}.")
        for parent in parents:
            if re.search(rf"\b{re.escape(parent)}\b", body):
                notes.append(f"“{parent}” is still in the letter; change it if it's a parent's name.")
    fields["body"] = body
    kind = guess_kind(body)
    fields["kind"] = kind
    notes.append("Check the team name and tryout name in the letter and swap them for {team} and {tryout} if they should change per send.")
    return {"fields": fields, "notes": notes, "player": player}
