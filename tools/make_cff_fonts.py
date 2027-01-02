#!/usr/bin/env python3
"""Write the small CFF and CFF2 fonts of tests/fonts: three well-formed ones (a CFF font keyed by names, one keyed by
character identifiers with two font dictionaries, and a CFF2 font with variation data) and a series of broken ones,
each with one defect. Standard library only; the files are reproducible. Usage: make_cff_fonts.py OUTDIR
"""
import struct
import sys

from make_test_fonts import ADV, MAP, assemble, cmap4, cmap_table, good, write

OPS = {
    "hstem": [1], "vstem": [3], "vmoveto": [4], "rlineto": [5], "hlineto": [6], "vlineto": [7], "rrcurveto": [8],
    "callsubr": [10], "return": [11], "endchar": [14], "vsindex": [15], "blend": [16], "hstemhm": [18],
    "hintmask": [19], "cntrmask": [20], "rmoveto": [21], "hmoveto": [22], "vstemhm": [23], "rcurveline": [24],
    "rlinecurve": [25], "vvcurveto": [26], "hhcurveto": [27], "callgsubr": [29], "vhcurveto": [30], "hvcurveto": [31],
    "hflex": [12, 34], "flex": [12, 35], "hflex1": [12, 36], "flex1": [12, 37],
}


