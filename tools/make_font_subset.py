#!/usr/bin/env python3
"""Cut a small TrueType subset out of a larger font, with the standard library only.

The subset keeps ASCII, Latin-1 and a few common punctuation marks, drops hinting (the instructions of glyphs and the
cvt, fpgm, prep and gasp tables), names and OS/2 data, and rewrites head, maxp, hhea, hmtx, loca, glyf, cmap (format
4) and kern (format 0) for the remaining glyphs. Usage: make_font_subset.py SOURCE.ttf OUT.ttf
"""
import struct
import sys

CODEPOINTS = list(range(0x20, 0x7F)) + list(range(0xA0, 0x100)) + [0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x20AC]


def tables_of(data):
    count = struct.unpack(">H", data[4:6])[0]
    out = {}
    for i in range(count):
        tag, _, off, length = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
        out[tag.decode("latin-1")] = data[off:off + length]
    return out


def source_cmap(table):
    """The (3, 1) format 4 map of the source font as a dict from code point to glyph index."""
    count = struct.unpack(">H", table[2:4])[0]
    for i in range(count):
        plat, enc, off = struct.unpack(">HHI", table[4 + 8 * i:12 + 8 * i])
        if (plat, enc) == (3, 1):
            sub = table[off:]
            fmt, length, _, segx2 = struct.unpack(">HHHH", sub[:8])
            assert fmt == 4
            seg = segx2 // 2
            ends = struct.unpack(">%dH" % seg, sub[14:14 + 2 * seg])
            base = 16 + 2 * seg
            starts = struct.unpack(">%dH" % seg, sub[base:base + 2 * seg])
            deltas = struct.unpack(">%dh" % seg, sub[base + 2 * seg:base + 4 * seg])
            offs = struct.unpack(">%dH" % seg, sub[base + 4 * seg:base + 6 * seg])
            result = {}
            for k in range(seg):
                for c in range(starts[k], ends[k] + 1):
                    if c == 0xFFFF:
                        continue
                    if offs[k] == 0:
                        g = (c + deltas[k]) & 0xFFFF
                    else:
                        at = base + 4 * seg + 2 * k + offs[k] + 2 * (c - starts[k])
                        g = struct.unpack(">H", sub[at:at + 2])[0]
                        if g:
                            g = (g + deltas[k]) & 0xFFFF
                    if g:
                        result[c] = g
            return result
    raise SystemExit("no (3, 1) cmap")


def glyph_slice(glyf, loca, long_loca, g):
    if long_loca:
        a, b = struct.unpack(">II", loca[4 * g:4 * g + 8])
    else:
        a, b = (v * 2 for v in struct.unpack(">HH", loca[2 * g:2 * g + 4]))
    return glyf[a:b]


def components(raw):
    """Offsets of the glyph index of every component of a composite glyph, and the flag word positions."""
    out = []
    at = 10
    while True:
        flags, index = struct.unpack(">HH", raw[at:at + 4])
        out.append((at, flags))
        at += 4 + (4 if flags & 1 else 2)
        if flags & 0x8:
            at += 2
        elif flags & 0x40:
            at += 4
        elif flags & 0x80:
            at += 8
        if not flags & 0x20:
            return out, at


def closure(glyf, loca, long_loca, wanted):
    seen = set()
    todo = list(wanted)
    while todo:
        g = todo.pop()
        if g in seen:
            continue
        seen.add(g)
        raw = glyph_slice(glyf, loca, long_loca, g)
        if len(raw) >= 10 and struct.unpack(">h", raw[:2])[0] < 0:
            comps, _ = components(raw)
            for at, _ in comps:
                todo.append(struct.unpack(">H", raw[at + 2:at + 4])[0])
    return sorted(seen)


def strip_and_remap(raw, remap):
    if len(raw) < 10:
        return b""
    n = struct.unpack(">h", raw[:2])[0]
    if n >= 0:
        at = 10 + 2 * n
        ilen = struct.unpack(">H", raw[at:at + 2])[0]
        return raw[:10 + 2 * n] + b"\0\0" + raw[at + 2 + ilen:]
    comps, end = components(raw)
    body = bytearray(raw[:end])
    for at, flags in comps:
        old = struct.unpack(">H", body[at + 2:at + 4])[0]
        body[at + 2:at + 4] = struct.pack(">H", remap[old])
        body[at:at + 2] = struct.pack(">H", flags & ~0x100)
    return bytes(body)


def pad4(b):
    return b + b"\0" * (-len(b) % 4)


