# Yolk

**Documentation:** <https://yerux-lang.github.io/yolk/>

A 2D rasterizer for the CPU, written in pure Yerux: integer arithmetic only, no GPU, no vector instructions, no
system libraries. The same calls always produce the same bytes, so a drawing can be checked against a golden PNG
pixel for pixel. Yolk is the drawing engine planned for [Yonder](https://github.com/yerux-lang/yonder). Install
Yerux 3.2.7 or newer. New here? Read [Getting started](docs/getting-started.md); the design choices are in
[Design](docs/DESIGN.md).

[API](docs/API.txt) · [Stability](docs/STABILITY.md) · [Benchmarks](docs/BENCHMARKS.md) · [Testing](docs/testing.md) ·
[Security](SECURITY.md) · [Changelog](CHANGELOG.md)

Status: **0.1.0, phase 1 of 5.** Surfaces, colors, rectangles, lines, clipping and PNG reading and writing work and
are tested. Paths, curves, gradients, images and text come in the next phases (see the table below).

```toml
[dependencies]
yolk = { git = "https://github.com/yerux-lang/yolk.git", tag = "v0.1.0" }
```

```yerux
import yolk

fn main() {
  var c = yolk.canvas(yolk.new_surface(96, 64).unwrap())
  c.clear(yolk.hex(0xF4F1EA))
  c.draw_rect(yolk.rect(8, 8, 56, 40), yolk.paint(yolk.rgb(200, 60, 50)))
  c.draw_line(4, 60, 92, 4, yolk.paint(yolk.black()).with_width(3))
  let _ = yolk.save_png("scene.png", c.into_surface())
}
```

## What it does

- **Surface**: RGBA8, premultiplied by alpha, rows from the top, in a flat `List<UInt8>`. One pixel format and one
  blend path.
- **Canvas**: `save` and `restore`, whole-pixel `translate`, rectangular `clip_rect`, `clear`, `draw_rect` and
  `draw_line` (any width). A canvas owns its surface because a borrow cannot be stored in a struct;
  `into_surface` hands it back.
- **Blending**: source-over, source, clear, destination-in and destination-out, with exact rounded division by 255.
  Blending is done directly on sRGB values; there is no color management.
- **Numbers**: `Int` throughout. Pixel coordinates are whole pixels; points use 24.8 fixed point and matrices use
  16.16 (`geom`). Every coordinate is clamped to plus or minus 4,194,304 pixels before arithmetic, so no call can
  overflow.
- **PNG**: an encoder (deflate with hash-chain matching and the fixed Huffman code, adaptive row filters) and a
  decoder for every color type and bit depth except interlaced images. Both use `zlib.yx`, an inflate and deflate
  written for Yolk.
- **Safety**: every input size is capped before memory is reserved (see [Limits](#limits)); arithmetic is always
  checked; hostile PNG files are refused, not crashed on.
- **Tests**: 15 golden images compared at tolerance 0, PNG round trips, the files of another encoder, a negative test
  for every cap, a decompression bomb and deterministic fuzzing.

## Coverage against the reference engine

The reference is the mature, full-featured 2D engine this project is sized against. "Phase" is the roadmap of
[Design](docs/DESIGN.md#phases).

| Capability of the reference | Yolk | Phase |
|---|---|---|
| Premultiplied 8-bit RGBA surface | yes | 1 |
| Other pixel formats (gray, 16-bit, float, wide gamut) | no, by design | none |
| Canvas with save and restore, clip stack | yes, rectangle clip and integer translation | 1 |
| Scale, rotation and skew on the canvas | `geom.Matrix` exists; not wired to the canvas | 2 |
| Rectangles | yes | 1 |
| Lines of any width | yes, square pen | 1 |
| Paths: lines, quadratic and cubic curves | no | 2 |
| Anti-aliased coverage, non-zero and even-odd fills | no | 2 |
| Stroking with joins, caps and dashes | no | 2 |
| Rounded rectangles and ovals | no | 2 |
| Clip by path or by mask | no | 3 |
| Blend modes | 5 of the Porter-Duff set | 1, rest in 3 |
| Linear and radial gradients | no | 3 |
| Image drawing and sampling (nearest, bilinear) | no | 3 |
| Blur and drop shadow | no | 3 |
| PNG decode and encode | yes | 1 |
| JPEG decode | no | 4, optional |
| WebP, GIF, BMP, ICO, AVIF, JPEG encode | no, by design | none |
| TrueType reading, glyph outlines, glyph cache | no | 4 |
| Text shaping | basic only (advance and simple kerning) | 4 |
| Hinting, complex scripts, bidirectional text | no, by design | none |
| Color management and ICC profiles | no, sRGB only | none |
| GPU backends, shader language | no, by design | none |
| Vector instructions and per-CPU variants | no, by design | none |
| PDF and SVG output, picture recording | no (Yonder keeps its display list) | none |
| Path boolean operations, perspective, animation | no, by design | none |

## API reference

The full list is [docs/API.txt](docs/API.txt); every public name has a doc comment (`yerux doc src`). The facade
`import yolk` re-exports the common names; the modules hold the rest.

| Module | Holds |
|---|---|
| `yolk` | `new_surface`, `canvas`, `rgb`, `rgba`, `hex`, `rect`, `paint`, `to_png`, `from_png`, `save_png`, `load_png`, `diff`, `version` |
| `limits` | the caps, as public constants |
| `color` | `Color`, `rgba`, `rgb`, `hex`, `premultiply`, `unpremultiply`, `div255` |
| `geom` | `Rect`, `Point`, `Matrix`, fixed-point helpers, `clamp_coord` |
| `surface` | `Surface`, `surface`, `clear`, `pixel`, `stored`, `set_stored`, `blend_rect` |
| `blend` | `BlendMode`, `blend_channel` |
| `paint` | `Paint`, `paint`, `with_blend`, `with_width` |
| `canvas` | `Canvas`, `canvas`, and its drawing methods |
| `codec_png` | `encode`, `decode`, `info`, `save`, `load` |
| `zlib` | `deflate`, `inflate`, `deflate_zlib`, `inflate_zlib`, `adler32` |
| `diff` | `diff`, `DiffReport` |

## Limits

All in `limits.yx`, all checked before memory is reserved.

| Constant | Value | Applies to |
|---|---|---|
| `MAX_SURFACE_SIDE` | 8192 | width or height of a surface |
| `MAX_SURFACE_PIXELS` | 33,554,432 | pixels of a surface (128 MiB) |
| `MAX_DECODED_PIXELS` | 33,554,432 | pixels a decoder accepts, read from the header |
| `MAX_PNG_BYTES` | 134,217,728 | size of a PNG file |
| `MAX_INFLATED_BYTES` | 268,443,648 | bytes a PNG may inflate to |
| `MAX_SAVE_DEPTH` | 64 | nested `save` calls |
| `MAX_LINE_WIDTH` | 1024 | pen width of `draw_line` |
| `MAX_COORD` | 4,194,304 | magnitude of any coordinate (values beyond are clamped) |

The inflated size of a PNG must equal what its header promises, so a decompression bomb stops at that size.
Constants for later phases (`MAX_PATH_VERBS`, `MAX_GLYPH_PIXELS`, ...) are already defined and not yet used.

## Performance

A 1024 by 768 surface on one core of a Ryzen 5 4600H: fill 4 ms, PNG encode 210 ms, decode 70 ms. Details and
the plan if a later phase is too slow: [Benchmarks](docs/BENCHMARKS.md).

## Developing

`bash check.sh` runs everything: the documentation checks, the API listing, the tests, the golden images against a
second decoder, the example and the benchmark build. See [Testing](docs/testing.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

Licensed under either of MIT ([LICENSE-MIT](LICENSE-MIT)) or Apache-2.0 ([LICENSE-APACHE](LICENSE-APACHE)), at your
option.
