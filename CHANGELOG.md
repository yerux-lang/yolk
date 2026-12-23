# Changelog

## Unreleased

Needs Yerux 3.2.7 or newer.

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
