#!/usr/bin/env python3
"""Cut a few characters of one face of a Noto CJK collection into a small OpenType font, CFF or CFF2 as the source
is. Unlike the other tools this one needs fontTools (`pip install fonttools`); its output is committed.
Usage: make_cjk_subset.py SOURCE.ttc FACE OUT.otf
"""
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

TEXT = "A1 中文字永語한글かなア。、"


def main(source, face, out):
    options = subset.Options()
    options.name_IDs = []
    options.layout_features = []
    options.notdef_outline = True
    options.recalc_timestamp = False
    options.drop_tables += ["BASE", "GPOS", "GSUB", "GDEF", "VORG", "vhea", "vmtx", "DSIG", "STAT", "HVAR", "VVAR", "MVAR", "avar", "name", "OS/2", "post"]
    font = TTFont(source, fontNumber=int(face), recalcTimestamp=False)
    cutter = subset.Subsetter(options)
    cutter.populate(text=TEXT)
    cutter.subset(font)
    font.save(out)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
