#!/usr/bin/env python3
"""Write the small fonts of tests/fonts: one well-formed font that exercises every feature the reader supports, a
copy with a format 12 character map, and a series of broken ones, each with one defect the reader must refuse.
Standard library only; the files are reproducible. Usage: make_test_fonts.py OUTDIR
"""
import struct
import sys

UPEM = 1000


def simple(contours):
    """A simple glyph from contours of (x, y, on_curve) points; every coordinate is stored as a 16-bit delta."""
    pts = [p for c in contours for p in c]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    out = struct.pack(">hhhhh", len(contours), min(xs), min(ys), max(xs), max(ys))
    end = -1
    for c in contours:
        end += len(c)
        out += struct.pack(">H", end)
    out += struct.pack(">H", 0)
    out += bytes(1 if p[2] else 0 for p in pts)
    px = 0
    for p in pts:
        out += struct.pack(">h", p[0] - px)
        px = p[0]
    py = 0
    for p in pts:
        out += struct.pack(">h", p[1] - py)
        py = p[1]
    return out


def composite(parts):
    """A composite glyph from (glyph, dx, dy, matrix) parts; matrix is None, a scale, (sx, sy) or (a, b, c, d) in 2.14."""
    out = struct.pack(">hhhhh", -1, 0, 0, 1000, 1000)
    for i, (g, dx, dy, m) in enumerate(parts):
        flags = 0x1 | 0x2 | (0x20 if i + 1 < len(parts) else 0)
        extra = b""
        if isinstance(m, int):
            flags |= 0x8
            extra = struct.pack(">h", m)
        elif m is not None and len(m) == 2:
            flags |= 0x40
            extra = struct.pack(">hh", *m)
        elif m is not None:
            flags |= 0x80
            extra = struct.pack(">hhhh", *m)
        out += struct.pack(">HHhh", flags, g, dx, dy) + extra
    return out


SQUARE = [[(100, 0, True), (100, 700, True), (500, 700, True), (500, 0, True)]]
TRIANGLE = [[(0, 0, True), (250, 700, True), (500, 0, True)]]
# every point off the curve: the contour starts at an implied point
ROUND = [[(0, 0, False), (0, 700, False), (500, 700, False), (500, 0, False)]]
# starts off the curve, ends on it
LEAF = [[(0, 0, False), (250, 700, False), (500, 0, True)]]
# a counter: an outer square and an inner one of opposite winding
RING = [[(0, 0, True), (0, 700, True), (600, 700, True), (600, 0, True)], [(150, 150, True), (450, 150, True), (450, 550, True), (150, 550, True)]]


def pad4(b):
    return b + b"\0" * (-len(b) % 4)


