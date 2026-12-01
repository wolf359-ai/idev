"""A small QR code encoder (byte mode, error correction level M, versions
1-10), enough for a web address. Returns the module grid; drawing it is up to
the caller."""

from __future__ import annotations

# Per version at level M: (error correction codewords per block, [data codewords per block, ...]).
_BLOCKS = {
    1: (10, [16]),
    2: (16, [28]),
    3: (26, [44]),
    4: (18, [32, 32]),
    5: (24, [43, 43]),
    6: (16, [27, 27, 27, 27]),
    7: (18, [31, 31, 31, 31]),
    8: (22, [38, 38, 39, 39]),
    9: (22, [36, 36, 36, 37, 37]),
    10: (26, [43, 43, 43, 43, 44]),
}
_ALIGN = {
    1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34],
    7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50],
}
_LEVEL_M = 0b00

_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a: int, b: int) -> int:
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _ec_codewords(data: list[int], count: int) -> list[int]:
    gen = [1]
    for i in range(count):
        nxt = [0] * (len(gen) + 1)
        for j, coef in enumerate(gen):
            nxt[j] ^= coef
            nxt[j + 1] ^= _mul(coef, _EXP[i])
        gen = nxt
    rem = [0] * count
    for byte in data:
        factor = byte ^ rem[0]
        rem = rem[1:] + [0]
        for j in range(count):
            rem[j] ^= _mul(gen[j + 1], factor)
    return rem


def _codewords(text: bytes) -> tuple[int, list[int]]:
    for version in range(1, 11):
        ec, blocks = _BLOCKS[version]
        capacity = sum(blocks) * 8
        count_bits = 8 if version < 10 else 16
        if 4 + count_bits + 8 * len(text) <= capacity:
            break
    else:
        raise ValueError("Too long for a QR code")
    bits: list[int] = []

    def put(value: int, length: int) -> None:
        bits.extend((value >> (length - 1 - i)) & 1 for i in range(length))

    put(0b0100, 4)
    put(len(text), count_bits)
    for byte in text:
        put(byte, 8)
    put(0, min(4, capacity - len(bits)))
    put(0, -len(bits) % 8)
    data = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(data) < capacity // 8:
        data.append(pad)
        pad ^= 0xEC ^ 0x11
    split, start = [], 0
    for size in blocks:
        split.append(data[start:start + size])
        start += size
    eccs = [_ec_codewords(block, ec) for block in split]
    out = []
    for i in range(max(blocks)):
        out.extend(block[i] for block in split if i < len(block))
    for i in range(ec):
        out.extend(e[i] for e in eccs)
    return version, out


def _mask_bit(mask: int, x: int, y: int) -> bool:
    return [
        (x + y) % 2 == 0,
        y % 2 == 0,
        x % 3 == 0,
        (x + y) % 3 == 0,
        (x // 3 + y // 2) % 2 == 0,
        x * y % 2 + x * y % 3 == 0,
        (x * y % 2 + x * y % 3) % 2 == 0,
        ((x + y) % 2 + x * y % 3) % 2 == 0,
    ][mask]


def _penalty(grid: list[list[bool]]) -> int:
    size = len(grid)
    score = 0
    lines = grid + [list(col) for col in zip(*grid)]
    finder_a = [True, False, True, True, True, False, True, False, False, False, False]
    finder_b = finder_a[::-1]
    for line in lines:
        run = 1
        for i in range(1, size + 1):
            if i < size and line[i] == line[i - 1]:
                run += 1
                continue
            if run >= 5:
                score += run - 2
            run = 1
        for i in range(size - 10):
            if line[i:i + 11] in (finder_a, finder_b):
                score += 40
    for y in range(size - 1):
        for x in range(size - 1):
            if grid[y][x] == grid[y][x + 1] == grid[y + 1][x] == grid[y + 1][x + 1]:
                score += 3
    dark = sum(map(sum, grid))
    total = size * size
    score += 10 * (abs(dark * 20 - total * 10) // total)
    return score


def qr_matrix(text: str, mask: int | None = None) -> list[list[bool]]:
    """The QR code for `text` as rows of dark (True) and light modules,
    without the quiet zone. The mask pattern is picked automatically unless
    `mask` (0-7) is given."""
    version, data = _codewords(text.encode("utf-8"))
    size = version * 4 + 17
    grid = [[False] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def setf(x: int, y: int, dark: bool) -> None:
        grid[y][x] = dark
        fixed[y][x] = True

    for i in range(size):
        setf(6, i, i % 2 == 0)
        setf(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < size and 0 <= y < size:
                    setf(x, y, max(abs(dx), abs(dy)) not in (2, 4))
    spots = _ALIGN[version]
    for i, ay in enumerate(spots):
        for j, ax in enumerate(spots):
            if (i, j) in ((0, 0), (0, len(spots) - 1), (len(spots) - 1, 0)):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    setf(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)

    def format_bits(mask: int) -> None:
        value = _LEVEL_M << 3 | mask
        rem = value
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = (value << 10 | rem) ^ 0x5412
        bit = lambda i: (bits >> i) & 1 == 1  # noqa: E731
        for i in range(6):
            setf(8, i, bit(i))
        setf(8, 7, bit(6))
        setf(8, 8, bit(7))
        setf(7, 8, bit(8))
        for i in range(9, 15):
            setf(14 - i, 8, bit(i))
        for i in range(8):
            setf(size - 1 - i, 8, bit(i))
        for i in range(8, 15):
            setf(8, size - 15 + i, bit(i))
        setf(8, size - 8, True)

    format_bits(0)
    if version >= 7:
        rem = version
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        bits = version << 12 | rem
        for i in range(18):
            dark = (bits >> i) & 1 == 1
            a, b = size - 11 + i % 3, i // 3
            setf(a, b, dark)
            setf(b, a, dark)

    i = 0
    right = size - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                upward = ((right + 1) & 2) == 0
                y = size - 1 - vert if upward else vert
                if not fixed[y][x] and i < len(data) * 8:
                    grid[y][x] = (data[i >> 3] >> (7 - (i & 7))) & 1 == 1
                    i += 1
        right -= 2

    best, best_score = None, None
    base = [row[:] for row in grid]
    for choice in range(8) if mask is None else [mask]:
        grid[:] = [row[:] for row in base]
        for y in range(size):
            for x in range(size):
                if not fixed[y][x] and _mask_bit(choice, x, y):
                    grid[y][x] = not grid[y][x]
        format_bits(choice)
        score = _penalty(grid)
        if best_score is None or score < best_score:
            best, best_score = [row[:] for row in grid], score
    return best
