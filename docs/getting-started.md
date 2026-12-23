# Getting started

Yolk draws into a `Surface` and writes it as a PNG. Add the library to `yerux.toml`, run `yerux lock`, and import it.

```toml
[dependencies]
yolk = { git = "https://github.com/yerux-lang/yolk.git", tag = "v0.1.0" }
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