def checksum(b):
    b = pad4(b)
    return sum(struct.unpack(">%dI" % (len(b) // 4), b)) & 0xFFFFFFFF


def cmap4(mapping):
    """Format 4 with one segment per code point, each reaching its glyph through idRangeOffset and glyphIdArray for
    the first one and idDelta for the rest, so both ways are exercised."""
    items = sorted(mapping.items())
    segs = [(c, c, g) for c, g in items]
    sc = len(segs) + 1
    ends = [s[1] for s in segs] + [0xFFFF]
    starts = [s[0] for s in segs] + [0xFFFF]
    deltas = [(s[2] - s[0]) & 0xFFFF for s in segs] + [1]
    offsets = [0] * sc
    glyph_array = b""
    # the first code point goes through glyphIdArray
    c0, g0 = items[0]
    deltas[0] = 0
    offsets[0] = 2 * (sc - 0) + 0
    glyph_array = struct.pack(">H", g0)
    body = struct.pack(">%dH" % sc, *ends) + b"\0\0" + struct.pack(">%dH" % sc, *starts)
    body += struct.pack(">%dH" % sc, *deltas) + struct.pack(">%dH" % sc, *offsets) + glyph_array
    sub = struct.pack(">HHHHHHH", 4, 14 + len(body), 0, 2 * sc, 0, 0, 0) + body
    return sub


def cmap12(mapping):
    items = sorted(mapping.items())
    groups = b"".join(struct.pack(">III", c, c, g) for c, g in items)
    return struct.pack(">HHIII", 12, 0, 16 + len(groups), 0, len(items)) + groups


def cmap_table(sub, platform=3, encoding=1):
    return struct.pack(">HHHHI", 0, 1, platform, encoding, 12) + sub


def kern_table(pairs):
    pairs = sorted(pairs)
    body = b"".join(struct.pack(">HHh", *p) for p in pairs)
    step = 1
    while step * 2 <= len(pairs):
        step *= 2
    sub = struct.pack(">HHHHHHH", 0, 14 + len(body), 1, len(pairs), 6 * step, step.bit_length() - 1, 6 * (len(pairs) - step))
    return struct.pack(">HH", 0, 1) + sub + body


def build(glyphs, advances, cmap, kern=None, long_loca=False, upem=UPEM, num_hmetrics=None, mutate=None):
    n = len(glyphs)
    glyf = b""
    loca = []
    for g in glyphs:
        loca.append(len(glyf))
        glyf += pad4(g)
    loca.append(len(glyf))
    head = struct.pack(">IIIIHHQQhhhhHHhhh", 0x00010000, 0x00010000, 0, 0x5F0F3CF5, 0, upem, 0, 0, 0, 0, 1000, 1000, 0, 8, 2, 1 if long_loca else 0, 0)
    nh = n if num_hmetrics is None else num_hmetrics
    hmtx = b"".join(struct.pack(">Hh", advances[i], 0) for i in range(nh)) + b"\0\0" * (n - nh)
    hhea = struct.pack(">IhhhHhhhhhhhhhhhH", 0x00010000, 800, -200, 100, 1000, 0, 0, 1000, 1, 0, 0, 0, 0, 0, 0, 0, nh)
    maxp = struct.pack(">IHHHHHHHHHHHHHH", 0x00010000, n, 64, 8, 4, 0, 0, 1, 0, 0, 0, 0, 0, 8, 2)
    tables = {
        "head": head,
        "hhea": hhea,
        "maxp": maxp,
        "hmtx": hmtx,
        "loca": struct.pack(">%dI" % len(loca), *loca) if long_loca else struct.pack(">%dH" % len(loca), *[v // 2 for v in loca]),
        "glyf": glyf,
        "cmap": cmap,
    }
    if kern is not None:
        tables["kern"] = kern
    if mutate:
        mutate(tables)
    return assemble(tables)


def assemble(tables, raw_lengths=None):
    names = sorted(tables)
    off = 12 + 16 * len(names)
    directory = b""
    blob = b""
    for name in names:
        body = tables[name]
        length = len(body) if not raw_lengths or name not in raw_lengths else raw_lengths[name]
        directory += struct.pack(">4sIII", name.encode(), checksum(body), off + len(blob), length)
        blob += pad4(body)
    nt = len(names)
    p = 1
    while p * 2 <= nt:
        p *= 2
    return struct.pack(">IHHHH", 0x00010000, nt, p * 16, p.bit_length() - 1, nt * 16 - p * 16) + directory + blob


# glyph 0 .notdef, 1 space, 2 A, 3 B, 4 C, 5 D (composite), 6 E (composite of composites), 7 F (a ring)
def good_glyphs():
    return [
        simple(SQUARE),
        b"",
        simple(TRIANGLE),
        simple(ROUND),
        simple(LEAF),
        composite([(2, 0, 0, 8192), (3, 300, 100, (16384, 8192)), (4, 0, 300, (8192, 0, 0, 16384))]),
        composite([(5, 50, 0, None), (2, 0, 0, None)]),
        simple(RING),
    ]


ADV = [600, 300, 700, 650, 600, 800, 900, 700]
MAP = {32: 1, 65: 2, 66: 3, 67: 4, 68: 5, 69: 6, 70: 7}


def good(**kw):
    args = dict(glyphs=good_glyphs(), advances=ADV, cmap=cmap_table(cmap4(MAP)), kern=kern_table([(2, 3, -80), (2, 2, -40), (3, 2, 25)]))
    args.update(kw)
    return build(**args)


def write(outdir, name, data):
    open("%s/%s" % (outdir, name), "wb").write(data)


def main(out):
    write(out, "tiny.ttf", good())
    write(out, "tiny12.ttf", good(cmap=cmap_table(cmap12({**MAP, 0x1F600: 7}), 3, 10), long_loca=True, num_hmetrics=3))
    # a full stop (the triangle) but no ellipsis: the ellipsis of a text is made of three of them
    write(out, "tiny_dots.ttf", good(cmap=cmap_table(cmap4({**MAP, 46: 2}))))
    base = good_glyphs()
    # a glyph that contains itself, and one that reaches itself through another
    g = list(base)
    g[5] = composite([(5, 0, 0, None)])
    write(out, "bad_self_composite.ttf", good(glyphs=g))
    g = list(base)
    g[5] = composite([(6, 0, 0, None)])
    write(out, "bad_cycle_composite.ttf", good(glyphs=g))
    # a chain of composites nested deeper than the cap (glyph i uses glyph i + 1)
    chain = list(base) + [composite([(8 + i + 1, 0, 0, None)]) for i in range(9)] + [simple(SQUARE)]
    write(out, "bad_deep_composite.ttf", good(glyphs=chain, advances=ADV + [500] * 10, cmap=cmap_table(cmap4({**MAP, 71: 8}))))
    # a binary tree of composites: 2 ** 7 leaves is more components than the cap allows, within the depth cap
    tree = list(base)
    tree.append(simple(SQUARE))
    for level in range(1, 6):
        tree.append(composite([(len(tree) - 1, 0, 0, None), (len(tree) - 1, 10, 0, None), (len(tree) - 1, 20, 0, None), (len(tree) - 1, 30, 0, None)]))
    write(out, "bad_fanout_composite.ttf", good(glyphs=tree, advances=ADV + [500] * 6, cmap=cmap_table(cmap4({**MAP, 71: len(tree) - 1}))))
    # a component placed by matching points
    g = list(base)
    g[5] = struct.pack(">hhhhh", -1, 0, 0, 1000, 1000) + struct.pack(">HHBB", 0x0000, 2, 0, 0)
    write(out, "bad_point_matching.ttf", good(glyphs=g))
    # a composite whose component list is cut off
    g = list(base)
    g[5] = composite([(2, 0, 0, None), (3, 0, 0, None)])[:-3]
    write(out, "bad_cut_composite.ttf", good(glyphs=g))
    # a composite that names a glyph beyond the font
    g = list(base)
    g[5] = composite([(999, 0, 0, None)])
    write(out, "bad_component_range.ttf", good(glyphs=g))
    # a simple glyph that claims 60000 points
    g = list(base)
    g[2] = struct.pack(">hhhhh", 1, 0, 0, 500, 700) + struct.pack(">H", 59999) + struct.pack(">H", 0) + b"\1" * 8
    write(out, "bad_many_points.ttf", good(glyphs=g))
    # contour ends that do not increase
    g = list(base)
    g[2] = struct.pack(">hhhhh", 2, 0, 0, 500, 700) + struct.pack(">HH", 2, 2) + struct.pack(">H", 0) + b"\1" * 3 + struct.pack(">hhh", 0, 100, 100) + struct.pack(">hhh", 0, 700, -700)
    write(out, "bad_contour_ends.ttf", good(glyphs=g))
    # a glyph whose coordinates run past its data
    g = list(base)
    g[2] = simple(TRIANGLE)[:-3]
    write(out, "bad_glyph_cut.ttf", good(glyphs=g))
    # loca that decreases, and loca that points past glyf
    def decreasing(t):
        loca = list(struct.unpack(">%dH" % (len(t["loca"]) // 2), t["loca"]))
        loca[3], loca[4] = loca[4], loca[3]
        t["loca"] = struct.pack(">%dH" % len(loca), *loca)
    write(out, "bad_loca_decreasing.ttf", good(mutate=decreasing))
    def beyond(t):
        loca = list(struct.unpack(">%dH" % (len(t["loca"]) // 2), t["loca"]))
        loca[-1] = 0xFFF0
        t["loca"] = struct.pack(">%dH" % len(loca), *loca)
    write(out, "bad_loca_beyond.ttf", good(mutate=beyond))
    # hostile character maps
    sub = bytearray(cmap4(MAP))
    sc = struct.unpack(">H", sub[6:8])[0] // 2
    ends = 14
    starts = 16 + 2 * sc
    # overlapping segments: the second starts where the first ends
    over = bytearray(sub)
    over[starts + 2:starts + 4] = struct.pack(">H", 32)
    write(out, "bad_cmap4_overlap.ttf", good(cmap=cmap_table(bytes(over))))
    # idRangeOffset that reads past the table
    far = bytearray(sub)
    far[starts + 4 * sc + 2 * 1:starts + 4 * sc + 2 * 1 + 2] = struct.pack(">H", 60000)
    write(out, "bad_cmap4_range.ttf", good(cmap=cmap_table(bytes(far))))
    # a last segment that does not end at 0xFFFF
    noend = bytearray(sub)
    noend[ends + 2 * (sc - 1):ends + 2 * (sc - 1) + 2] = struct.pack(">H", 0xFFF0)
    noend[starts + 2 * (sc - 1):starts + 2 * (sc - 1) + 2] = struct.pack(">H", 0xFFF0)
    write(out, "bad_cmap4_end.ttf", good(cmap=cmap_table(bytes(noend))))
    # segment count larger than the subtable
    big = bytearray(sub)
    big[6:8] = struct.pack(">H", 60000)
    write(out, "bad_cmap4_count.ttf", good(cmap=cmap_table(bytes(big))))
    # format 12: groups out of order, a group above U+10FFFF, a count of four billion
    s12 = cmap12(dict(MAP))
    unsorted = bytearray(s12)
    unsorted[16:28], unsorted[28:40] = s12[28:40], s12[16:28]
    write(out, "bad_cmap12_unsorted.ttf", good(cmap=cmap_table(bytes(unsorted), 3, 10)))
    high = bytearray(s12)
    high[16 + 12 * 6 + 4:16 + 12 * 6 + 8] = struct.pack(">I", 0x110000)
    write(out, "bad_cmap12_range.ttf", good(cmap=cmap_table(bytes(high), 3, 10)))
    many = bytearray(s12)
    many[12:16] = struct.pack(">I", 0xFFFFFFFF)
    write(out, "bad_cmap12_count.ttf", good(cmap=cmap_table(bytes(many), 3, 10)))
    # a cmap subtable record that points outside the table
    rec = bytearray(cmap_table(cmap4(MAP)))
    rec[8:12] = struct.pack(">I", 0x7FFFFFF0)
    write(out, "bad_cmap_offset.ttf", good(cmap=bytes(rec)))
    # kerning pairs out of order
    k = bytearray(kern_table([(2, 3, -80), (2, 2, -40), (3, 2, 25)]))
    k[18:24], k[24:30] = k[24:30], k[18:24]
    write(out, "bad_kern_unsorted.ttf", good(kern=bytes(k)))
    # a table that claims to be four gigabytes, and one that starts beyond the file
    data = bytearray(good())
    count = struct.unpack(">H", data[4:6])[0]
    for i in range(count):
        if data[12 + 16 * i:16 + 16 * i] == b"glyf":
            data[12 + 16 * i + 12:12 + 16 * i + 16] = struct.pack(">I", 0xFFFFFFF0)
    write(out, "bad_table_huge.ttf", bytes(data))
    data = bytearray(good())
    for i in range(count):
        if data[12 + 16 * i:16 + 16 * i] == b"hmtx":
            data[12 + 16 * i + 8:12 + 16 * i + 12] = struct.pack(">I", 0x7FFFFFF0)
    write(out, "bad_table_offset.ttf", bytes(data))
    # glyph count that the loca table cannot hold
    def more_glyphs(t):
        t["maxp"] = t["maxp"][:4] + struct.pack(">H", 5000) + t["maxp"][6:]
    write(out, "bad_glyph_count.ttf", good(mutate=more_glyphs))
    # units per em of zero
    def no_em(t):
        h = bytearray(t["head"])
        h[18:20] = b"\0\0"
        t["head"] = bytes(h)
    write(out, "bad_upem.ttf", good(mutate=no_em))
    # a glyph that is valid but would need a mask far above the cap at the largest size (upem 16, 30000 units wide)
    g = list(base)
    g[2] = simple([[(0, 0, True), (0, 30000, True), (30000, 30000, True), (30000, 0, True)]])
    write(out, "huge_glyph.ttf", good(glyphs=g, upem=16))
    # a font with PostScript outlines and one that is a collection
    write(out, "bad_postscript.ttf", b"OTTO" + good()[4:])
    write(out, "bad_collection.ttf", b"ttcf" + good()[4:])
    # a missing required table
    def drop(t):
        del t["hmtx"]
    write(out, "bad_no_hmtx.ttf", good(mutate=drop))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
