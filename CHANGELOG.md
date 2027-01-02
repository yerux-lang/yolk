# Changelog

## 0.3.0

**Check code that builds a `font.Outline` before you update:** the struct has a new field, `cubic`, so a literal that
does not name it no longer compiles. That is why this is a minor release.

- OpenType fonts with PostScript outlines (`CFF ` and `CFF2` tables) are read, alone or as faces of a `.ttc`, so
  Noto CJK as Linux and Android ship it draws. Of a variable CFF2 font only the default instance is drawn.
- `font.Outline` has a new field, `cubic`: true when the off-curve points are the control points of cubic curves.
  Code that builds an `Outline` by hand has to name it.

## 0.2.3

- `Font.add_fallback(other)` draws with `other` the characters a font lacks: layout, measuring and drawing take them
  as any other, in the units and line metrics of the first font.
- `load_font_face(path, index)` and `parse_font_face` read a face of a TrueType collection (`.ttc`).
- A font table may be 32 MiB (`MAX_FONT_TABLE_BYTES`), for the glyphs of a large Chinese font.

## 0.2.2

- Performance: `draw_text` with one color, no clip mask and source-over blends the glyph masks straight into the
  surface: 36 lines of 100 characters at 14 px go from 17.6 to 5.8 ms. A new surface is filled with fewer loop steps
  (1280 by 720: about 10% less). The pixels are the same.

## 0.2.1

- Performance fix: 0.2.0 sent source-over, source, clear, destination-in and destination-out through the routine of the
  new blend modes, and they filled up to 2.4 times slower than in 0.1.0 (a translucent 1024 by 768 source-over
  rectangle went from 19 to 45 ms). They have their own loops again, with the same pixels as 0.2.0. Thin edges with
  `Src` and `DstOut` remain 4 to 5% slower than in 0.1.0 (see [BENCHMARKS.md](docs/BENCHMARKS.md)).

## 0.2.0

Needs Yerux 3.2.7 or newer (tested with 3.4.0).

- Blend modes: `Dst`, `DstOver`, `SrcIn`, `SrcOut`, `SrcAtop`, `DstAtop`, `Xor`, `Plus`, `Multiply`, `Screen`, `Darken` and
  `Lighten` join the first five. `blend.blend_channel_full` takes the destination alpha that these modes need
  (`blend_channel` still answers for the first five, with the same values as before) and `blend.is_extended` tells the
  new ones apart. Their color channels are held at or below the result alpha.
- Dashed strokes: `dash.dash` cuts flattened contours into the visible pieces of a pattern (24.8 lengths, any phase,
  an odd pattern is read twice), and `Canvas.stroke_path_dashed` strokes them with the caps and joins of the stroke.
  Capped by `limits.MAX_DASH_ENTRIES` (32), `MAX_DASH_PIECES` (100,000) and `MAX_DASH_STEPS` (1,000,000), and by the
  point cap of a flattened path.
- Tests: `tests/phase5.yx` (properties: a dashed butt line is the sum of aligned rectangles, phase and odd patterns, a
  long dash is the plain stroke, every mode keeps a valid premultiplied pixel), `tests/hostile6.yx` (bad patterns,
  too many dashes, extreme phases and coordinates, deterministic fuzzing of dashes and modes) and 7 new goldens
  (88 in all, `p5_*`).
- Output of every earlier golden is unchanged byte for byte.
- [docs/COVERAGE.md](docs/COVERAGE.md): the area-by-area coverage against the reference engine.
- Benchmark: see the phase 5 lines in [docs/BENCHMARKS.md](docs/BENCHMARKS.md).
- Not in this round: overlay and the other separable modes with their own alpha rule, layers, `GPOS`.

## Included in the 0.1.0 tag as released (phases 2 to 4 and 3b)

Needs Yerux 3.2.7 or newer.

Phase 3b of the plan: JPEG reading.

- `codec_jpeg`: `decode`, `info`, `load` and `JpegInfo`. Baseline, extended sequential and progressive Huffman JPEG with
  8-bit samples; gray and YCbCr (or RGB by the Adobe flag); any sampling factors from 1 to 4; restart intervals;
  8- and 16-bit quantization tables; integer inverse DCT; triangle-filter chroma upsampling for halved axes. Refused,
  with a message: arithmetic coding, lossless, hierarchical, 12-bit, CMYK and YCCK, DNL.
- Facade: `from_jpeg`, `load_jpeg`, `jpeg_info`, `from_image` and `load_image` (PNG or JPEG by content) and the type
  `JpegInfo`. The result is an ordinary `Surface`, so every image call draws it.
