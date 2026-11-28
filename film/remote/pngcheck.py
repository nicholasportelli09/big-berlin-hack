"""PNG integrity check, stdlib only (works in Blender's Python, the instance's python3 and macOS python3.9).

check_png(path, width=None, height=None, deep=False) -> (ok, reason)
- quick: signature, IHDR (size, bit depth, colour type) and a final IEND chunk (file is complete).
- deep: also every chunk CRC and a full zlib decode of the image data with the exact expected size.
"""
import struct
import zlib

SIG = b"\x89PNG\r\n\x1a\n"
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def check_png(path, width=None, height=None, deep=False):
    try:
        with open(path, "rb") as f:
            data = f.read() if deep else None
            if not deep:
                head = f.read(33)
                f.seek(0, 2)
                size = f.tell()
                if size < 57:
                    return False, "too small (%d bytes)" % size
                f.seek(size - 12)
                tail = f.read(12)
    except OSError as e:
        return False, "unreadable: %s" % e.strerror
    if deep:
        head, tail = data[:33], data[-12:]
    if head[:8] != SIG:
        return False, "not a PNG (bad signature)"
    if head[12:16] != b"IHDR":
        return False, "no IHDR"
    w, h, depth, ctype = struct.unpack(">IIBB", head[16:26])
    if width and w != width or height and h != height:
        return False, "size %dx%d, expected %sx%s" % (w, h, width, height)
    if tail[4:8] != b"IEND":
        return False, "truncated (no IEND)"
    if not deep:
        return True, "ok %dx%d" % (w, h)
    pos, idat = 8, []
    while pos + 8 <= len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        crc = data[pos + 8 + n:pos + 12 + n]
        if len(body) != n or len(crc) != 4:
            return False, "truncated chunk %r" % kind
        if zlib.crc32(kind + body) & 0xFFFFFFFF != struct.unpack(">I", crc)[0]:
            return False, "bad CRC in %r" % kind
        if kind == b"IDAT":
            idat.append(body)
        pos += 12 + n
        if kind == b"IEND":
            break
    if ctype not in CHANNELS:
        return False, "unknown colour type %d" % ctype
    bpp_bits = CHANNELS[ctype] * depth
    expect = h * (1 + (w * bpp_bits + 7) // 8)
    try:
        raw = zlib.decompress(b"".join(idat))
    except zlib.error as e:
        return False, "corrupt image data (%s)" % e
    if len(raw) != expect:
        return False, "image data %d bytes, expected %d" % (len(raw), expect)
    return True, "ok %dx%d" % (w, h)


def write_png(path, width, height, rgb=(128, 128, 128), stripe=None):
    """Write a small valid RGB PNG (used by tests and the fake Blender)."""
    row = bytes(rgb) * width
    rows = []
    for y in range(height):
        if stripe is not None and y % 8 == stripe % 8:
            rows.append(b"\x00" + bytes((255 - c for c in rgb)) * width)
        else:
            rows.append(b"\x00" + row)
    raw = b"".join(rows)

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(SIG + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
