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

## Decisions of phase 2 (paths)

- **Path units.** Path points are 24.8 fixed point, like `geom.Point`; the canvas translation stays in whole pixels
  and is added after the path is transformed. Ready-made shapes come in two forms: pixel rectangles
  (`rect_path`, `oval_path`, `round_rect_path`) and 24.8 values (`*_fixed`).
- **The builder cannot fail in the middle.** `move_to`, `line_to` and the rest return nothing; the first problem
  (a segment before `move_to`, a cap passed) is remembered and `finish` returns it. Nothing is stored once a cap is
  hit, so a hostile loop of calls costs no memory beyond the cap.
- **Flattening.** The number of segments of a curve is `isqrt(bound / (4 * tolerance)) + 1` for a quadratic and
  `isqrt(3 * bound / (4 * tolerance)) + 1` for a cubic, where `bound` is the sum of the absolute second differences
  of the control points (a bound on the distance between the curve and its chord), capped at 1,024. The points are
  evaluated with exact integer Bernstein weights divided once by `n^2` or `n^3`, so the end points are exact and no
  intermediate product reaches 2^62 (coordinates are at most 2^30 and the weights add up to `n^3 <= 2^30`). The
  tolerance is an eighth of a pixel (32 units), tighter than the quarter pixel of the first plan because a facet of a
  quarter pixel is visible on a large circle once the edge is anti-aliased.
- **Scan conversion.** The accumulator method: each piece of an edge inside one pixel adds `dy * (512 - (p + q))` to
  its cell and `dy * (p + q)` to the next one (`dy` in 1/256 rows, `p` and `q` the entry and exit x in 1/256
  pixels), and the running sum of a row is the signed area of the shape in each pixel in units of 1/131072. It needs
  one `Int` per pixel column and one per edge, no sub-pixel samples, and gives identical bytes for identical edges.
  Edges are cut at row boundaries with the same rounded interpolation from their end points whichever row asks, so
  neighbouring rows meet exactly. The rounding is symmetric (halves away from zero), so mirrored shapes give
  mirrored pictures.
- **Limit of the method.** The coverage of a pixel is the *sum of signed areas* folded by the rule. It is exact
  wherever the contours do not cross inside the pixel (every simple polygon, every curve, every stroke of a path
  that does not self-intersect within a pixel). In a pixel that holds a crossing of contours of opposite winding
  the areas partly cancel, so the pixel is lighter than the true union. Overlaps of the same winding are clamped
  (non-zero) or folded (even-odd), which is exact except in a pixel where an edge of the overlap also passes. A test
  pins the exact cases and another documents the estimate. Supersampling would remove the cancellation at the price of
  speed; it is the alternative kept in reserve.
- **Fills blend once per pixel.** The row sums are cut into runs of equal coverage and each run is one
  `Surface.blend_cover` call; a full-coverage run is exactly `blend_rect`, so an aligned rectangle path equals
  `draw_rect` byte for byte. With source-over the source is scaled by the coverage; the other modes mix the blended and the
  old pixel by the coverage.
- **Strokes are polygons.** A contour becomes its left offset forward, the end cap, its right offset backward (the left
  offset of the reversed contour) and the start cap; a closed contour becomes two loops of opposite winding. Joins are
  made on the outer side; on the inner side the offsets are joined at their crossing, or through the vertex when the
  segments are too short to reach it. Inside a flattened curve a miter join stands in for a smooth join (and a
  round join stays round), so a curve has no facets. The polygon is filled non-zero. The width is applied after any
  transform, in device pixels.
- **Matrices.** `Path.transform` clamps every input to the coordinate range before the multiply (`Matrix.apply`), so
  there is no overflow even with 2^63-1 in every field. `geom.rotate` takes 16.16 degrees and uses a table of whole
  degrees with linear interpolation (error under 3 units of 1/65536; multiples of 90 degrees are exact).
- **Where the matrix is not applied.** `draw_rect` and `draw_line` keep their whole-pixel translation; a canvas
  matrix would change their pixel-exact definition. Paths take `Path.transform` first.
- **Dashes** are not in phase 2: they were in the coverage table of the plan but not in its list of work.

## Decisions of phase 3 (gradients, clips, images, shadows)

- **One blend path for every source.** `span.blend_span` blends one run of one row. With a flat color and no mask it
  calls `Surface.blend_cover` (which keeps the opaque and full-coverage shortcuts); with a shader or a clip mask it
  blends pixel by pixel with `Surface.blend_pixel`, which is `blend_cover` on one pixel and gives the same bytes (a
  test checks every mode and several coverages). So a gradient of two equal stops is byte-identical to a plain fill,
  edges included. The scan converter hands every run to `blend_span`; it no longer knows about colors.
