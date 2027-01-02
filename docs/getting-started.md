# Getting started

Yolk draws into a `Surface` and writes it as a PNG. Add the library to `yerux.toml`, run `yerux lock`, and import it.

```toml
[dependencies]
yolk = { git = "https://github.com/yerux-lang/yolk.git", tag = "v0.2.3" }
```

## A first picture

A canvas owns its surface; build the surface (which can fail, see [limits](../README.md#limits)), draw, and take it
back with `into_surface`.

<!-- examples/draw/src/main.yx -->
```yerux
fn scene() -> yolk.Surface {
  var c = yolk.canvas(yolk.new_surface(96, 64).unwrap())
  c.clear(yolk.hex(0xF4F1EA))
  c.draw_rect(yolk.rect(8, 8, 56, 40), yolk.paint(yolk.rgb(200, 60, 50)))
  c.draw_rect(yolk.rect(36, 24, 88, 56), yolk.paint(yolk.rgba(40, 110, 200, 160)))
  c.draw_line(4, 60, 92, 4, yolk.paint(yolk.black()).with_width(3))
  return c.into_surface()
}
```

The whole program is [examples/draw](../examples/draw/src/main.yx): `yerux run src/main.yx -- out.png` writes the
picture. Rectangles are half open (`right` and `bottom` are not drawn). Colors are straight alpha; the surface stores
them premultiplied.

## Paint

`yolk.paint(color)` makes a source-over paint one pixel wide. `with_width(n)` sets the pen of `draw_line`: every
pixel of the one-pixel line becomes an `n` by `n` square (top-left corner `n / 2` pixels up and left), and the union
is blended once per pixel, so translucent thick lines have no dark joints. `with_blend(mode)` picks another
`BlendMode`: `SrcOver`, `Src`, `Clear`, `DstIn`, `DstOut`.

## Paths, fills and strokes

Path coordinates are 24.8 fixed point: 256 units to a pixel, so `px * 256`. A `PathBuilder` collects the verbs;
`finish()` returns `Err` for a segment before `move_to` or a path over the caps. `fill_path` takes a rule
(`NonZero` or `EvenOdd`) and anti-aliases the edge; `stroke_path` takes a `Stroke` with a width, a join and a cap.

```yerux
import yolk
import yolk.path
import yolk.stroke

fn blob() -> yolk.Surface {
  var c = yolk.canvas(yolk.new_surface(96, 64).unwrap())
  c.clear(yolk.white())
  var b = path.builder()
  b.move_to(8 * 256, 40 * 256)
  b.quad_to(8 * 256, 4 * 256, 40 * 256, 8 * 256)
  b.cubic_to(76 * 256, 4 * 256, 90 * 256, 40 * 256, 52 * 256, 56 * 256)
  b.close()
  let shape = b.finish().unwrap()
  let _ = c.fill_path(shape, yolk.paint(yolk.rgb(40, 120, 190)), path.FillRule.NonZero)
  let pen = stroke.stroke(4).with_join(stroke.Join.Round).with_cap(stroke.Cap.Round)
  let _ = c.stroke_path(shape, yolk.paint(yolk.black()), pen)
  return c.into_surface()
}
```

`oval_path`, `round_rect_path` and `rect_path` make ready-made shapes from pixel rectangles (`fill_oval`,
`fill_circle` and `fill_round_rect` draw them directly). `Path.transform(matrix)` applies a `geom.Matrix` built from
`translate`, `scale`, `rotate` (16.16 degrees), `skew` and `concat`; stroke widths are in device pixels, so transform
first. Every call returns a `Result`: `Err` means the path or the width is over a cap and nothing was drawn.

## Text

Text needs a TrueType or OpenType font (`yolk.load_font(path)`; for a `.ttc` collection, `yolk.load_font_face`), a glyph
cache (`yolk.glyph_cache(max_bytes)`, which owns the memory the rasterized glyphs take and drops the least recently used
ones when it is full) and a style. `Canvas.draw_text` takes `x` as the anchor of the alignment and `y` as the baseline
of the first line; the paint gives the color or shader, the blend mode and the clip applies. Sizes are whole pixels,
text must be valid UTF-8, and lines break at `\n`.

```yerux
import yolk

fn label() -> yolk.Surface {
  let font = yolk.load_font("tests/fonts/sans-subset.ttf").unwrap()
  var cache = yolk.glyph_cache(4 * 1024 * 1024).unwrap()
  var c = yolk.canvas(yolk.new_surface(160, 40).unwrap())
  c.clear(yolk.white())
  let style = yolk.text_style(20).with_max_width(150).with_ellipsis(true)
  let _ = c.draw_text(font, cache, "Text in pure Yerux, shortened to fit", 6, 26, style, yolk.paint(yolk.black()))
  return c.into_surface()
}
```

`yolk.measure_text(font, text, style)` gives the width (24.8 fixed point), the height and the number of lines without
drawing; `text.layout` gives the position of every glyph. `with_align`, `with_line_height` and `with_kerning` change
the rest of the style. A glyph can also be used as a shape: `glyph.outline_path` returns a `Path` that
`Path.transform` can rotate or scale before `fill_path` or `stroke_path`.

## Clip, translate, save and restore

`translate(dx, dy)` moves the origin by whole pixels. `clip_rect(r)` narrows the clip to `r` in the translated
coordinates; the clip only shrinks until `restore`. `save()` returns `Err` after 64 nested saves; `restore()`
returns `false` when nothing was saved.

## Reading and writing PNG

`yolk.to_png(surface)` gives the bytes, `yolk.save_png(path, surface)` writes a file, `yolk.from_png(bytes)` and
`yolk.load_png(path)` read one. Decoding returns `Err` with a message for anything malformed. `codec_png.info(bytes)`
reads only the header, so you can look at the size of an untrusted file before decoding it.

A surface stores premultiplied pixels; a PNG stores straight alpha. Encoding and decoding again gives the same surface
exactly. Decoding a PNG and encoding it again can change the color of pixels whose alpha is very low, which is
inherent to premultiplication.

## Comparing pictures

`yolk.diff(a, b, tolerance)` compares two surfaces channel by channel and reports how many pixels differ, the largest
difference and the first different pixel. Tolerance 0 means identical.
