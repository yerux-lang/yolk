#!/usr/bin/env python3
"""Check that PNG files are well formed for a decoder that is not Yolk.

For each file: the signature, every chunk length and CRC-32, the chunk order, the zlib stream (including its
Adler-32, checked by Python's zlib), the size of the inflated data, and the row filters. Only 8-bit RGBA files are
accepted, which is what `Surface.to_png` writes. Usage: png_check.py FILE...
"""
import struct
import sys
import zlib


def check(path):
    data = open(path, "rb").read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "bad signature"
    at = 8
    idat = b""
    names = []
    while at < len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + length]
        crc = struct.unpack(">I", data[at + 8 + length:at + 12 + length])[0]
        assert zlib.crc32(kind + body) == crc, f"bad CRC in {kind!r}"
        names.append(kind)
        if kind == b"IHDR":
            width, height, depth, ctype, comp, filt, lace = struct.unpack(">IIBBBBB", body)
            assert (depth, ctype, comp, filt, lace) == (8, 6, 0, 0, 0), "not 8-bit RGBA"
        elif kind == b"IDAT":
            idat += body
        at += 12 + length
    assert at == len(data), "data after the last chunk"
    assert names[0] == b"IHDR" and names[-1] == b"IEND", "bad chunk order"
    raw = zlib.decompress(idat)
    stride = width * 4
    assert len(raw) == height * (stride + 1), "inflated size does not match the header"
    for y in range(height):
        assert raw[y * (stride + 1)] <= 4, "bad filter type"
    return width, height


def main(paths):
    for path in paths:
        width, height = check(path)
        print(f"{path}: {width}x{height} ok")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
