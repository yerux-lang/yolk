# Changelog

## Unreleased

Needs Yerux 3.2.7 or newer.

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