- `limits`: `MAX_JPEG_SIDE` (16,384), `MAX_JPEG_PIXELS` (64 Mpx), `MAX_JPEG_BYTES`, `MAX_JPEG_PLANE_BYTES`,
  `MAX_JPEG_COEFF_BYTES` and `MAX_JPEG_SCANS`. A decode is also bound by the caps of a surface, and a file too small for
  the blocks its header claims is refused before any plane is reserved.
- Tests: 21 JPEG fixtures from two other encoders with the pixels of another decoder (equal byte for byte), hostile
  cases for every cap, header field, table, scan and restart marker, every truncation of seven files, and
  deterministic fuzzing. `tools/make_jpeg_fixtures.py` makes the files and the two benchmark photographs in
  `bench/data`.
- Benchmark: a 1024 by 768 baseline 4:2:0 file decodes in 64 ms and a progressive 4:4:4 one in 87 ms.
- Output of phases 1 to 4 is unchanged.
- Not in this round: reduced-size decoding, CMYK, arithmetic coding, JPEG writing and the extra blend modes.

Phase 4 of the plan: text.

- `font`: a strict TrueType reader. `parse` and `load` check the directory and the tables head, maxp, hhea, hmtx, loca,
  cmap (formats 4 and 12) and kern (format 0) once, against the file and against caps; `Font` answers `glyph_index`,
  `advance`, `kerning`, `has_outline` and `outline` (simple and composite glyphs, with caps on points, nesting and
  components). PostScript outlines, collections, point-matched components and `GPOS` are not read.
- `glyph`: `outline_path` (quadratic contours to a `Path`), `rasterize` (a coverage mask by the scan converter of
  phase 2, no hinting), `scale_fixed` and `scale_signed`.
- `glyphcache`: `GlyphCache` with a hard byte cap, least-recently-used eviction and counters.
- `text`: `TextStyle` (size, alignment, box width, ellipsis, line height, kerning), `layout`, `measure`,
  `font_metrics` and `count_code_points`, with strict UTF-8, `\n`, `\r\n` and `\r` line breaks and a text cap.
- `Canvas.draw_text`: draws a text with the paint's color or shader, blend mode, clip and clip masks; glyphs are placed
  at quarter pixels on a pixel baseline. The facade gains `Font`, `GlyphCache`, `TextStyle`, `Align`, `Measure`,
  `load_font`, `parse_font`, `glyph_cache`, `text_style` and `measure_text`.
- `limits`: `MIN_GLYPH_CACHE_BYTES`, `GLYPH_ENTRY_OVERHEAD`, `MAX_FONT_TABLE_BYTES`, `MAX_FONT_TABLES`,
  `MAX_FONT_GLYPHS`, `MAX_GLYPH_POINTS`, `MAX_COMPOSITE_DEPTH`, `MAX_COMPOSITE_PARTS`, `MAX_CMAP_GROUPS`,
  `MAX_FONT_SIZE`, `MAX_TEXT_BYTES` and `MAX_TEXT_LINES` are new; `MAX_FONT_BYTES`, `MAX_GLYPH_PIXELS` and
  `MAX_GLYPH_CACHE_BYTES` are now in use.
- A test font: a subset of Liberation Sans Regular under the SIL Open Font License 1.1, with its license and origin in
  `tests/fonts/OFL.txt`; `tools/make_font_subset.py` and `tools/make_test_fonts.py` make the fonts of the tests.
- Output of phases 1 to 3 is unchanged: the 54 earlier goldens are byte for byte the same.
- Tests: 27 new goldens (81 in all), properties, a negative test for every cap and a broken font for every defect, and
  deterministic fuzzing of mutated fonts and random text.
- Benchmarks for phase 4 in [docs/BENCHMARKS.md](docs/BENCHMARKS.md).
- Not in this round: hinting, wrapping, `GPOS`, bidirectional or complex scripts, fallback fonts.

Phase 3 of the plan: gradients, clips by path, images and shadows. The baseline JPEG decoder moves to phase 3b.

- `gradient`: `Shader` (linear and radial), `Stop`, `Extend` (clamp, repeat, mirror), built by `linear` and `radial`;
  interpolation between premultiplied stops through a table of 256 colors; the stop list, the geometry and the radius
  are checked (`MAX_GRADIENT_STOPS` is now in use).
- `Paint`: a `shader` field, `shaded`, `Paint.with_shader`, `without_shader`, `has_shader`. A shaded paint works with
  every fill, stroke, rectangle, line and `clear`. Code that builds a `Paint` field by field must add `shader`.
- `Canvas.clip_path`: anti-aliased clip by a path, intersecting with the clip in force, undone by `restore`, with a
  budget of `MAX_CLIP_MASK_BYTES` for the masks; `Canvas.mask_memory`. Every drawing call honors the masks.
