# Testing

`bash check.sh` runs everything. The pieces:

| Command | What it checks |
|---|---|
| `python3 tools/check_docs.py` | every public name has a `///` doc comment |
| `python3 docs/check_snippets.py` | the code blocks of the docs are in the files they name |
| `bash tools/api.sh \| diff docs/API.txt -` | the public API is the one listed |
| `yerux test src tests` | all tests below |
| `python3 tools/png_check.py tests/golden/*.png` | the goldens are valid PNG for a decoder that is not Yolk (CRC-32, zlib, Adler-32, filters) |
| `examples/draw` | the example builds, runs, and writes a PNG the same checker accepts |
| `bench` | the benchmark program still builds |

## The test files

| File | Content |
|---|---|
| `tests/color_geom.yx` | exact division by 255 over all 65,026 inputs, premultiply round trip, fixed point, rectangles, matrices, blend channels |
| `tests/drawing.yx` | rectangles, lines, clip, translate, save depth, equivalences (halves equal the whole, thin line equals rectangle) |
| `tests/golden.yx`, `tests/scenes.yx`, `tests/pathscenes.yx`, `tests/scenes3.yx`, `tests/textscenes.yx`, `tests/scenes5.yx` | 88 scenes (15 of rectangles and lines, 16 of paths and strokes, 23 of gradients, clips, images and shadows, 27 of text, 7 of dashes and blend modes) against `tests/golden/*.png`, tolerance 0 |
| `tests/paths.yx` | builder, flattening bounds, exact coverage properties (aligned rectangle equals `draw_rect`, circle symmetry, halves add up, fill rules), a 32 by 32 supersampling reference, transforms, stroke geometry |
| `tests/png.yx` | round trips, the fixtures of another encoder, every color type and bit depth |
| `tests/hostile.yx` | a negative test for every cap; truncated, corrupted and malicious PNG and zlib data; a decompression bomb |
| `tests/hostile_paths.yx` | a negative test for every cap of phase 2: verbs, points, flattened edges, stroke width, stroke points; extreme coordinates and degenerate shapes |
| `tests/phase3.yx` | properties of phase 3: a gradient of two equal stops is flat and equals a plain fill, premultiplied interpolation, repeat and mirror, a clip by an aligned rectangle path is `clip_rect`, clips intersect and restore, drawing an image at scale one is a copy, a quarter turn is an exact transposition, blur and shadow |
| `tests/hostile3.yx` | a negative test for every cap of phase 3: gradient stops and geometry, clip mask memory, mask and save depth, image transform terms, blur radius and size, shadow size |
| `tests/phase4.yx` | properties of phase 4: the real font reads, tiny-font outlines (implied points, matrices, nesting), exact glyph masks, the width of a line equals the sum of the advances, doubling the size, lines, controls and tabs, alignment, ellipsis, strict UTF-8, empty text, determinism of cached glyphs, translation, paint and clip, cache cap and eviction |
| `tests/hostile4.yx` | a negative test for every cap of phase 4 and one font for each defect in `tests/fonts/bad_*.ttf`; every truncation of two fonts; absurd positions and sizes |
| `tests/cff.yx` | CFF and CFF2: contours against those fontTools gives, collections and fallbacks, a font for each defect in `tests/fonts/bad_cff_*.otf`, every truncation and damaged byte of the good ones |
| `tests/textscenes.yx` | the 27 scenes of the text goldens (`tests/golden/t4_*.png`, listed in `tests/golden.yx`) |
| `tests/fuzz4.yx` | deterministic fuzzing of phase 4: mutated fonts (flipped bytes, runs, truncations, extreme 16-bit fields, copied blocks) and random text |
| `tests/scenes5.yx` | the 7 scenes of the phase 5 goldens (`tests/golden/p5_*.png`, listed in `tests/golden.yx`): the extra blend modes and dashed strokes |
| `tests/phase5.yx` | properties of phase 5: known results of the extra blend modes, every mode keeps a valid premultiplied pixel, a dashed butt line is the sum of aligned rectangles, phase and odd patterns, a long dash is the plain stroke, dashing is deterministic |
| `tests/hostile6.yx` | a negative test for the dash caps (bad patterns, too many dashes, extreme phases and coordinates) and deterministic fuzzing of dashes and modes |
| `tests/jpeg.yx` | the 21 fixtures of `tests/fixtures/*.jpg` against the pixels of another decoder (`*.rgb`) at tolerance 0, `info`, gray and color, determinism, the facade (`from_jpeg`, `from_image`, `load_jpeg`), a decoded image drawn at scale one (an exact copy) and scaled |
| `tests/hostile5.yx` | JPEG: every dimension cap, a small file claiming a large image, every header field out of range, unsupported processes, broken quantization and Huffman tables, broken scan headers and progressive bands, restart markers, the scan cap, every truncation of five baseline and two progressive files |
| `tests/fuzz5.yx` | deterministic fuzzing of the JPEG reader: flipped bytes, runs, extreme fields, copied blocks, truncation, and every byte of a progressive scan changed in turn |
| `tests/jpegkit.yx` | helpers that find and patch the segments of a JPEG file |
| `tests/fuzz.yx` | deterministic fuzzing with a fixed seed: drawing calls, PNG and zlib mutations, random paths, random gradients, clips by path, images and shadows with absurd coordinates, random blurs |

