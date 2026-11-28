"""Frame integrity checks, stdlib only (works in Blender's Python, the instance's python3 and macOS python3.9).

check_png(path, width=None, height=None, deep=False) -> (ok, reason)
- quick: signature, IHDR (size, bit depth, colour type) and a final IEND chunk (file is complete).
- deep: also every chunk CRC and a full zlib decode of the image data with the exact expected size.
check_jpeg(path, width=None, height=None) -> (ok, reason): SOI, markers up to the frame header (size, 4:4:4 or
  subsampled), and the EOI marker at the end (complete file). check_image() picks by extension.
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


def check_jpeg(path, width=None, height=None, deep=False):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        return False, "unreadable: %s" % e.strerror
    if len(data) < 128 or data[:2] != b"\xff\xd8":
        return False, "not a JPEG"
    if data.rstrip(b"\x00")[-2:] != b"\xff\xd9":
        return False, "truncated (no EOI)"
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            return False, "bad marker at %d" % pos
        marker = data[pos + 1]
        if marker == 0xFF:
            pos += 1
            continue
        if 0xD0 <= marker <= 0xD7 or marker in (0x01, 0xD8):
            pos += 2
            continue
        seglen = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[pos + 5:pos + 9])
            n = data[pos + 9]
            samp = [data[pos + 11 + 3 * i] for i in range(n)]
            if width and w != width or height and h != height:
                return False, "size %dx%d, expected %sx%s" % (w, h, width, height)
            return True, "ok %dx%d %s" % (w, h, "4:4:4" if all(x == 0x11 for x in samp) else "subsampled")
        if marker == 0xDA:
            break
        pos += 2 + seglen
    return False, "no frame header"


def check_image(path, width=None, height=None, deep=False):
    if path.lower().endswith((".jpg", ".jpeg")):
        return check_jpeg(path, width, height, deep)
    return check_png(path, width, height, deep)


def write_fake_jpeg(path, width, height, payload=b""):
    """A structurally valid baseline-JPEG container (for tests only: it is not decodable image data)."""
    sof = struct.pack(">BHHB", 8, height, width, 3) + b"\x01\x11\x00\x02\x11\x01\x03\x11\x01"
    app0 = b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sos = b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00"
    body = (payload or b"\x12\x34" * 64)
    with open(path, "wb") as f:
        f.write(b"\xff\xd8" + b"\xff\xe0" + struct.pack(">H", len(app0) + 2) + app0 + b"\xff\xc0" +
                struct.pack(">H", len(sof) + 2) + sof + b"\xff\xda" + struct.pack(">H", len(sos) + 2) + sos +
                body + b"\xff\xd9")