- `image`: `ImagePaint` (sampling, opacity, blend mode), `Sampling` (nearest, bilinear); `Canvas.draw_image`,
  `draw_image_rect`, `draw_image_part` and `draw_image_matrix` with bounded affine transforms
  (`MAX_TRANSFORM_TERM`).
- `shadow`: `blur`, `blur_plane` (three box passes per axis) and `shadow_plane`; `Canvas.draw_shadow` and
  `draw_shadow_rect`; `MAX_BLUR_RADIUS` and `MAX_BLUR_PIXELS`.
- `span`, `mask`: the single routine that blends a run of pixels with a color or a shader and a clip mask, and the
  mask type. `scan.fill` now takes the `Paint`, the translation and the masks instead of a color and a blend mode, and
  `scan.coverage_of` returns the coverage of a shape as bytes. `Surface.blend_pixel` blends one pixel exactly like
  `blend_cover`. These are public only for the modules of the library (listed in `tools/internal`).
- Output of phases 1 and 2 is unchanged: the 31 earlier goldens are byte for byte the same.
- Tests: 23 new goldens (54 in all), properties, a negative test for each new cap and fuzzing of random gradients,
  clips, images and shadows with coordinates up to the largest integer.
- Benchmarks for phase 3 in [docs/BENCHMARKS.md](docs/BENCHMARKS.md).
- Not in this round: the JPEG decoder (phase 3b, now done), conic gradients, mipmaps and the extra blend modes.

Phase 2 of the plan: anti-aliased paths and strokes.

- `path`: `Path`, `Verb`, `FillRule` and `PathBuilder` (`move_to`, `line_to`, `quad_to`, `cubic_to`, `close`,
  `finish`), checked against `MAX_PATH_VERBS` and `MAX_PATH_POINTS` before anything is stored; `check`; `flatten`
  with an integer flatness bound and `MAX_CURVE_SEGMENTS`; `Path.transform` and `Path.bounds`; `rect_path`,
  `oval_path`, `circle_path_fixed`, `round_rect_path` and their 24.8 forms.
- `edge` and `scan`: edge lists capped at `MAX_FLATTENED_EDGES` and a scan converter with exact area coverage per row
  in one pass, with the non-zero and even-odd rules.
- `stroke`: `Stroke` with miter, bevel and round joins, butt, square and round caps and a miter limit; outlines
  capped by `MAX_STROKE_WIDTH` and `MAX_STROKE_POINTS`.
- `Canvas`: `fill_path`, `stroke_path`, `fill_oval`, `fill_circle`, `fill_round_rect`, all clipped by the clip rectangle.
- `Surface.blend_cover`: blend with a coverage from 0 to 255.
- `geom`: `rotate`, `skew`, `div_round`, `clamp_fixed` (now public).
- `limits`: `MAX_CURVE_SEGMENTS`, `MAX_STROKE_WIDTH`, `MAX_STROKE_POINTS`; `MAX_PATH_VERBS`, `MAX_PATH_POINTS` and
  `MAX_FLATTENED_EDGES` are in use.
- Tests: 16 new goldens (31 in all), exact-coverage properties, a supersampling reference, a negative test for each
  new cap, and fuzzing of random paths. `tools/contact_sheet.py` lays goldens out for review.
- Benchmarks for paths in [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

## 0.1.0

First release: phase 1 of the plan in [docs/DESIGN.md](docs/DESIGN.md).

- `Surface`: premultiplied RGBA8, with the caps of `limits.yx` checked before memory is reserved.
- `color`: `Color`, premultiplication and the exact rounded division by 255.
- `geom`: whole-pixel rectangles, 24.8 points, 16.16 matrices, all clamped so that no argument overflows.
- `blend`: source-over, source, clear, destination-in and destination-out.
- `Canvas`: `save` and `restore` (depth capped), integer `translate`, `clip_rect`, `clear`, `draw_rect` and
  `draw_line` with a square pen of any width, blended once per pixel.
- `zlib`: deflate (hash chains, fixed Huffman code, stored fallback) and a strict inflate with an output cap.
- `codec_png`: encoder with adaptive row filters; decoder for every color type and bit depth except interlaced,
  with strict chunk, CRC, order and size validation.
- `diff`: pixel comparison with a tolerance and a first-difference report.
- Tests: 15 goldens at tolerance 0, round trips, fixtures from another encoder, a negative test per cap, a
  decompression bomb, deterministic fuzzing.
- Documentation: every public name documented; `docs/API.txt` checked by `check.sh`.