- **Gradient table.** The stops become 256 premultiplied entries once, at construction; a pixel costs a position, a
  table index and four byte reads. Interpolation is between premultiplied stops, rounded to nearest, so fading to
  transparent never grays. Equal offsets make a hard edge. A stop list is checked before anything is stored: 1 to 64
  stops, offsets in 0..=65536 and not decreasing, channels in 0..=255.
- **Positions without overflow.** The geometry of a shader is clamped to 131,072 pixels. A linear position is
  `((p - p0) . d) / (d . d)` held with 32 fractional bits, computed by division with remainder in four 8-bit steps
  (the product of the two would not fit in 63 bits) once per run and then advanced by an exact step per pixel. A radial
  position is `isqrt(dx * dx + dy * dy) * 65536 / radius`. Pixel centres are sampled. Not provided: conic and
  two-point gradients, and a shader with its own matrix (transform the geometry instead).
- **Clip by path.** The clip is still a rectangle, now shrunk to the bounds of the path, plus a stack of coverage masks
  (one byte per pixel of the clip rectangle). A new mask is the new coverage times the mask in force, so masks
  intersect and only the last one is read. `save` records how many masks exist, `restore` drops the ones made since,
  and a clip made after the last `save` replaces the previous mask of its level instead of stacking, so a loop of
  clips holds one mask. A mask that turns out to be all 255 is stored as `full`, with no bytes. The total of the stored
  masks is capped (`MAX_CLIP_MASK_BYTES`, two masks of the largest surface) and checked, with the worst case for the
  new mask, before the buffer is reserved. A failed `clip_path` changes nothing.
- **Images.** The source is always a `Surface`. For each destination pixel the position of its centre in the source
  is `u0 + a * dx + c * dy` in 8.24 fixed point and advances by whole additions along a row, so there is no division
  in the loop and a 1:1 draw is exact (`u0` starts at half a texel). Nearest takes the texel the position falls in;
  bilinear weighs the four around `position - 1/2` with 256 levels per axis and clamps to the source rectangle. A
  matrix is inverted once in 8.24 fixed point; its terms are capped at 64.0, the inverse at 256.0, and an image sent
  beyond the coordinate range is refused. Only the pixels of the clipped bounding box are visited, so a huge image
  drawn small or a huge scale drawn through a small clip costs the destination. Not provided: mipmaps (a strong
  reduction with bilinear sampling aliases), anti-aliased edges of transformed images, tiling.
- **Blur and shadow.** Three box passes per axis with running sums (`O(1)` per pixel for any radius), integer rounding
  per pass; the radius is capped at 128 and the buffer at 4,194,304 pixels, margins of `3 * radius` included. The
  shadow is the coverage of the shape (the same scan as a clip), blurred, tinted and blended source-over under the
  clip rectangle and masks.
- **Deferred to phase 3b.** The baseline JPEG decoder (Huffman tables, inverse DCT, color conversion, the caps on
  dimensions and memory) and the extra blend modes. No Python imaging library is installed here to make test files, so
  the decoder needs its own fixtures and a second reader to compare with, which does not fit in this round.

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
| 2 | `path`, curve flattening, edge list, scan conversion with exact area coverage, non-zero and even-odd, stroking, rounded rectangles, ovals | done in the working tree (unreleased) |
| 3 | `paint` shaders and gradients, clip by path and mask, `image` with nearest and bilinear sampling, shadow by blur | done in the working tree (unreleased); more blend modes and JPEG decode move to 3b |
| 3b | baseline JPEG decoder with strict caps, the blend modes Yonder asks for | planned |
| 4 | TrueType reader, glyph outlines, glyph cache with a byte budget, basic shaping, text measurement | planned |
| 5 | Yonder integration: display list to surface, repaint of a dirty region, a GTK window | planned |

## Planned modules

`codec_jpeg`, `font`, `glyph`, `glyphcache`, `text`
join the modules that exist today (`path`, `edge`, `scan` and `stroke` arrived in phase 2; `gradient`, `mask`, `span`,
`image` and `shadow` in phase 3, where the clip lives in `canvas` and `mask`). Their caps already have constants in `limits.yx`.

## Risks

The main one is the speed of pixel loops in a language without vector instructions and with checks always on.
Phase 1 measured it (see [Benchmarks](BENCHMARKS.md)): a fill of 1 Mpx costs a few milliseconds, so the budget of
the plan (under half a second for a megapixel, under 100 ms for a typical interface frame) is met with a wide margin
for rectangles. The paths and text of phases 2 and 4 are the loops to measure next.