def checksum(b):
    b = pad4(b)
    return sum(struct.unpack(">%dI" % (len(b) // 4), b)) & 0xFFFFFFFF


def main(src, out):
    data = open(src, "rb").read()
    t = tables_of(data)
    long_loca = struct.unpack(">h", t["head"][50:52])[0] == 1
    cmap = source_cmap(t["cmap"])
    keep_cp = [c for c in CODEPOINTS if c in cmap]
    first = sorted({cmap[c] for c in keep_cp} | {0})
    glyphs = closure(t["glyf"], t["loca"], long_loca, first)
    # glyph ids follow the order of the code points that reach them, so runs of code points are runs of glyphs
    order = [0]
    for c in keep_cp:
        if cmap[c] not in order:
            order.append(cmap[c])
    order += [g for g in glyphs if g not in order]
    remap = {g: i for i, g in enumerate(order)}
    n = len(order)
    num_h = struct.unpack(">H", t["hhea"][34:36])[0]
    glyf = bytearray()
    loca = []
    hmtx = bytearray()
    for g in order:
        loca.append(len(glyf))
        glyf += pad4(strip_and_remap(glyph_slice(t["glyf"], t["loca"], long_loca, g), remap))
        if g < num_h:
            adv, lsb = struct.unpack(">Hh", t["hmtx"][4 * g:4 * g + 4])
        else:
            adv = struct.unpack(">H", t["hmtx"][4 * (num_h - 1):4 * (num_h - 1) + 2])[0]
            lsb = struct.unpack(">h", t["hmtx"][4 * num_h + 2 * (g - num_h):][:2])[0]
        hmtx += struct.pack(">Hh", adv, lsb)
    loca.append(len(glyf))
    head = bytearray(t["head"])
    short = len(glyf) < 131072
    head[50:52] = struct.pack(">h", 0 if short else 1)
    head[8:12] = b"\0\0\0\0"
    loca_bytes = struct.pack(">%dH" % len(loca), *[v // 2 for v in loca]) if short else struct.pack(">%dI" % len(loca), *loca)
    maxp = bytearray(t["maxp"])
    maxp[4:6] = struct.pack(">H", n)
    hhea = bytearray(t["hhea"])
    hhea[34:36] = struct.pack(">H", n)
    # cmap format 4, one segment per run of consecutive code points mapped to consecutive glyphs
    runs = []
    for c in keep_cp:
        g = remap[cmap[c]]
        if runs and runs[-1][1] + 1 == c and runs[-1][3] + 1 == g:
            runs[-1][1] = c
            runs[-1][3] = g
        else:
            runs.append([c, c, g, g])
    segs = [(a, b, (g0 - a) & 0xFFFF) for a, b, g0, _ in runs] + [(0xFFFF, 0xFFFF, 1)]
    sc = len(segs)
    sub = struct.pack(">HHHHHHH", 4, 16 + 8 * sc, 0, 2 * sc, 0, 0, 0)
    sub += struct.pack(">%dH" % sc, *[s[1] for s in segs]) + b"\0\0"
    sub += struct.pack(">%dH" % sc, *[s[0] for s in segs])
    sub += struct.pack(">%dH" % sc, *[s[2] for s in segs])
    sub += b"\0\0" * sc
    p = 1
    while p * 2 <= sc:
        p *= 2
    log = p.bit_length() - 1
    sub = sub[:8] + struct.pack(">HHH", 2 * p, log, 2 * sc - 2 * p) + sub[14:]
    cmap_bytes = struct.pack(">HHHHI", 0, 1, 3, 1, 12) + sub
    # kern format 0 for the pairs that survive
    tables = {"head": bytes(head), "hhea": bytes(hhea), "maxp": bytes(maxp), "hmtx": bytes(hmtx), "loca": loca_bytes, "glyf": bytes(glyf), "cmap": cmap_bytes}
    if "kern" in t:
        k = t["kern"]
        npairs = struct.unpack(">H", k[10:12])[0]
        pairs = []
        for i in range(npairs):
            l, r, v = struct.unpack(">HHh", k[18 + 6 * i:24 + 6 * i])
            if l in remap and r in remap:
                pairs.append((remap[l], remap[r], v))
        pairs.sort()
        body = b"".join(struct.pack(">HHh", *p) for p in pairs)
        step = 1
        while step * 2 <= len(pairs):
            step *= 2
        sub = struct.pack(">HHHHHHH", 0, 14 + len(body), 1, len(pairs), 6 * step, step.bit_length() - 1, 6 * (len(pairs) - step))
        tables["kern"] = struct.pack(">HH", 0, 1) + sub + body
    names = sorted(tables)
    off = 12 + 16 * len(names)
    directory = b""
    blob = b""
    for name in names:
        body = tables[name]
        directory += struct.pack(">4sIII", name.encode(), checksum(body), off + len(blob), len(body))
        blob += pad4(body)
    nt = len(names)
    p = 1
    while p * 2 <= nt:
        p *= 2
    header = struct.pack(">IHHHH", 0x00010000, nt, p * 16, p.bit_length() - 1, nt * 16 - p * 16)
    font = bytearray(header + directory + blob)
    open(out, "wb").write(font)
    print("%d glyphs, %d bytes" % (n, len(font)))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
