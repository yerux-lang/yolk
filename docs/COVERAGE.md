# Coverage against the reference engine

The reference is the mature native 2D engine this project is sized against; it was read, not copied. This page lists,
by area, what Yolk does (done), what it does in part (partial) and what it does not (absent), and says which absences
are choices. Measured on the tree of version 0.2.0. The shorter table in the [README](../README.md#coverage-against-the-reference-engine)
follows the plan in [Design](DESIGN.md#phases).

Legend: **done** works and is tested; **partial** works within the limits written beside it; **absent** not there.

| Area | Capability | State | Notes |
|---|---|---|---|
| Path rasterizer | Lines, quadratic and cubic curves, ovals, rounded rectangles | done | exact area coverage, one pass per row, no supersampling |
| | Non-zero and even-odd fills | done | |
| | Anti-aliasing | done | exact for each pixel in the scan; edges of transformed images are not anti-aliased (partial) |
| | Conic curves, arcs as a verb | absent | arcs are built from cubics by the ready-made shapes |
| | Path boolean operations, path measuring, hit testing | absent | by design |
| Strokes | Width from a fraction of a pixel to 1024, miter, bevel and round joins, miter limit | done | |
| | Butt, square and round caps, closed and open contours, dots | done | |
| | Dashes (pattern, phase, caps on each dash, joins across corners) | done | `Canvas.stroke_path_dashed`, new in 0.2.0; capped in entries, dashes and steps |
| | Dash across the start of a closed contour as one piece | partial | it is two pieces, each with its own caps |
| | Other path effects (corner rounding, discrete, trim) | absent | |
| Gradients | Linear and radial, up to 64 stops, clamp, repeat, mirror | done | premultiplied interpolation through a 256-entry table |
| | Conic (sweep) and two-point gradients | absent | |
| | Dithering | absent | |
| Blend modes | Source-over, source, clear, destination-in, destination-out | done | |
| | The rest of the Porter-Duff set (destination, destination-over, source-in, source-out, source-atop, destination-atop, xor) and plus | done | new in 0.2.0 |
| | Multiply, screen, darken, lighten | done | new in 0.2.0 |
| | Overlay, hard and soft light, dodge, burn, difference, exclusion, and the four non-separable modes (hue, saturation, color, luminosity) | absent | they need a different alpha rule; add on demand |
| Clip | Rectangle clip, anti-aliased path clip, intersections, save and restore | done | mask memory capped |
| | Clip by an arbitrary caller mask, difference clips | absent | |
| Transforms | Matrix on paths (translate, scale, rotate, skew, concat), on images | done | |
| | Matrix on the canvas (rectangles, lines, text use whole-pixel translation only) | partial | transform the path first |
| | Perspective | absent | by design |
| Text | TrueType and OpenType reading (cmap 4 and 12, simple and composite glyphs, CFF and CFF2, kern), outlines through the path rasterizer, glyph cache | done | no hinting |
| | Layout: strict UTF-8, line breaks, alignment, box width and ellipsis, quarter-pixel placement | done | |
| | Shaping | partial | one code point is one glyph, advances and pair kerning; no GPOS, ligatures, complex scripts or bidirectional text |
| | PostScript outlines, collections, variable fonts, color fonts, font fallback, wrapping | absent | |
| Images | Nearest and bilinear sampling, scaling, affine transforms, opacity, blend mode, clip | done | |
| | Mipmaps, cubic filters, anti-aliased edges of transformed images | absent | |
| | PNG decode (all color types and depths, not interlaced) and encode | done | interlaced decode is absent |
| | JPEG decode: baseline, extended sequential, progressive Huffman, 8-bit, gray and YCbCr | done | byte for byte equal to another decoder on every fixture |
| | JPEG: arithmetic coding, lossless, 12-bit, CMYK, EXIF orientation, color profiles | absent | refused with a message or skipped |
| | WebP, GIF, BMP, ICO, AVIF decode and encode, JPEG encode | absent | by design |
| Filters and shadows | Box-blur approximation of a Gaussian, blur of a surface, drop shadow of a shape or a rectangle | done | radius capped at 128 |
| | Other image filters (color matrices, morphology, lighting, displacement), blur as a layer filter | absent | |
| Surfaces | Premultiplied RGBA8, `clear`, per-pixel read and write | done | |
| | Other pixel formats (gray, 16-bit, float, wide gamut), color management | absent | by design: sRGB only |
| | Layers (`save_layer`), picture recording, PDF and SVG output | absent | the toolkit keeps its own display list |
| Back ends | GPU back ends, vector instructions, multithreading | absent | by design: one deterministic CPU path |

## Where the biggest remaining value is for a UI toolkit

1. Overlay and the other separable blend modes with their own alpha rule.
2. A layer (`save_layer`) so that a group can be blended or blurred as a whole.
3. Rendering speed of full-surface fills and gradients (see [Benchmarks](BENCHMARKS.md)).
4. Shaping beyond kerning.
