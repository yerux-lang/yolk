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
- **Deferred to phase 3b.** The JPEG decoder and the extra blend modes; see the decisions of phase 3b below.

## Decisions of phase 3b (JPEG)

- **What is read.** Huffman JPEG with 8-bit samples: baseline and extended sequential (SOF0, SOF1) and progressive
  (SOF2), with one or three components. Everything else (arithmetic coding, lossless, hierarchical, 12-bit, four
  components, DNL) is named in the error. Progressive was included because it is the same machinery plus the
  coefficient store, and because a second encoder (Qt's writer) produces progressive files with successive
  approximation, so the refinement scans are tested against real data and not only against a reading of the standard.
- **Decode pipeline.** Header segments are parsed and validated when they are read (lengths, ranges, over-subscribed
  Huffman codes, tables named by a scan must exist). A sequential scan decodes a block, dequantizes it and runs the
  inverse DCT straight into a plane of bytes padded to whole MCUs; a progressive scan accumulates 16-bit coefficients
  per block, and the planes are made at the end. Output is one pass per row: the three planes are brought to the size
  of the image and converted from YCbCr with the JFIF equations in 16-bit fixed point (or copied as RGB).
- **Bit reader.** The data is read most significant bit first into an `Int` accumulator of up to 56 bits, with `FF 00`
  unstuffed. A marker stops it; from there it supplies zero bits and counts them, and a block that consumed any of
  them is a "truncated JPEG" error. No byte is ever read past the segment, and a run of fill bytes is skipped. Codes up
  to 9 bits are found with one table lookup, longer ones by the canonical maximum-code comparison.
- **Inverse DCT.** The integer algorithm with 13-bit constants and two extra bits between the two passes, with the
  usual shortcut for columns and rows whose AC terms are zero (which gives the same bytes as the full computation).
  Division by a power of two of a possibly negative number is made on a number shifted into the positive range, so it
  is a floor without shift operators. Dequantized coefficients are clamped to 18 bits, so no sum of the transform can
  overflow for any input.
- **Upsampling.** A component at half width, half height or both is brought to full size with the triangle filter that
  decoders of this format conventionally use (nearer sample three times, farther once, fixed rounding, edges
  repeated), and any other ratio by replication. With this the output equals, byte for byte, the output of another
  decoder on all the test files; simple replication differed by up to 30 levels at color edges.
- **Color.** Three components are YCbCr unless an Adobe marker says transform 0 and no JFIF marker is present, or the
  components are named R, G, B. The alpha of the surface is 255. Gray files give equal channels. No color profile or
  EXIF orientation is applied; Yolk's surfaces are sRGB.
- **Caps and the order of the checks.** The header is checked first (sides, pixel count, components, sampling
  factors); then the size of a surface; then the size of the file against the blocks the header claims (every block
  costs the entropy coder at least a bit, two in a sequential scan), which turns a 60-byte file claiming 8192 by 4096
  pixels into an error before 100 MB of planes exist; then the byte size of the planes or the coefficients. Scans are
  capped at 256 so that a hostile file cannot repeat a scan of a large image without limit.
- **Strict about the data, lenient about the framing.** Junk between segments and bytes after the end marker are
  skipped (files in the wild have them); inside a scan nothing is forgiven: a missing, extra or misnumbered restart
  marker, an invalid code, a coefficient index past 63, a refinement symbol that does not exist or data that ends early
  is an error. A progressive file cut cleanly between scans decodes what is there; a cut inside a scan does not.
- **Test files.** There is no imaging library on the development machine, but Qt's JPEG writer and a pixbuf loader are,
  so the fixtures are written by Qt (baseline, progressive with refinement, gray, three qualities) and by a small
  baseline encoder in `tools/make_jpeg_fixtures.py` for what Qt cannot write (4:4:4, 4:2:2, 4:4:0, 4:1:1, odd sizes,
  restart intervals, one scan per component, 16-bit tables, RGB). The expected pixels come from the other decoder and
  are committed next to the files, so the tests need neither library.
- **Not done.** Decoding at a reduced size (scale 1/2, 1/4, 1/8), progressive display of partial data, CMYK and YCCK,
  arithmetic coding, JPEG writing.

## Decisions of phase 4 (fonts and text)

- **The test font.** `tests/fonts/sans-subset.ttf` is a subset of Liberation Sans Regular (version 2 as packaged by
  Debian), under the SIL Open Font License 1.1, whose text is in `tests/fonts/OFL.txt` with the origin and the list of
  changes. It was chosen because it was already on the machine, has metrics close to the sans-serif faces of most
  interfaces, ships pair kerning, and its license allows redistribution of a modified subset. The license requires that
  a modified version does not use the Reserved Font Name: the subset has no `name` table at all and the repository
  calls it "the test font". `tools/make_font_subset.py` (standard library only) makes it from the full file: ASCII,
  Latin-1 and nine punctuation marks (213 glyphs, 15,856 bytes), without hinting, names or OS/2 data, with glyph
  instructions stripped and `cmap`, `kern`, `hmtx`, `loca` and `glyf` rewritten. Fonts of the library's own tests
  (`tiny.ttf` and the `bad_*.ttf` series) are written by `tools/make_test_fonts.py` and have no license issue: every
  shape in them is a few lines of the script. The OFL applies to the font files only; Yolk stays MIT or Apache-2.0.
- **The reader is strict, and validates once.** `font.parse` checks the table directory (count, offsets and lengths
  against the file, no repeated name, a cap on each table), then every table it needs: `head` (magic, units per em
  16 to 16384, loca format), `maxp` (version 1.0, glyph count), `hhea` and `hmtx` (counts against lengths), `loca`
  (offsets that never decrease and never leave `glyf`, checked entry by entry), `cmap` (format 4 segments sorted,
  disjoint, ending at 0xFFFF, every glyph array read inside the table; format 12 groups sorted, disjoint, below
  U+10FFFF, capped in number) and `kern` (format 0 pairs sorted so a binary search is sound). Lookups afterwards read
  through helpers that bound-check again and answer 0 when out of range, so a bug in the validation cannot turn into a
  read outside the file. Not read, on purpose: the variations of a variable font, `GPOS`
  kerning, vertical metrics, color glyphs, and the instructions of a glyph (skipped, never run). Checksums are not
  verified. A `kern` table of an unknown version or kind means "no kerning", not an error.
- **PostScript outlines are a module of their own** (`cff.yx`). `parse` verifies the headers, the dictionaries, every
  INDEX and the FDSelect once; a charstring is interpreted when its glyph is asked for, with caps on subroutine depth,
  operands, stem hints, points and the total number of steps, which is what stops subroutines that call each other many
  times over. CFF2 `blend` keeps the default values, so a variable font is drawn at its default instance (the Noto CJK
  of Android has weight 400 there). The arithmetic operators of Type 2, the accented-character form of `endchar` and
  FontMatrix are not supported. Points are rounded to whole font units. The contours were compared with those of
  fontTools for every glyph of three Noto CJK collections and of the OpenType fonts of a Debian system.
- **Glyphs are checked when they are asked for.** `Font.outline` fails with a message for a glyph that runs past its
  length, has contour ends that do not increase, claims more than `MAX_GLYPH_POINTS` points (8,192, components
  included), has coordinates outside 16 bits, or has components nested deeper than `MAX_COMPOSITE_DEPTH` (6) or more
  than `MAX_COMPOSITE_PARTS` (128) of them in all. The depth cap is also what stops a glyph that contains itself or a
  cycle of two; the part cap stops the other bomb, a tree of composites with few levels and a high fan-out. A component
  placed by matching points (rare) is refused. Component offsets are not scaled by the component matrix; the 2.14
  matrix is applied with rounded integer division. Drawing skips a glyph that fails and draws the rest, because a
  broken glyph in a font must not blank a whole screen; the glyph calls themselves report the error.
- **From outline to pixels.** `glyph.outline_path` turns the quadratic contours into a `Path` at the pixel size (24.8,
  y flipped, the run of off-curve points implied by midpoints, a contour of only off-curve points starting at a
  midpoint) and `glyph.rasterize` fills it non-zero with the phase 2 scan converter into an 8-bit mask. There is no
  hinting: stems are not snapped, so small sizes look softer than in a hinted renderer, and the baseline is on a
  pixel boundary. The mask size is checked against `MAX_GLYPH_PIXELS` before any pixel is reserved; sizes are whole
  pixels from 1 to 512.
- **Quarter-pixel positions, whole-pixel baseline.** The pen position of a glyph is rounded to the nearest quarter of
  a pixel and the glyph is rasterized for that quarter (four masks at most per glyph and size). Advances are scaled
  and rounded to 1/256 pixel one by one, so the width of a line is exactly the sum of its advances plus kerning, and
  the text does not drift with the number of glyphs. Doubling the size doubles the measures exactly when the font's
  units per em divide evenly (the test font has 2,048, so 16 and 32 pixels agree exactly) and within one 1/256 pixel
  per glyph otherwise; vertical metrics are rounded to whole pixels, so they may differ by one pixel.
- **The cache.** An entry is keyed by the CRC-32 of the font file, the glyph, the size and the quarter. It is charged
  its mask plus a fixed 128 bytes of bookkeeping and the cap is a hard limit: before an insertion the least recently
  used entries (a list threaded through the slots, `O(1)`) are dropped until the new one fits. The smallest cache is
  `MIN_GLYPH_CACHE_BYTES` (1 MiB and change) so that the largest mask always fits alone; the largest is 16 MiB. The
  lookup is a table of 8,192 chains. `Canvas.draw_text` takes the cache as an argument, so one cache can serve many
  canvases and fonts and the caller decides its life.
- **Text layout is deliberately small.** One code point is one glyph; the font's `cmap` is the only shaping. Lines
  break at `\n`, `\r\n` or a lone `\r`; there is no wrapping, because paragraphs are the job of Yonder, which knows
  its own widths. Control characters take no room, a tab is four spaces, a missing glyph draws the font's glyph 0.
  UTF-8 is decoded strictly (no overlong forms, surrogates, values above U+10FFFF or stray bytes): invalid text is an
  error and nothing is drawn. A box width with an ellipsis shortens each line to fit: it drops glyphs and the spaces
  before the cut and appends U+2026, or three full stops when the font has no ellipsis, or just cuts when it has
  neither; a box too narrow for the ellipsis leaves the line empty.
- **Anchor and box.** Without a box, `x` is the anchor of the alignment (left edge, centre or right edge of each
  line). With a box (`with_max_width`) the line is aligned inside the interval `x` to `x + width`. `y` is the baseline
  of the first line; `text.font_metrics` gives the ascent to place a line by its top.
- **Paint.** Text blends exactly like a path fill: the paint's color or shader, its blend mode, the clip rectangle and
  the clip masks all apply, through the same `span.blend_span`; the mask coverage plays the part of the edge coverage.
  A shader's geometry is in canvas coordinates, as for paths. The paint width is ignored.
- **Not provided:** hinting, subpixel (LCD) rendering, rotated or scaled text drawn from the cache (outline a glyph
  with `glyph.outline_path` and use `Path.transform` and `fill_path` for that), bold or italic synthesis, fallback
  fonts, `GPOS` features, vertical text, emoji, wrapping.

## Open decisions

- Whether phase 5 includes mouse events in the window or only presents the picture.
- A vector-graphics (SVG) rasterizer of our own: out of this plan, a possible phase 6.

## Phases

| Phase | Content | Status |
|---|---|---|
| 1 | `limits`, `color`, `geom`, `surface`, `blend`, minimal `canvas` with rectangles and lines, PNG codec, `diff`, benchmark, goldens | done in 0.1.0 |
| 2 | `path`, curve flattening, edge list, scan conversion with exact area coverage, non-zero and even-odd, stroking, rounded rectangles, ovals | done in the working tree (unreleased) |
| 3 | `paint` shaders and gradients, clip by path and mask, `image` with nearest and bilinear sampling, shadow by blur | done in the working tree (unreleased); more blend modes and JPEG decode move to 3b |
| 3b | JPEG decoder (baseline and progressive) with strict caps; the blend modes Yonder asks for are still to come, none so far | JPEG done in the working tree (unreleased) |
| 4 | TrueType reader, glyph outlines, glyph cache with a byte budget, basic shaping, text measurement | done in the working tree (unreleased) |
| 5 | Yonder integration: display list to surface, repaint of a dirty region, a GTK window | planned |

## Planned modules

`codec_jpeg` (phase 3b) joins the modules that exist today (`path`, `edge`, `scan` and `stroke` arrived in phase 2; `gradient`,
`mask`, `span`, `image` and `shadow` in phase 3, where the clip lives in `canvas` and `mask`; `font`, `glyph`,
`glyphcache` and `text` in phase 4). The caps of the JPEG reader are in `limits.yx` too.

## Risks

The main one is the speed of pixel loops in a language without vector instructions and with checks always on.
Phase 1 measured it (see [Benchmarks](BENCHMARKS.md)): a fill of 1 Mpx costs a few milliseconds, so the budget of
the plan (under half a second for a megapixel, under 100 ms for a typical interface frame) is met with a wide margin
for rectangles. Phases 2 to 4 measured the paths, shaders and text: a 2,000-character paragraph costs about ten milliseconds.

## Decisions of 0.2.0 (more blend modes, dashes)

- The new blend modes are the ones that need only the source and destination colors and alphas, so they fit one
  function, `blend_channel_full`, which gives the alpha of the result when called with the alphas themselves. Overlay,
  the light modes, dodge, burn, difference and exclusion need a different alpha rule and stay out until something uses them.
- Channel rounding in the new modes can leave a color channel one above the alpha, so `surface` clamps it for them
  (and only for them: the first five modes are untouched, so no old golden changes).
- A dash is cut from the flattened contour, so a curve is dashed by arc length of its flattened form, to within the
  flattening tolerance. Each dash is an open contour: the stroker gives it caps, and a dash across a corner keeps its join.
- Every contour restarts the pattern at the phase. A closed contour is a contour that returns to its start, so a dash
  that spans the start is two pieces.
- The work is bounded before it is done: entries, dashes (visible pieces), steps along the pattern and points are all
  capped, so a tiny pattern on a huge path is an `Err`, not a hang.
