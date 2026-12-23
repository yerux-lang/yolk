#!/usr/bin/env python3
"""Lay several 8-bit RGBA PNG files out on one enlarged sheet, so that a person can look at many goldens at once.

Each image is enlarged by SCALE with no smoothing (pixels stay visible) and placed on a grey grid, left to right and
top to bottom, SHEET_WIDTH pixels wide at most. Usage: contact_sheet.py SCALE OUT.png FILE...
"""
import struct
import sys
import zlib

SHEET_WIDTH = 1500
GAP = 8


def read(path):
    data = open(path, "rb").read()
    at = 8
    idat = b""
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + length]
        if kind == b"IHDR":
            width, height = struct.unpack(">II", body[:8])
        elif kind == b"IDAT":
            idat += body
        at += 12 + length
    raw = zlib.decompress(idat)
    stride = width * 4
    rows = []
    prev = bytearray(stride)
    for y in range(height):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - 4] if i >= 4 else 0
            b = prev[i]
            c = prev[i - 4] if i >= 4 else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        rows.append(line)
        prev = line
    return width, height, rows


def flatten(width, height, rows):
    """RGB rows: transparent pixels show a checkerboard."""
    out = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            r, g, b, a = rows[y][x * 4:x * 4 + 4]
            back = 200 if ((x // 4) + (y // 4)) % 2 == 0 else 240
            row += bytes(((v * a + back * (255 - a)) // 255 for v in (r, g, b)))
        out.append(row)
    return out


def main(scale, out, files):
    tiles = []
    for f in files:
        w, h, rows = read(f)
        tiles.append((w * scale, h * scale, flatten(w, h, rows)))
    placed = []
    x = y = rowh = 0
    maxw = 0
    for w, h, px in tiles:
        if x + w > SHEET_WIDTH and x > 0:
            x = 0
            y += rowh + GAP
            rowh = 0
        placed.append((x, y, w, h, px))
        x += w + GAP
        rowh = max(rowh, h)
        maxw = max(maxw, x)
    height = y + rowh + GAP
    sheet = [bytearray(b"\x70" * (maxw * 3)) for _ in range(height)]
    for x, y, w, h, px in placed:
        for ty in range(h):
            src = px[ty // scale]
            line = bytearray()
            for sx in range(w // scale):
                line += src[sx * 3:sx * 3 + 3] * scale
            sheet[y + ty][x * 3:x * 3 + w * 3] = line
    raw = b"".join(b"\x00" + bytes(r) for r in sheet)

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", maxw, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    open(out, "wb").write(png)


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(int(sys.argv[1]), sys.argv[2], sys.argv[3:])