## Golden images

A golden is a PNG written by Yolk and reviewed by a person. The test renders the scene and compares it with
`diff` at tolerance 0; any differing pixel fails and the message names the first one.

Look at many goldens at once with a contact sheet (enlarged, pixels visible, transparency on a checkerboard):

```sh
cd tests/golden && python3 -I ../../tools/contact_sheet.py 4 /tmp/sheet.png path_*.png
```

To add or change a golden, update it explicitly, then **look at the images** and review the diff of the files:

```sh
YOLK_UPDATE_GOLDENS=1 yerux test tests/golden.yx
```

`check.sh` never sets that variable, so a golden can only change on purpose.

## Fixtures

`tests/fixtures/*.png` are written by `tools/make_fixtures.py` with Python's zlib, not by Yolk: dynamic Huffman
blocks, all five row filters, 1, 2, 4, 8 and 16 bit samples, palettes with transparency, a color key, an ancillary
chunk, a stored block, an interlaced file (refused) and a decompression bomb (48 MiB of zeros in 48 KB, refused at the
size the header promises). Regenerate with `python3 tools/make_fixtures.py tests/fixtures`.

## JPEG fixtures

`tests/fixtures/*.jpg` come from `tools/make_jpeg_fixtures.py` (PyQt5 for Qt's JPEG writer, PyGObject with GdkPixbuf for
the other decoder, both needed only to regenerate): `qt_*` are written by Qt (baseline, progressive with successive
approximation, gray, qualities 15 to 100), `py_*` by a baseline encoder in the script (sampling 4:4:4, 4:2:2, 4:4:0,
4:1:1, 4:2:0, odd sizes, restart intervals, one scan per component, 16-bit tables, RGB with and without a JFIF
marker). `*.rgb` is the expected `width * height * 3` bytes. The test compares at tolerance 0, which the decoder meets;
upsampling by replication would not. `bench/data` holds the two larger files of the benchmark.

## Fuzzing

`tests/fuzz.yx` uses a generator of its own with a fixed seed, so a failure is the same failure every run. It draws
random rectangles, lines, saves and restores with coordinates up to the largest integer, checks that pixels outside the
clip are untouched and that every pixel is a valid premultiplied color, and mutates valid PNG and zlib data
thousands of times: the answer is `Ok` with a valid result or `Err`, never a panic.

Path fuzzing draws random paths (up to 24 verbs, coordinates that are mostly small and sometimes 2^63-1 or a
billion), fills and strokes them with random rules, widths (some above the cap), joins, caps and blend modes, and
checks that every call answers `Ok` or `Err`, that the surface stays a valid premultiplied image and that no pixel
outside the clip changes. The caps keep the time bounded: the worst path is cut off at a million edges.

## Fonts

`tests/fonts/sans-subset.ttf` is the one real font (a subset of Liberation Sans, under the SIL Open Font License; the
license and the origin are in `tests/fonts/OFL.txt`). Regenerate it with
`python3 tools/make_font_subset.py /usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf tests/fonts/sans-subset.ttf`.
`cff_tiny.otf`, `cff_cid.otf`, `cff2_tiny.otf` and `bad_cff_*.otf` come from
`python3 tools/make_cff_fonts.py tests/fonts`, and `cjk-subset.otf` and `cjk2-subset.otf` (a few characters of Noto
Sans CJK, under the SIL Open Font License) from `tools/make_cjk_subset.py`, which needs fontTools.
`tiny.ttf`, `tiny12.ttf`, `tiny_dots.ttf`, `huge_glyph.ttf` and the `bad_*.ttf` series come from
`python3 tools/make_test_fonts.py tests/fonts`: every glyph of the tiny fonts is a shape known by heart (a square, a
triangle, a contour of off-curve points, a leaf, composites with a scale, an axis matrix and nesting, a ring), and
every broken font has exactly one defect, named by its file. The text goldens (`t4_*`) are compared at tolerance 0 like
the others; look at them with the contact sheet before committing:

```sh
cd tests/golden && python3 -I ../../tools/contact_sheet.py 2 /tmp/sheet.png t4_*.png
```
