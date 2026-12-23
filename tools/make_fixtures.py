#!/usr/bin/env python3
"""Write the PNG fixtures of tests/fixtures with Python's zlib: files that Yolk did not write, covering the
color types, bit depths, filters and Huffman block kinds the decoder must read, plus one file it must refuse.

Run `python3 tools/make_fixtures.py tests/fixtures` after changing a fixture; the files are committed.
"""
import struct
import sys
import zlib
from pathlib import Path


def chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def filtered(rows, bpp, filters):
    out = bytearray()
    prev = bytes(len(rows[0]))
    for y, row in enumerate(rows):
        kind = filters[y % len(filters)]
        out.append(kind)
        for i, x in enumerate(row):
            a = row[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            pred = (0, a, b, (a + b) // 2, paeth(a, b, c))[kind]
            out.append((x - pred) % 256)
        prev = row
    return bytes(out)


def png(width, height, depth, ctype, rows, bpp, filters=(0,), extra=(), level=9, lace=0):
    head = struct.pack(">IIBBBBB", width, height, depth, ctype, 0, 0, lace)
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head)
    for kind, body in extra:
        out += chunk(kind, body)
    out += chunk(b"IDAT", zlib.compress(filtered(rows, bpp, filters), level))
    return out + chunk(b"IEND", b"")


def write(directory, name, data):
    (directory / name).write_bytes(data)


def main(directory):
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    # 64x48 RGBA with every row filter in turn and enough variety for dynamic Huffman blocks
    rows = []
    for y in range(48):
        row = bytearray()
        for x in range(64):
            row += bytes(((x * 5 + y * 3) % 256, (x * y) % 256, (x * 7 + y * 11) % 256, 255 - (x + y) % 64))
        rows.append(bytes(row))
    write(d, "rgba_filters.png", png(64, 48, 8, 6, rows, 4, filters=(0, 1, 2, 3, 4)))
    # 1-bit, 2-bit and 4-bit grayscale, 8 and 16-bit grayscale
    write(d, "gray1.png", png(8, 1, 1, 0, [bytes([0b10110000])], 1))
    write(d, "gray2.png", png(4, 1, 2, 0, [bytes([0b00011011])], 1))
    write(d, "gray4.png", png(2, 1, 4, 0, [bytes([0xF5])], 1))
    write(d, "gray8.png", png(3, 1, 8, 0, [bytes([0, 128, 255])], 1))
    write(d, "gray16.png", png(2, 1, 16, 0, [bytes([0x00, 0x00, 0x80, 0x00])], 2))
    write(d, "gray_alpha8.png", png(2, 1, 8, 4, [bytes([100, 128, 200, 255])], 2))
    # color: 8-bit with a color key, 16-bit
    write(d, "rgb8_key.png", png(2, 1, 8, 2, [bytes([10, 20, 30, 255, 0, 0])], 3, extra=[(b"tRNS", bytes([0, 255, 0, 0, 0, 0]))]))
    write(d, "rgb16.png", png(1, 1, 16, 2, [bytes([0xFF, 0xFF, 0x80, 0x00, 0x00, 0x00])], 6))
    # palettes: 2-bit with partial transparency, 8-bit
    plte = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255])
    write(d, "palette2.png", png(4, 1, 2, 3, [bytes([0b00011011])], 1, extra=[(b"PLTE", plte), (b"tRNS", bytes([255, 128]))]))
    write(d, "palette8.png", png(1, 1, 8, 3, [bytes([1])], 1, extra=[(b"PLTE", plte)]))
    # an ancillary chunk the decoder must skip, and a stored (uncompressed) deflate block
    stored = struct.pack(">IIBBBBB", 2, 1, 8, 0, 0, 0, 0)
    raw = bytes([0, 40, 200])
    zstored = b"\x78\x01" + b"\x01" + struct.pack("<HH", len(raw), len(raw) ^ 0xFFFF) + raw + struct.pack(">I", zlib.adler32(raw))
    write(d, "stored_block.png", b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", stored) + chunk(b"tEXt", b"Comment\x00made by hand") + chunk(b"IDAT", zstored) + chunk(b"IEND", b""))
    # a decompression bomb: an 8x8 image whose data inflates to 48 MiB of zeros
    bomb = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 6, 0, 0, 0))
    bomb += chunk(b"IDAT", zlib.compress(bytes(48 * 1024 * 1024), 9)) + chunk(b"IEND", b"")
    write(d, "bomb.png", bomb)
    # interlaced: valid, but Yolk refuses it
    write(d, "interlaced.png", png(2, 2, 8, 0, [bytes([1, 2]), bytes([3, 4])], 1, lace=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tests/fixtures")
