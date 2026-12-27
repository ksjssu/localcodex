"""Offline QR for a short pairing URL. Version 4, level M, byte mode, mask 0."""

from base64 import b64encode
from struct import pack
from zlib import compress, crc32

_SIZE = 33
_MARGIN = 4
_SCALE = 8


def _multiply(x, y):
    """QR Reed-Solomon field multiplication."""
    product = 0
    while y:
        if y & 1:
            product ^= x
        x = (x << 1) ^ (0x11D if x & 128 else 0)
        y >>= 1
    return product


def _parity(block):
    generator = [1]
    root = 1
    for _ in range(18):
        generator = [a ^ _multiply(root, b) for a, b in zip([*generator, 0], [0, *generator], strict=True)]
        root = _multiply(root, 2)
    work = bytearray(block) + bytearray(18)
    for i in range(len(block)):
        factor = work[i]
        for j, coef in enumerate(generator):
            work[i + j] ^= _multiply(coef, factor)
    return work[-18:]


def _data_bits(payload):
    # Byte mode (4 bits), byte count (8), data, terminator (4).
    padded = bytes.fromhex(f"4{len(payload):02x}{payload.hex()}0")
    padded += (b"\xec\x11" * 32)[: 64 - len(padded)]
    first, second = padded[:32], padded[32:]
    pairs = [*zip(first, second, strict=True), *zip(_parity(first), _parity(second), strict=True)]
    return iter("".join(f"{byte:08b}" for pair in pairs for byte in pair) + "0000000")


def _matrix(payload):
    grid = [[None] * _SIZE for _ in range(_SIZE)]
    # Finder patterns, white separators and one alignment pattern.
    for row, col, radius in ((3, 3, 4), (3, 29, 4), (29, 3, 4), (26, 26, 2)):
        for r in range(max(0, row - radius), min(_SIZE, row + radius + 1)):
            for c in range(max(0, col - radius), min(_SIZE, col + radius + 1)):
                dist = max(abs(row - r), abs(col - c))
                grid[r][c] = dist not in (2, 4) if radius == 4 else dist != 1
    for i in range(8, 25):
        grid[6][i] = grid[i][6] = i % 2 == 0
    grid[25][8] = True
    # Two copies of the fixed format string for M / mask 0, least significant bit first.
    positions = [*((i, 8) for i in range(6)), (7, 8), (8, 8), (8, 7), *((8, i) for i in reversed(range(6)))]
    for i, (r, c) in enumerate(positions):
        r2, c2 = (8, 32 - i) if i < 8 else (18 + i, 8)
        grid[r][c] = grid[r2][c2] = bool(0x5412 & (1 << i))
    bits = _data_bits(payload)
    # Alternating two-column stripes, skipping column 6 and all reserved cells.
    for stripe, right in enumerate((*range(32, 6, -2), 5, 3, 1)):
        for r in range(_SIZE) if stripe % 2 else reversed(range(_SIZE)):
            for c in (right, right - 1):
                if grid[r][c] is None:
                    grid[r][c] = (next(bits) == "1") ^ ((r + c) % 2 == 0)
    return grid


def _chunk(name, data):
    return pack(">I", len(data)) + name + data + pack(">I", crc32(name + data))


def data_uri(url: str) -> str:
    """Encode 1–62 printable ASCII bytes locally without retaining the link."""
    if not isinstance(url, str) or not 1 <= len(url) <= 62 or not url.isascii() or not url.isprintable():
        raise ValueError("QR 주소는 인쇄 가능한 ASCII 문자 1~62자로 입력하세요.")
    side = (_SIZE + 2 * _MARGIN) * _SCALE
    # One unfiltered greyscale row per scanline, with four white modules on each edge.
    margin = b"\xff" * (_MARGIN * _SCALE)
    border = (b"\0" + b"\xff" * side) * (_MARGIN * _SCALE)
    image = bytearray(border)
    for row in _matrix(url.encode("ascii")):
        pixels = b"".join((b"\0" if dark else b"\xff") * _SCALE for dark in row)
        image.extend((b"\0" + margin + pixels + margin) * _SCALE)
    image.extend(border)
    header = pack(">IIBBBBB", side, side, 8, 0, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", compress(image))
        + _chunk(b"IEND", b"")
    )
    return "data:image/png;base64," + b64encode(png).decode("ascii")
