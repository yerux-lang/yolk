# Yolk

**Documentation:** <https://yerux-lang.github.io/yolk/>

A 2D rasterizer for the CPU, written in pure Yerux: integer arithmetic only, no GPU, no vector instructions, no
system libraries. The same calls always produce the same bytes, so a drawing can be checked against a golden PNG
pixel for pixel. Yolk is the drawing engine planned for [Yonder](https://github.com/yerux-lang/yonder). Install
Yerux 3.2.7 or newer. New here? Read [Getting started](docs/getting-started.md); the design choices are in
[Design](docs/DESIGN.md).

[API](docs/API.txt) · [Stability](docs/STABILITY.md) · [Benchmarks](docs/BENCHMARKS.md) · [Testing](docs/testing.md) ·
[Coverage](docs/COVERAGE.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

Status: **0.2.3 (phases 1 to 4 and 3b, plus dashes and more blend modes; see the [changelog](CHANGELOG.md)).** Surfaces, colors,
rectangles, lines, clipping by rectangle and by path, PNG reading and writing, JPEG reading (baseline and progressive),
anti-aliased paths with curves, fills and strokes, linear and radial gradients, scaled and transformed images, soft
shadows and text in TrueType fonts work and are tested. The window of Yonder (phase 5) comes next (see the table below).

```toml
[dependencies]
yolk = { git = "https://github.com/yerux-lang/yolk.git", tag = "v0.2.3" }
```

```yerux
import yolk

fn main() {
  var c = yolk.canvas(yolk.new_surface(96, 64).unwrap())
  c.clear(yolk.hex(0xF4F1EA))
  c.draw_rect(yolk.rect(8, 8, 56, 40), yolk.paint(yolk.rgb(200, 60, 50)))
  c.draw_line(4, 60, 92, 4, yolk.paint(yolk.black()).with_width(3))
  let _ = c.fill_circle(72 * 256, 24 * 256, 14 * 256, yolk.paint(yolk.rgba(30, 140, 90, 200)))
  let _ = yolk.save_png("scene.png", c.into_surface())
}
```

Path coordinates are 24.8 fixed point (256 units to a pixel), so curves and edges can sit between pixels.

## What it does

- **Surface**: RGBA8, premultiplied by alpha, rows from the top, in a flat `List<UInt8>`. One pixel format and one
  blend path.
- **Canvas**: `save` and `restore`, whole-pixel `translate`, `clip_rect` and `clip_path`, `clear`, `draw_rect` and
  `draw_line` (any width), `fill_path`, `stroke_path`, `fill_oval`, `fill_circle`, `fill_round_rect`, the image
  calls and `draw_shadow`. A canvas owns its surface because a borrow cannot be stored in a struct; `into_surface`
  hands it back.
- **Paths**: `PathBuilder` (`move_to`, `line_to`, `quad_to`, `cubic_to`, `close`) in 24.8 fixed point, capped in verbs
  and points; ovals, circles, rectangles and rounded rectangles as ready-made paths; `Path.transform` with a 16.16
  `Matrix` (`translate`, `scale`, `rotate`, `skew`, `concat`).
- **Anti-aliased fills**: `Canvas.fill_path` with the non-zero or even-odd rule. Curves are flattened with an integer
  flatness bound (an eighth of a pixel); the scan converter gives each pixel the exact area of the shape inside it in
  one pass per row, with no supersampling. Shapes with a flat color fill, so each pixel is blended once.
- **Strokes**: `Canvas.stroke_path` with any width from a fraction of a pixel to 1024, miter, bevel and round joins
  (with a miter limit), butt, square and round caps, closed and open contours, and dots for zero-length contours.
- **Dashes**: `Canvas.stroke_path_dashed` cuts a path into the dashes of a pattern (24.8 lengths, any phase, an odd pattern
  is read twice); each dash gets the caps of the stroke and keeps its joins across corners. Patterns, dashes and steps are capped.
- **Gradients**: `linear_gradient` and `radial_gradient` with up to 64 color stops, clamp, repeat or mirror beyond the
  ends, colors interpolated premultiplied through a table of 256 entries. `shaded(shader)` (or `Paint.with_shader`)
  makes a paint that fills rectangles, lines, paths, strokes and ovals with it; the blend mode still applies.
- **Clip by path**: `Canvas.clip_path` narrows the clip to the inside of a path with an anti-aliased coverage mask;
  clips intersect, `save` and `restore` bring the earlier clip back, and the memory of the masks is capped.
- **Images**: `draw_image`, `draw_image_rect`, `draw_image_part` and `draw_image_matrix` draw a `Surface` with nearest
  or bilinear sampling, scaling, any bounded affine transform, opacity, a blend mode and the clip. Drawing at scale
  one is an exact copy.
- **Shadows and blur**: `draw_shadow` and `draw_shadow_rect` tint a blurred copy of a shape; `blur` blurs a surface.
  The blur is three box passes per axis (close to a Gaussian), with the radius and the pixel count capped.
- **Text**: `load_font` reads a TrueType or OpenType font strictly (head, maxp, hhea, hmtx, cmap formats 4 and 12, loca
  and glyf with simple and composite glyphs, or CFF and CFF2, and kern format 0), validating every offset and length and capping tables, glyphs, points
  and nesting. Glyph outlines become paths and are filled with the same exact-area scan as any shape (no hinting), into
  masks kept in a `GlyphCache` with a hard memory cap and least-recently-used eviction. `Canvas.draw_text` lays out a
  string (strict UTF-8, line breaks, kerning, left, centre or right alignment, a box width with an ellipsis), places
  glyphs at quarter-pixel positions on a pixel baseline and blends them with the paint: color or shader, blend mode,
  clip and clip masks. `measure_text` gives the size without drawing. A text of 2,000 characters takes about 10 ms.
- **JPEG**: `from_jpeg`, `load_jpeg` and `codec_jpeg.decode` read baseline, extended sequential and progressive Huffman
  JPEG into an opaque `Surface`, which every image call then draws. See [JPEG](#jpeg) for exactly what is covered.
- **Blending**: 17 modes (source-over, source, clear, destination, the in, out, atop and over pairs, xor, plus, multiply, screen, darken, lighten), with exact rounded division by 255.
  Blending is done directly on sRGB values; there is no color management.
- **Numbers**: `Int` throughout. Pixel coordinates are whole pixels; points use 24.8 fixed point and matrices use
  16.16 (`geom`). Every coordinate is clamped to plus or minus 4,194,304 pixels before arithmetic, so no call can
  overflow.
- **PNG**: an encoder (deflate with hash-chain matching and the fixed Huffman code, adaptive row filters) and a
  decoder for every color type and bit depth except interlaced images. Both use `zlib.yx`, an inflate and deflate
  written for Yolk.
- **Safety**: every input size is capped before memory is reserved (see [Limits](#limits)); arithmetic is always
  checked; hostile PNG files are refused, not crashed on.
- **Tests**: 31 golden images compared at tolerance 0, properties (an aligned rectangle path is exactly `draw_rect`,
  a circle is symmetric, the coverage of two halves adds up), a supersampling reference, PNG round trips, the files of
  another encoder, a negative test for every cap, a decompression bomb and deterministic fuzzing of PNG data, of
  random paths and of random gradients, clips, images and shadows with coordinates up to the largest integer. Phase 3
  adds 23 goldens (54 in all), properties (a gradient with two equal stops is flat, a clip by an aligned rectangle path
  is `clip_rect`, drawing an image at scale one is a copy, a quarter turn is an exact transposition) and a negative
  test for each new cap. Phase 4 adds 27 goldens of text (81 in all), properties (the width of a line is the sum of the
  advances, doubling the size doubles the measures, empty text draws nothing, cached and fresh glyphs draw the same
  pixels), a negative test for every cap and for 28 broken fonts, and deterministic fuzzing of mutated fonts and of
  random text. Phase 3b adds 21 JPEG files written by two other encoders, each decoded byte for byte like the pixels
  another decoder gave for it, about 70 hostile cases (every cap, every header field, tables, scans, restart markers,
  every truncation of five baseline and two progressive files) and deterministic fuzzing of mutated JPEG files.
  Phase 5 adds 7 goldens (88 in all, `p5_*`) of the extra blend modes and of dashed strokes, properties (known results
  of the extra modes, a dashed butt line is the sum of aligned rectangles, phase and odd patterns, a long dash is the
  plain stroke), negative tests for the dash caps and deterministic fuzzing of dashes and modes.

## JPEG

`codec_jpeg.decode` (facade: `from_jpeg`, `load_jpeg`, and `from_image` and `load_image`, which pick PNG or JPEG from the
first bytes) reads a JPEG file into an opaque RGBA `Surface`. `codec_jpeg.info` (`jpeg_info`) reads only the header.

| Feature | Read |
|---|---|
| Baseline sequential (SOF0) and extended sequential (SOF1), Huffman, 8-bit | yes |
| Progressive (SOF2): spectral selection and successive approximation, DC and AC refinement, end-of-band runs | yes |
| Components | 1 (gray), 3 (YCbCr; RGB when an Adobe marker says transform 0 without a JFIF marker, or the components are named R, G, B) |
| Sampling factors | any from 1 to 4 per axis (4:4:4, 4:2:2, 4:4:0, 4:2:0, 4:1:1 and odd ones); a MCU may hold up to 10 blocks |
| Chroma upsampling | the triangle filter for halved width and/or height (4:2:2, 4:4:0, 4:2:0), replication for any other ratio |
| Scans | interleaved and one per component, any number up to 256 |
| Restart intervals | yes, markers checked in order |
| Quantization tables | 8 and 16 bit, up to four, taken when a component's first scan starts |
| Huffman tables | up to four of each class, validated (over-subscribed codes refused) |
| Inverse DCT | integer, 13-bit constants, rounded; the same bytes on every machine |
| Arithmetic coding, lossless, hierarchical, 12-bit samples, CMYK and YCCK, DNL | no: refused with a message |
| EXIF orientation, color profiles, thumbnails, Exif and other APP segments | skipped, not applied |

On every fixture, and on nine real photographs checked while the decoder was written, the pixels equal, byte for byte, those of another decoder. A scan that
runs out of data, reads past a marker, uses a table that was never defined or breaks the frame is an error, not a
partial picture; a progressive file that ends cleanly between scans decodes the scans that are there.

Caps (all in [Limits](#limits), checked from the header, before memory is reserved): a side above 16,384 or more than
64 Mpx is refused by `info` and `decode`; `decode` also refuses what a surface cannot hold (8,192 per side, 32 Mpx),
and a file so small that it cannot hold the blocks its header claims (every block costs at least one bit), so a few
bytes cannot make Yolk reserve a large image. Sample planes are capped at 128 MiB, the coefficients of a progressive
file at 256 MiB, the file at 128 MiB, the scans at 256.

## Coverage against the reference engine

The reference is the mature, full-featured 2D engine this project is sized against. "Phase" is the roadmap of
[Design](docs/DESIGN.md#phases).

| Capability of the reference | Yolk | Phase |
|---|---|---|
| Premultiplied 8-bit RGBA surface | yes | 1 |
| Other pixel formats (gray, 16-bit, float, wide gamut) | no, by design | none |
| Canvas with save and restore, clip stack | yes, rectangle clip, clip by path and integer translation | 1, 3 |
| Scale, rotation and skew | yes, applied to paths with `Path.transform` (rectangles and lines use whole-pixel translation only) | 2 |
| Rectangles | yes | 1 |
| Lines of any width | yes, square pen | 1 |
| Paths: lines, quadratic and cubic curves | yes | 2 |
| Anti-aliased coverage, non-zero and even-odd fills | yes, exact area coverage (see the limits of the method in [Design](docs/DESIGN.md)) | 2 |
| Stroking with joins and caps | yes: miter, bevel, round; butt, square, round | 2 |
| Dashes and path effects | dashes yes (`Canvas.stroke_path_dashed`); other path effects no | 5 |
| Rounded rectangles, circles and ovals | yes | 2 |
| Clip by path or by mask | yes: anti-aliased path clips, intersected, capped in memory (an arbitrary mask given by the caller: no) | 3 |
| Blend modes | 17: all of Porter-Duff, plus, multiply, screen, darken, lighten; overlay, light, dodge, burn, difference and the non-separable modes: no | 1, 5 |
| Linear and radial gradients | yes, with repeat and mirror; conic and two-point gradients: no | 3 |
| Image drawing and sampling (nearest, bilinear) | yes, with affine transforms; no mipmaps or cubic filters, transformed edges are not anti-aliased | 3 |
| Blur and drop shadow | yes: three-pass box blur and a shadow helper | 3 |
| PNG decode and encode | yes | 1 |
| JPEG decode | yes: baseline, extended sequential and progressive Huffman, 8-bit, gray and YCbCr (or RGB by the Adobe flag), any sampling factors, restart intervals; not arithmetic coding, lossless, 12-bit, CMYK, EXIF orientation or color profiles (see [JPEG](#jpeg)) | 3b |
| WebP, GIF, BMP, ICO, AVIF, JPEG encode | no, by design | none |
| TrueType reading, glyph outlines, glyph cache | yes: strict reader (cmap 4 and 12, simple and composite glyphs, CFF and CFF2, kern), outlines through the path rasterizer, a cache with a hard byte cap and LRU eviction; collections by face, fallback fonts for the characters a font lacks; of a variable CFF2 font only the default instance | 4 |
| Text shaping | basic only: one code point is one glyph, advances and pair kerning (`kern`; no `GPOS`), strict UTF-8, line breaks, alignment, ellipsis | 4 |
| Hinting, complex scripts, bidirectional text | no, by design | none |
| Color management and ICC profiles | no, sRGB only | none |
| GPU backends, shader language | no, by design | none |
| Vector instructions and per-CPU variants | no, by design | none |
| PDF and SVG output, picture recording | no (Yonder keeps its display list) | none |
| Path boolean operations, perspective, animation | no, by design | none |

## API reference

The full list is [docs/API.txt](docs/API.txt); every public name has a doc comment (`tools/check_docs.py`). Names that
only the library's own modules use are left out of the list (see `tools/internal`). The facade `import yolk`
re-exports the common names; the modules hold the rest.

| Module | Holds |
|---|---|
| `yolk` | `new_surface`, `canvas`, `rgb`, `rgba`, `hex`, `rect`, `paint`, `stop`, `linear_gradient`, `radial_gradient`, `shaded`, `image_paint`, `blur`, `load_font`, `parse_font`, `glyph_cache`, `text_style`, `measure_text`, `to_png`, `from_png`, `save_png`, `load_png`, `from_jpeg`, `load_jpeg`, `jpeg_info`, `from_image`, `load_image`, `diff`, `version` |
| `limits` | the caps, as public constants |
| `color` | `Color`, `rgba`, `rgb`, `hex`, `premultiply`, `unpremultiply`, `div255` |
| `geom` | `Rect`, `Point`, `Matrix`, `rotate`, `skew`, fixed-point helpers, `clamp_coord`, `div_round` |
| `path` | `Path`, `PathBuilder`, `Verb`, `FillRule`, `flatten`, `check`, `rect_path`, `oval_path`, `circle_path_fixed`, `round_rect_path` |
| `stroke` | `Stroke`, `Join`, `Cap`, `stroke`, `outline` |
| `edge` | `EdgeList`, `edge_list`, `from_flat` |
| `scan` | `fill` |
| `gradient` | `Shader`, `Stop`, `Extend`, `stop`, `linear`, `radial` |
| `image` | `ImagePaint`, `Sampling`, `image_paint` |
| `shadow` | `blur`, `blur_plane` |
| `mask`, `span` | internal: the clip mask type and the routine that blends a run of pixels (not in API.txt) |
| `surface` | `Surface`, `surface`, `clear`, `pixel`, `stored`, `set_stored`, `blend_rect`, `blend_cover`, `blend_pixel` |
| `blend` | `BlendMode`, `blend_channel` |
| `paint` | `Paint`, `paint`, `shaded`, `with_blend`, `with_width`, `with_shader` |
| `canvas` | `Canvas`, `canvas`, and its drawing methods |
| `codec_png` | `encode`, `decode`, `info`, `save`, `load` |
| `codec_jpeg` | `decode`, `info`, `load`, `JpegInfo` |
| `zlib` | `deflate`, `inflate`, `deflate_zlib`, `inflate_zlib`, `adler32` |
| `diff` | `diff`, `DiffReport` |
| `font` | `Font`, `parse`, `load`, `Outline`; methods `glyph_index`, `advance`, `kerning`, `outline`, `has_outline`, metrics |
| `cff` | internal: CFF and CFF2 tables and their charstrings |
| `glyph` | `GlyphMask`, `rasterize`, `outline_path`, `scale_fixed`, `scale_signed` |
| `glyphcache` | `GlyphCache`, `glyph_cache`, `get`, `memory`, `stats`, `clear` |
| `text` | `TextStyle`, `style`, `Align`, `layout`, `measure`, `font_metrics`, `count_code_points` |

## Limits

All in `limits.yx`, all checked before memory is reserved.

| Constant | Value | Applies to |
|---|---|---|
| `MAX_SURFACE_SIDE` | 8192 | width or height of a surface |
| `MAX_SURFACE_PIXELS` | 33,554,432 | pixels of a surface (128 MiB) |
| `MAX_DECODED_PIXELS` | 33,554,432 | pixels a decoder accepts, read from the header |
| `MAX_PNG_BYTES` | 134,217,728 | size of a PNG file |
| `MAX_INFLATED_BYTES` | 268,443,648 | bytes a PNG may inflate to |
| `MAX_JPEG_SIDE` | 16,384 | width or height of a JPEG, read from its header |
| `MAX_JPEG_PIXELS` | 67,108,864 | pixels of a JPEG, read from its header (a surface is smaller: `decode` applies both) |
| `MAX_JPEG_BYTES` | 134,217,728 | size of a JPEG file |
| `MAX_JPEG_PLANE_BYTES` | 134,217,728 | bytes of sample planes of one decode, padded to whole blocks |
| `MAX_JPEG_COEFF_BYTES` | 268,435,456 | bytes of coefficients a progressive JPEG keeps |
| `MAX_JPEG_SCANS` | 256 | scans of one JPEG |
| `MAX_SAVE_DEPTH` | 64 | nested `save` calls |
| `MAX_LINE_WIDTH` | 1024 | pen width of `draw_line` |
| `MAX_COORD` | 4,194,304 | magnitude of any coordinate (values beyond are clamped) |
| `MAX_PATH_VERBS` | 100,000 | verbs of a path |
| `MAX_PATH_POINTS` | 400,000 | points of a path |
| `MAX_FLATTENED_EDGES` | 1,000,000 | line segments one fill or stroke may flatten to (closing edges included) |
| `MAX_CURVE_SEGMENTS` | 1,024 | segments of one curve |
| `MAX_STROKE_WIDTH` | 1,024 | width of a stroke, in pixels |
| `MAX_STROKE_POINTS` | 1,000,000 | points of a stroke outline, joins and caps included |
| `MAX_GRADIENT_STOPS` | 64 | color stops of one gradient |
| `MAX_CLIP_MASK_BYTES` | 67,108,864 | bytes of all the clip masks of a canvas together (two masks of the largest surface) |
| `MAX_TRANSFORM_TERM` | 4,194,304 | a term of an image transform (64.0 in 16.16); also refuses shrinking by more than 256 times |
| `MAX_BLUR_RADIUS` | 128 | radius of a blur, in pixels |
| `MAX_BLUR_PIXELS` | 4,194,304 | pixels of a blur or shadow buffer, margins included |
| `MAX_FONT_BYTES` | 33,554,432 | size of a font file |
| `MAX_FONT_TABLE_BYTES` | 16,777,216 | size of one table of a font |
| `MAX_FONT_TABLES` | 64 | tables in the directory of a font |
| `MAX_FONT_GLYPHS` | 65,535 | glyphs of a font |
| `MAX_GLYPH_POINTS` | 8,192 | points of one glyph, components included |
| `MAX_COMPOSITE_DEPTH` | 6 | nesting of composite glyphs |
| `MAX_COMPOSITE_PARTS` | 128 | components visited for one glyph |
| `MAX_CMAP_GROUPS` | 65,536 | groups of a format 12 character map |
| `MAX_FONT_SIZE` | 512 | pixels per em |
| `MAX_GLYPH_PIXELS` | 1,048,576 | pixels of one glyph mask |
| `MIN_GLYPH_CACHE_BYTES`, `MAX_GLYPH_CACHE_BYTES` | 1,052,672 and 16,777,216 | bytes a glyph cache may be made to hold |
| `MAX_TEXT_BYTES` | 1,048,576 | bytes of one text |
| `MAX_TEXT_LINES` | 16,384 | lines of one text |
| `MAX_DASH_ENTRIES` | 32 | entries of a dash pattern |
| `MAX_DASH_PIECES` | 100,000 | dashes of one dashed stroke |
| `MAX_DASH_STEPS` | 1,000,000 | steps along a dash pattern in one dashed stroke |

The inflated size of a PNG must equal what its header promises, so a decompression bomb stops at that size.
A path, a font or a text that goes over a cap is refused with an `Err` before the memory for it is reserved; coordinates are clamped, not refused.

## Performance

A 1024 by 768 surface on one core of a Ryzen 5 4600H: fill 4 ms, a filled circle of radius 380 5 ms, 1,000 small
paths 22 ms, a thick curved stroke 6 ms, a full-screen three-stop gradient 43 ms (radial 52 ms), 200 small clips by
path with a gradient fill each 26 ms, a 256 by 256 image scaled to the whole surface 34 ms (bilinear 75 ms), PNG
encode 210 ms, decode 70 ms, JPEG decode 64 ms (baseline 4:2:0) and 87 ms (progressive 4:4:4), a paragraph of 2,000 characters 10 ms (a 96 pixel title 1.4 ms cold). Details and the plan if a later phase is too
slow: [Benchmarks](docs/BENCHMARKS.md).

## Developing

`bash check.sh` runs everything: the documentation checks, the API listing, the tests, the golden images against a
second decoder, the example and the benchmark build. See [Testing](docs/testing.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

The test fonts in `tests/fonts` include subsets of Liberation Sans and Noto Sans CJK, under the SIL Open Font License 1.1 (see
[tests/fonts/OFL.txt](tests/fonts/OFL.txt)); they are test data and not part of the library.

Licensed under either of MIT ([LICENSE-MIT](LICENSE-MIT)) or Apache-2.0 ([LICENSE-APACHE](LICENSE-APACHE)), at your
option.
