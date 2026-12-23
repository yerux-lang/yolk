# Design

Yolk is a deterministic 2D rasterizer for the CPU in pure Yerux. It draws into a surface in memory and writes PNG;
Yonder will use it to move from "a list of commands rendered as text or SVG" to real pixels, and in the last phase to a
window. This page records the decisions that shape the code.

## Principles

1. **Determinism.** The same calls give the same bytes, which makes exact golden images possible.
2. **Integer arithmetic.** Fixed point (24.8 for coordinates, 16.16 for matrix terms) and coverage in 0..=255 on the hot
   path. No floating point, so no difference between machines.
3. **Everything bounded and checked.** Every input size is capped and every operation is checked. Errors are
   `Result`, never silent wrap-around. Overflow checks and bounds checks are never removed to gain speed.
4. **One pixel format, one blend path.** Premultiplied RGBA8 only.
5. **No GPU, no shader language, no vector instructions.**

## Decisions

- **Numeric type of the API: `Int` everywhere.** Pixel coordinates are whole pixels. Where sub-pixel precision matters
  (points, matrices, and from phase 2 paths) the unit is 24.8 fixed point, and matrix scale terms are 16.16. A decimal
  type could be added later as a convenience layer without touching the inside.
- **No bitwise operators.** Yerux 3.2.7 has none; the code uses `/`, `%` and multiplication by powers of two. CRC-32
  comes from `std.hash`.
- **A canvas owns its surface.** A borrow cannot be stored in a struct, so `canvas(surface)` takes ownership and
  `into_surface` gives it back (`snapshot` copies). The surface is held in a one-element list because Yerux cannot
  move a field out of a struct.
- **PNG functions live in `codec_png`, not on `Surface`.** The codec needs the surface type, and a module cannot
  import one that imports it back.
- **Line pen.** A line of width `w` is the one-pixel integer line with every pixel widened to a `w` by `w` square.
  The squares are merged row by row, so each pixel is blended once. This is exact, needs no mask memory, and costs
  at most `w` row updates per step (width is capped at 1024).
- **Blend arithmetic.** `div255(x) = (t + t / 256) / 256` with `t = x + 128` is the exactly rounded quotient for every
  product of two bytes (a test covers all 65,026 values). Blending happens in sRGB, not linear light.
- **Clamp, do not fail, on coordinates.** Drawing calls cannot return an error for a large coordinate without making
  every call site handle it; instead every coordinate and translation is clamped to plus or minus 4,194,304 pixels
  first, which also makes every product below 2^62. Sizes that allocate memory (`surface`, `decode`) do return `Err`.
- **Deflate.** Hash chains (24 candidates, 32 KiB window, matches 3 to 258) and the fixed Huffman code; stored blocks
  when that is not smaller. Compression is not a goal: a flat 512 by 512 image takes about 6 KB. Dynamic Huffman
  blocks are the first thing to add if size matters.
- **Inflate.** Table-driven Huffman decoding; reads stored, fixed and dynamic blocks; the output cap is checked before
  every write, so a bomb stops at the size the header promises.
- **Goldens are Yolk's own output, reviewed by a person**, and a second decoder (Python's zlib) validates the files.

## Open decisions

- **Free font for the text tests (phase 4).** Candidates under an open license: DejaVu Sans (free license, broad
  coverage), Roboto (Apache-2.0), Inter or Noto Sans (SIL OFL). The choice waits for the font reader; the license of the
  file chosen must be checked and shipped next to it.
- Whether phase 5 includes mouse events in the window or only presents the picture.
- A vector-graphics (SVG) rasterizer of our own: out of this plan, a possible phase 6.

## Phases

| Phase | Content | Status |
|---|---|---|
| 1 | `limits`, `color`, `geom`, `surface`, `blend`, minimal `canvas` with rectangles and lines, PNG codec, `diff`, benchmark, goldens | done in 0.1.0 |
| 2 | `path`, curve flattening, edge list, scan conversion with exact area coverage, non-zero and even-odd, stroking, rounded rectangles, ovals | planned |
| 3 | `paint` shaders and gradients, clip by path and mask, more blend modes, `image` with nearest and bilinear sampling, shadow by blur | planned |
| 4 | TrueType reader, glyph outlines, glyph cache with a byte budget, basic shaping, text measurement, optional baseline JPEG decode | planned |
| 5 | Yonder integration: display list to surface, repaint of a dirty region, a GTK window | planned |

## Planned modules

`path`, `stroke`, `edge`, `scan`, `gradient`, `clip`, `image`, `codec_jpeg`, `font`, `glyph`, `glyphcache`, `text`
join the modules that exist today. Their caps already have constants in `limits.yx`.

## Risks

The main one is the speed of pixel loops in a language without vector instructions and with checks always on.
Phase 1 measured it (see [Benchmarks](BENCHMARKS.md)): a fill of 1 Mpx costs a few milliseconds, so the budget of
the plan (under half a second for a megapixel, under 100 ms for a typical interface frame) is met with a wide margin
for rectangles. The paths and text of phases 2 and 4 are the loops to measure next.
