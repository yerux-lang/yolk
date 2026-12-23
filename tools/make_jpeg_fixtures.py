#!/usr/bin/env python3
"""Make the JPEG fixtures of tests/fixtures (run once; the files are committed).

Two sources of files, so the decoder is checked against encoders that are not ours:
  * Qt's JPEG writer (baseline and progressive with successive approximation, gray, several qualities);
  * a small baseline encoder in this file, for what Qt cannot write: sampling 4:4:4, 4:2:2, 4:4:0, 4:1:1, 4:2:0 at
    odd sizes, restart intervals, one scan per component, 16-bit quantization tables, RGB without a color transform.

The expected pixels (`name.rgb`, width * height * 3 bytes) come from another decoder (gdk-pixbuf), never from Yolk.
Needs PyQt5 and PyGObject with GdkPixbuf. Usage: python3 -I tools/make_jpeg_fixtures.py tests/fixtures [bench/data]

With a second directory it also writes the two 1024 by 768 photographic-like files of the benchmark (baseline 4:2:0 and
progressive 4:4:4, quality 85) there.
"""
import math
import os
import sys

from PyQt5.QtGui import QImage, QImageWriter

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else "tests/fixtures"
os.makedirs(out, exist_ok=True)


def scene(w, h):
    """A smooth gradient with coloured shapes and fine detail: edges in luma and chroma."""
    px = []
    for y in range(h):
        row = []
        for x in range(w):
            r = 40 + (x * 180) // max(w - 1, 1)
            g = 200 - (y * 150) // max(h - 1, 1)
            b = 90 + ((x + y) * 60) // max(w + h - 2, 1)
            if (w // 5) <= x < (w // 5) * 2 and (h // 4) <= y < (h // 4) * 3:
                r, g, b = 220, 40, 30
            if (x - w * 3 // 4) ** 2 + (y - h // 2) ** 2 < (min(w, h) // 4) ** 2:
                r, g, b = 20, 60, 230
            if (x * 3 + y * 5) % 23 == 0:
                r, g, b = 250, 250, 20
            if y == h - 3:
                r, g, b = 0, 0, 0
            row.append((r, g, b))
        px.append(row)
    return px


def qt_image(px):
    h, w = len(px), len(px[0])
    img = QImage(w, h, QImage.Format_RGB32)
    for y in range(h):
        for x in range(w):
            r, g, b = px[y][x]
            img.setPixel(x, y, 0xFF000000 | (r << 16) | (g << 8) | b)
    return img


def qt_write(name, px, quality, progressive, gray=False):
    img = qt_image(px)
    if gray:
        img = img.convertToFormat(QImage.Format_Grayscale8)
    wr = QImageWriter(os.path.join(out, name + ".jpg"), b"jpeg")
    wr.setQuality(quality)
    wr.setProgressiveScanWrite(progressive)
    assert wr.write(img)


def expected(name):
    pb = GdkPixbuf.Pixbuf.new_from_file(os.path.join(out, name + ".jpg"))
    w, h, n, stride = pb.get_width(), pb.get_height(), pb.get_n_channels(), pb.get_rowstride()
    data = pb.get_pixels()
    raw = bytearray()
    for y in range(h):
        for x in range(w):
            raw += data[y * stride + x * n : y * stride + x * n + 3]
    with open(os.path.join(out, name + ".rgb"), "wb") as f:
        f.write(raw)


# ----- a small baseline encoder -------------------------------------------------------------------------------

ZIGZAG = [
    0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63,
]
LUMA_Q = [
    16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22, 29, 51, 87, 80, 62,
    18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92, 49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99,
]
CHROMA_Q = [
    17, 18, 24, 47, 99, 99, 99, 99, 18, 21, 26, 66, 99, 99, 99, 99, 24, 26, 56, 99, 99, 99, 99, 99, 47, 66, 99, 99, 99, 99, 99, 99,
] + [99] * 32


def qt_tables():
    """The Huffman tables of Qt's baseline writer (the standard ones): {(class, id): (counts, symbols)}."""
    tmp = os.path.join(out, "_tmp.jpg")
    qt_write("_tmp", scene(16, 16), 80, False)
    d = open(tmp, "rb").read()
    os.remove(tmp)
    tables = {}
    i = 2
    while i < len(d):
        m = d[i + 1]
        n = d[i + 2] * 256 + d[i + 3]
        if m == 0xC4:
            p = i + 4
            while p < i + 2 + n:
                tc, th = d[p] >> 4, d[p] & 15
                counts = list(d[p + 1 : p + 17])
                total = sum(counts)
                tables[(tc, th)] = (counts, list(d[p + 17 : p + 17 + total]))
                p += 17 + total
        if m == 0xDA:
            break
        i += 2 + n
    return tables


HUFF = qt_tables()


def code_map(counts, symbols):
    codes, code, k = {}, 0, 0
    for length in range(1, 17):
        for _ in range(counts[length - 1]):
            codes[symbols[k]] = (code, length)
            code += 1
            k += 1
        code <<= 1
    return codes


def fdct(block):
    out = [0.0] * 64
    for v in range(8):
        for u in range(8):
            s = 0.0
            for y in range(8):
                for x in range(8):
                    s += block[y * 8 + x] * math.cos((2 * x + 1) * u * math.pi / 16) * math.cos((2 * y + 1) * v * math.pi / 16)
            cu = 1 / math.sqrt(2) if u == 0 else 1
            cv = 1 / math.sqrt(2) if v == 0 else 1
            out[v * 8 + u] = 0.25 * cu * cv * s
    return out


class BitOut:
    def __init__(self):
        self.buf = bytearray()
        self.acc = 0
        self.n = 0

    def put(self, value, length):
        self.acc = (self.acc << length) | (value & ((1 << length) - 1))
        self.n += length
        while self.n >= 8:
            b = (self.acc >> (self.n - 8)) & 255
            self.buf.append(b)
            if b == 255:
                self.buf.append(0)
            self.n -= 8
        self.acc &= (1 << self.n) - 1

    def flush(self):
        if self.n:
            self.put((1 << (8 - self.n)) - 1, 8 - self.n)


def magnitude(v):
    a = abs(v)
    size = a.bit_length()
    bits = v if v >= 0 else v + (1 << size) - 1
    return size, bits


def encode_block(bo, coefs, pred, dc_codes, ac_codes):
    dc = coefs[0]
    size, bits = magnitude(dc - pred)
    bo.put(*dc_codes[size])
    if size:
        bo.put(bits, size)
    run = 0
    for k in range(1, 64):
        v = coefs[ZIGZAG[k]]
        if v == 0:
            run += 1
            continue
        while run > 15:
            bo.put(*ac_codes[0xF0])
            run -= 16
        size, bits = magnitude(v)
        bo.put(*ac_codes[run * 16 + size])
        bo.put(bits, size)
        run = 0
    if run:
        bo.put(*ac_codes[0])
    return dc


def seg(marker, payload):
    return bytes([0xFF, marker]) + (len(payload) + 2).to_bytes(2, "big") + bytes(payload)


def encode_jpeg(px, sampling, gray=False, restart=0, separate=False, q16=False, scale=1.0, rgb=False, jfif=True):
    """A baseline JPEG. `sampling` is [(h, v)] per component; the first is the largest unless it is not."""
    h, w = len(px), len(px[0])
    ncomp = 1 if gray else 3
    if gray:
        planes = [[[0.299 * r + 0.587 * g + 0.114 * b for (r, g, b) in row] for row in px]]
    elif rgb:
        planes = [[[p[c] for p in row] for row in px] for c in range(3)]
    else:
        planes = [
            [[0.299 * r + 0.587 * g + 0.114 * b for (r, g, b) in row] for row in px],
            [[-0.168736 * r - 0.331264 * g + 0.5 * b + 128 for (r, g, b) in row] for row in px],
            [[0.5 * r - 0.418688 * g - 0.081312 * b + 128 for (r, g, b) in row] for row in px],
        ]
    hmax = max(s[0] for s in sampling)
    vmax = max(s[1] for s in sampling)
    mcux = -(-w // (8 * hmax))
    mcuy = -(-h // (8 * vmax))
    quants = [[max(1, min(255 if not q16 else 65535, round(q * scale))) for q in LUMA_Q], [max(1, min(255, round(q * scale))) for q in CHROMA_Q]]
    comps = []
    for c in range(ncomp):
        ch_, cv_ = sampling[c]
        fx, fy = hmax // ch_, vmax // cv_
        pw, ph = mcux * ch_ * 8, mcuy * cv_ * 8
        grid = []
        for y in range(ph):
            row = []
            for x in range(pw):
                # average of the fx by fy source samples, edges replicated
                s = 0.0
                for dy in range(fy):
                    for dx in range(fx):
                        sx = min(x * fx + dx, w - 1)
                        sy = min(y * fy + dy, h - 1)
                        s += planes[c][sy][sx]
                row.append(s / (fx * fy))
            grid.append(row)
        comps.append((ch_, cv_, pw // 8, ph // 8, grid, quants[0 if c == 0 or rgb else 1]))

    def block_coefs(c, bx, by):
        _, _, _, _, grid, q = comps[c]
        blk = [grid[by * 8 + y][bx * 8 + x] - 128 for y in range(8) for x in range(8)]
        f = fdct(blk)
        return [int(round(f[i] / q[i])) for i in range(64)]

    cache = {}

    def coefs_of(c, bx, by):
        if (c, bx, by) not in cache:
            cache[(c, bx, by)] = block_coefs(c, bx, by)
        return cache[(c, bx, by)]

    data = bytearray(b"\xff\xd8")
    if jfif:
        data += seg(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    if rgb:
        data += seg(0xEE, b"Adobe\x00\x64\x00\x00\x00\x00\x00")
    qs = []
    for t, q in enumerate(quants[: (1 if gray else 2)]):
        if q16:
            qs += [0x10 | t] + [x for i in range(64) for x in divmod(q[ZIGZAG[i]], 256)]
        else:
            qs += [t] + [q[ZIGZAG[i]] for i in range(64)]
    data += seg(0xDB, qs)
    sof = [8, h >> 8, h & 255, w >> 8, w & 255, ncomp]
    for c in range(ncomp):
        sof += [c + 1 if not rgb else b"RGB"[c], sampling[c][0] * 16 + sampling[c][1], 0 if (c == 0 or rgb) else 1]
    data += seg(0xC0, sof)
    for (tc, th), (counts, symbols) in sorted(HUFF.items()):
        if gray and th == 1:
            continue
        data += seg(0xC4, [tc * 16 + th] + counts + symbols)
    if restart:
        data += seg(0xDD, [restart >> 8, restart & 255])
    dcs = [code_map(*HUFF[(0, 0 if (c == 0 or rgb) else 1)]) for c in range(ncomp)]
    acs = [code_map(*HUFF[(1, 0 if (c == 0 or rgb) else 1)]) for c in range(ncomp)]

    def scan(cids):
        hdr = [len(cids)]
        for c in cids:
            t = 0 if (c == 0 or rgb) else 1
            hdr += [c + 1 if not rgb else b"RGB"[c], t * 16 + t]
        hdr += [0, 63, 0]
        out_ = bytearray(seg(0xDA, hdr))
        bo = BitOut()
        pred = {c: 0 for c in cids}
        if len(cids) == 1:
            c = cids[0]
            # a lone component: its own blocks, the real size rounded up to 8
            cw = -(-(-(-w * comps[c][0] // hmax)) // 8)
            chh = -(-(-(-h * comps[c][1] // vmax)) // 8)
            units = [[(c, u % cw, u // cw)] for u in range(cw * chh)]
        else:
            units = []
            for my in range(mcuy):
                for mx in range(mcux):
                    blocks = []
                    for c in cids:
                        hh, vv = comps[c][0], comps[c][1]
                        for vy in range(vv):
                            for hx in range(hh):
                                blocks.append((c, mx * hh + hx, my * vv + vy))
                    units.append(blocks)
        rst = 0
        for i, blocks in enumerate(units):
            if restart and i and i % restart == 0:
                bo.flush()
                out_ += bo.buf
                out_ += bytes([0xFF, 0xD0 + rst % 8])
                rst += 1
                bo = BitOut()
                pred = {c: 0 for c in cids}
            for c, bx, by in blocks:
                pred[c] = encode_block(bo, coefs_of(c, bx, by), pred[c], dcs[c], acs[c])
        bo.flush()
        out_ += bo.buf
        return out_

    if separate:
        for c in range(ncomp):
            data += scan([c])
    else:
        data += scan(list(range(ncomp)))
    data += b"\xff\xd9"
    return bytes(data)


def py_write(name, px, sampling, **kw):
    with open(os.path.join(out, name + ".jpg"), "wb") as f:
        f.write(encode_jpeg(px, sampling, **kw))


def main():
    big = scene(64, 48)
    odd = scene(37, 29)
    tiny = scene(13, 9)
    jobs = []
    # Qt: baseline, progressive, gray, a strong and a weak quality
    qt_write("qt_base", big, 85, False)
    qt_write("qt_prog", big, 85, True)
    qt_write("qt_prog_odd", odd, 60, True)
    qt_write("qt_gray", big, 90, False, gray=True)
    qt_write("qt_prog_gray", odd, 75, True, gray=True)
    qt_write("qt_low", odd, 15, False)
    qt_write("qt_high", odd, 100, False)
    qt_write("qt_tiny", tiny, 80, False)
    jobs += ["qt_base", "qt_prog", "qt_prog_odd", "qt_gray", "qt_prog_gray", "qt_low", "qt_high", "qt_tiny"]
    py_write("py_444", odd, [(1, 1), (1, 1), (1, 1)])
    py_write("py_420", odd, [(2, 2), (1, 1), (1, 1)])
    py_write("py_422", odd, [(2, 1), (1, 1), (1, 1)])
    py_write("py_440", odd, [(1, 2), (1, 1), (1, 1)])
    py_write("py_411", odd, [(4, 1), (1, 1), (1, 1)])
    py_write("py_gray", odd, [(1, 1)], gray=True)
    py_write("py_rst", big, [(2, 2), (1, 1), (1, 1)], restart=3)
    py_write("py_rst_sep", big, [(2, 1), (1, 1), (1, 1)], restart=5, separate=True)
    py_write("py_sep", odd, [(2, 2), (1, 1), (1, 1)], separate=True)
    py_write("py_q16", odd, [(1, 1), (1, 1), (1, 1)], q16=True, scale=3.0)
    py_write("py_rgb", odd, [(1, 1), (1, 1), (1, 1)], rgb=True, jfif=False)
    py_write("py_rgb_jfif", odd, [(1, 1), (1, 1), (1, 1)], rgb=True)
    py_write("py_tiny420", tiny, [(2, 2), (1, 1), (1, 1)])
    jobs += ["py_444", "py_420", "py_422", "py_440", "py_411", "py_gray", "py_rst", "py_rst_sep", "py_sep", "py_q16", "py_rgb", "py_rgb_jfif", "py_tiny420"]
    for name in jobs:
        expected(name)
    print("wrote", len(jobs), "fixtures to", out)


def texture(w, h):
    """A deterministic picture with smooth shading, mid-frequency texture and fine noise, so the files are not trivial."""
    state = 12345
    px = []
    for y in range(h):
        row = []
        for x in range(w):
            state = (state * 1103515245 + 12345) % 2147483648
            noise = (state >> 16) % 9 - 4
            base = 128 + 60 * math.sin(x / 37.0) * math.cos(y / 29.0)
            r = base + 50 * math.sin((x + y) / 11.0) + noise
            g = base + 40 * math.cos(x / 7.0 - y / 13.0) + noise
            b = 255 - base + 30 * math.sin(y / 5.0) + noise
            row.append((max(0, min(255, int(r))), max(0, min(255, int(g))), max(0, min(255, int(b)))))
        px.append(row)
    return px


def bench(directory):
    os.makedirs(directory, exist_ok=True)
    px = texture(1024, 768)
    global out
    saved = out
    out = directory
    qt_write("photo_base", px, 85, False)
    qt_write("photo_prog", px, 85, True)
    out = saved


main()
if len(sys.argv) > 2:
    bench(sys.argv[2])