def number(v):
    if isinstance(v, float):
        return struct.pack(">Bi", 255, int(v * 65536))
    if -107 <= v <= 107:
        return bytes([v + 139])
    if 108 <= v <= 1131:
        return bytes([(v - 108) // 256 + 247, (v - 108) % 256])
    if -1131 <= v <= -108:
        return bytes([(-v - 108) // 256 + 251, (-v - 108) % 256])
    return struct.pack(">Bh", 28, v)


def cs(*items):
    """A charstring from numbers, operator names and raw bytes; a string may hold several of them."""
    out = b""
    for item in items:
        if isinstance(item, bytes):
            out += item
        elif isinstance(item, str):
            for word in item.split():
                if word in OPS:
                    out += bytes(OPS[word])
                else:
                    out += number(float(word) if "." in word else int(word))
        else:
            out += number(item)
    return out


def index(items, wide=False):
    head = struct.pack(">I" if wide else ">H", len(items))
    if not items:
        return head
    offsets = [1]
    for item in items:
        offsets.append(offsets[-1] + len(item))
    size = 1 if offsets[-1] < 256 else 2 if offsets[-1] < 65536 else 4
    return head + bytes([size]) + b"".join(v.to_bytes(size, "big") for v in offsets) + b"".join(items)


def entry(value, op):
    """One dictionary entry with its operands in the five-byte form, so that sizes do not depend on the values."""
    values = value if isinstance(value, tuple) else (value,)
    code = bytes([12, op - 1200]) if op >= 1200 else bytes([op])
    return b"".join(struct.pack(">Bi", 29, v) for v in values) + code


def private(subrs, extra=b""):
    """A private dictionary followed by its local subroutines; returns the two and the dictionary's size."""
    if not subrs:
        return extra, len(extra)
    size = len(extra) + 6
    return extra + entry(size, 19), size


def cff1(glyphs, gsubrs, fonts, select=None, fields=None, fonts_in_table=1, charstring_type=None):
    """A CFF table. `fonts` is a list of lists of local subroutines; with `select` (the bytes of an FDSelect) the
    table is keyed by character identifiers, else the single list belongs to the whole font."""
    header = bytes([1, 0, 4, 4])
    names = index([b"Tiny%d" % i for i in range(fonts_in_table)])
    cid = select is not None
    fields = fields or {}

    def top(at):
        out = b""
        if cid:
            out += entry((391, 392, 0), 1230)
        if charstring_type is not None:
            out += entry(charstring_type, 1206)
        out += entry(at["charset"], 15) + entry(at["charstrings"], 17)
        if cid:
            out += entry(at["fdarray"], 1236) + entry(at["fdselect"], 1237)
        else:
            out += entry((at["size"], at["private"]), 18)
        return out

    at = {"charset": 0, "charstrings": 0, "fdarray": 0, "fdselect": 0, "size": 0, "private": 0}
    for _ in range(2):
        head = header + names + index([top(at)] * fonts_in_table) + index([b"Adobe", b"Identity"]) + index(gsubrs)
        body = head
        at["charset"] = len(body)
        # format 0: a string or character identifier for every glyph after the first
        body += bytes([0]) + b"".join(struct.pack(">H", g) for g in range(1, len(glyphs)))
        at["charstrings"] = len(body)
        body += index(glyphs)
        privates = []
        for subrs in fonts:
            d, size = private(subrs)
            privates.append((size, len(body)))
            body += d + (index(subrs) if subrs else b"")
        at["size"], at["private"] = privates[0]
        if cid:
            at["fdselect"] = len(body)
            body += select
            at["fdarray"] = len(body)
            body += index([entry(p, 18) for p in privates])
        at.update(fields)
    return body


def cff2(glyphs, gsubrs, fonts, regions=(2, 1), select=None, vsindex=None):
    """A CFF2 table; `regions` are the region counts of the variation data of its store."""
    axis = lambda lo, peak, hi: struct.pack(">hhh", lo, peak, hi)
    total = max(regions) if regions else 0
    region_list = struct.pack(">HH", 1, total) + b"".join(axis(0, 16384, 16384) for _ in range(total))
    datas = [struct.pack(">HHH", 0, 0, n) + b"".join(struct.pack(">H", i) for i in range(n)) for n in regions]
    start = 8 + 4 * len(datas)
    offsets = []
    off = start + len(region_list)
    for d in datas:
        offsets.append(off)
        off += len(d)
    store = struct.pack(">HIH", 1, start, len(datas)) + b"".join(struct.pack(">I", o) for o in offsets) + region_list + b"".join(datas)
    store = struct.pack(">H", len(store)) + store

    def top(at):
        out = entry(at["charstrings"], 17) + entry(at["fdarray"], 1236)
        if select is not None:
            out += entry(at["fdselect"], 1237)
        return out + entry(at["vstore"], 24)

    at = {"charstrings": 0, "fdarray": 0, "fdselect": 0, "vstore": 0}
    for _ in range(2):
        t = top(at)
        body = struct.pack(">BBBH", 2, 0, 5, len(t)) + t + index(gsubrs, True)
        at["vstore"] = len(body)
        body += store
        at["charstrings"] = len(body)
        body += index(glyphs, True)
        privates = []
        for subrs in fonts:
            d, size = private(subrs, b"" if vsindex is None else entry(vsindex, 22))
            privates.append((size, len(body)))
            body += d + (index(subrs, True) if subrs else b"")
        if select is not None:
            at["fdselect"] = len(body)
            body += select
        at["fdarray"] = len(body)
        body += index([entry(p, 18) for p in privates], True)
    return body


def font(table, n, name="CFF ", mutate=None):
    """An OpenType font around a CFF or CFF2 table of `n` glyphs, with the metrics and the map of the tiny fonts."""
    advances = (ADV + [500] * n)[:n]
    head = struct.pack(">IIIIHHQQhhhhHHhhh", 0x00010000, 0x00010000, 0, 0x5F0F3CF5, 0, 1000, 0, 0, 0, 0, 1000, 1000, 0, 8, 2, 0, 0)
    tables = {
        "head": head,
        "hhea": struct.pack(">IhhhHhhhhhhhhhhhH", 0x00010000, 800, -200, 100, 1000, 0, 0, 1000, 1, 0, 0, 0, 0, 0, 0, 0, n),
        "maxp": struct.pack(">IH", 0x00005000, n),
        "hmtx": b"".join(struct.pack(">Hh", a, 0) for a in advances),
        "cmap": cmap_table(cmap4(MAP)),
        name: table,
    }
    if mutate:
        mutate(tables)
    return b"OTTO" + assemble(tables)[4:]


# glyph 0 .notdef (a square), 1 space, 2 a triangle, 3 curves of every kind, 4 the flex operators, 5 subroutines,
# 6 hints and masks, 7 a ring; the advance width comes before the first operator that clears the stack
def glyphs1():
    return [
        cs("600 100 0 rmoveto 700 400 -700 vlineto endchar"),
        cs("300 endchar"),
        cs("0 0 rmoveto 250 700 250 -700 rlineto endchar"),
        cs("50 0 rmoveto 0 100 100 100 100 0 rrcurveto 10 20 30 40 50 hhcurveto 40 10 20 30 vvcurveto",
           "10 20 30 40 hvcurveto 10 20 30 40 50 60 70 80 5 vhcurveto 1 2 3 4 5 6 7 8 rcurveline",
           "1 2 3 4 5 6 7 8 rlinecurve 20.5 -30.25 rlineto 30 hmoveto 40 vlineto 50 -20 rlineto endchar"),
        cs("100 100 rmoveto 10 20 30 40 50 60 70 hflex 10 20 30 40 50 60 70 80 90 100 11 12 50 flex",
           "10 20 30 40 50 60 70 80 90 hflex1 100 10 20 30 40 50 60 70 80 90 15 flex1",
           "1 90 3 80 5 70 7 60 9 50 25 flex1 endchar"),
        cs("-107 callsubr -107 callgsubr endchar"),
        cs("600 10 20 30 40 hstemhm 50 60 hintmask", b"\xe0", "0 vmoveto 100 200 rlineto cntrmask", b"\x80",
           "300 hlineto endchar"),
        cs("0 0 rmoveto 700 600 -700 vlineto -450 150 rmoveto 300 400 -300 hlineto endchar"),
    ]


LOCAL = [cs("10 10 rmoveto 100 0 rlineto -106 callsubr return"), cs("0 100 rlineto return")]
GLOBAL = [cs("200 200 rmoveto 100 0 rlineto 0 100 rlineto return")]


def glyphs2():
    """The same shapes for CFF2: no widths, no endchar, no return, and blends whose deltas must be dropped."""
    return [
        cs("100 0 1 2 3 4 2 blend rmoveto 700 400 -700 vlineto"),
        b"",
        cs("0 0 rmoveto 250 700 9 9 9 9 2 blend 250 -700 rlineto"),
        cs("1 vsindex 50 0 5 6 2 blend rmoveto 0 100 100 100 100 0 7 7 7 7 7 7 6 blend rrcurveto"),
        cs("100 100 rmoveto 10 20 30 40 50 60 70 hflex"),
        cs("-107 callsubr -107 callgsubr"),
        cs("10 20 30 40 hstemhm 50 60 hintmask", b"\xe0", "0 vmoveto 100 200 rlineto 300 hlineto"),
        cs("0 0 rmoveto 700 600 -700 vlineto -450 150 rmoveto 300 400 -300 hlineto"),
    ]


LOCAL2 = [cs("10 10 rmoveto 100 0 rlineto -106 callsubr"), cs("0 100 rlineto")]
GLOBAL2 = [cs("200 200 rmoveto 100 0 rlineto 0 100 rlineto")]


def select3(ranges, end):
    return struct.pack(">BH", 3, len(ranges)) + b"".join(struct.pack(">HB", g, fd) for g, fd in ranges) + struct.pack(">H", end)


CID_LOCAL = [[cs("1 1 rlineto return")], LOCAL]
CID_SELECT = select3([(0, 0), (5, 1), (6, 0)], 8)


def main(out):
    good1 = cff1(glyphs1(), GLOBAL, [LOCAL])
    write(out, "cff_tiny.otf", font(good1, 8))
    cid = cff1(glyphs1(), GLOBAL, CID_LOCAL, select=CID_SELECT)
    write(out, "cff_cid.otf", font(cid, 8))
    select0 = bytes([0, 0, 0, 0, 0, 0, 1, 0, 0])
    write(out, "cff2_tiny.otf", font(cff2(glyphs2(), GLOBAL2, [[cs("1 1 rlineto")], LOCAL2], select=select0), 8, "CFF2"))

    def table(name, data, n=8, kind="CFF "):
        write(out, "bad_cff_%s.otf" % name, font(data, n, kind))

    # broken structure: refused when the font is parsed
    table("version", bytes([3]) + good1[1:])
    table("header", good1[:2] + bytes([200]) + good1[3:])
    table("fonts", cff1(glyphs1(), GLOBAL, [LOCAL], fonts_in_table=2))
    table("type", cff1(glyphs1(), GLOBAL, [LOCAL], charstring_type=1))
    table("count", cff1(glyphs1()[:7], GLOBAL, [LOCAL]))
    table("charstrings", cff1(glyphs1(), GLOBAL, [LOCAL], fields={"charstrings": 100000}))
    table("private", cff1(glyphs1(), GLOBAL, [LOCAL], fields={"private": 100000}))
    names = good1[:4]
    table("offsize", names + struct.pack(">HB", 1, 9) + good1[7:])
    table("offsets", names + struct.pack(">HBBB", 1, 1, 1, 0) + good1[9:])
    table("start", names + struct.pack(">HBB", 1, 1, 2) + good1[8:])
    table("select_format", cff1(glyphs1(), GLOBAL, CID_LOCAL, select=bytes([7, 0, 0])))
    table("select_font", cff1(glyphs1(), GLOBAL, CID_LOCAL, select=select3([(0, 0), (5, 2)], 8)))
    table("select_order", cff1(glyphs1(), GLOBAL, CID_LOCAL, select=select3([(0, 0), (5, 1), (5, 0)], 8)))
    table("select_end", cff1(glyphs1(), GLOBAL, CID_LOCAL, select=select3([(0, 0), (5, 1)], 7)))
    table("select_missing", cff2(glyphs2(), GLOBAL2, [LOCAL2, LOCAL2]), kind="CFF2")

    # broken glyphs: the font parses, glyph 2 fails when it is asked for
    def glyph(name, code, gsubrs=GLOBAL, local=LOCAL):
        shapes = glyphs1()
        shapes[2] = code
        table(name, cff1(shapes, gsubrs, [local]))

    glyph("recursion", cs("-107 callsubr endchar"), local=[cs("-107 callsubr return")])
    # each level calls the next eight times: 8 to the 9th calls within the depth cap
    fan = [cs(*["%d callsubr" % (k - 106)] * 8, "return") for k in range(9)] + [cs("return")]
    glyph("fanout", cs("-107 callsubr endchar"), local=fan)
    glyph("no_subr", cs("0 callsubr endchar"))
    glyph("stack", cs("1 " * 49, "endchar"))
    glyph("no_endchar", cs("0 0 rmoveto 10 10 rlineto"))
    glyph("cut_number", cs("0 0 rmoveto", b"\x1c\x01"))
    glyph("cut_mask", cs("1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 hintmask", b""))
    glyph("stems", cs(*["1 2 " * 20 + "hstem"] * 5, "endchar"))
    glyph("operator", cs("1 2", b"\x0c\x0a", "endchar"))
    glyph("reserved", cs(b"\x02", "endchar"))
    glyph("arguments", cs("0 0 rmoveto 1 2 3 rrcurveto endchar"))
    glyph("no_move", cs("10 10 rlineto endchar"))
    glyph("coordinate", cs("30000 0 rmoveto 30000 0 rlineto endchar"))
    glyph("points", cs("0 0 rmoveto", "-107 callsubr " * 400, "endchar"), local=[cs("1 1 " * 24, "rlineto return")])
    glyph("accent", cs("0 0 65 194 endchar"))

    def glyph2(name, code, **kw):
        shapes = glyphs2()
        shapes[2] = code
        table(name, cff2(shapes, GLOBAL2, [LOCAL2], **kw), kind="CFF2")

    glyph2("blend", cs("0 0 rmoveto 1 2 3 9 blend rlineto"))
    glyph2("vsindex", cs("7 vsindex 0 0 rmoveto 1 1 1 blend"))
    glyph2("endchar2", cs("endchar"))
    glyph2("stack2", cs("1 " * 514))

    # a CFF font that says it has TrueType outlines, and one without either table
    write(out, "bad_cff_missing.otf", b"OTTO" + good()[4:])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
