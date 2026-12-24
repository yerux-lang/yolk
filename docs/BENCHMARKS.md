# Benchmarks

Measured on 2026-12-22 with Yerux 3.2.7 on a 12-thread AMD Ryzen 5 4600H laptop running Linux, one thread, native
backend, other work running on the machine. They say how Yolk compares with its own budget, not with another engine.

## Phase 1 spike: a 1024 by 768 surface

The program is `bench/src/main.yx`; it fills a surface, draws a scene, and encodes and decodes PNG files of three kinds
of image. Times are wall-clock milliseconds.

| Step | Time |
|---|---|
| allocate the surface (3 MiB, zeroed) | 13 ms |
| fill the whole surface, opaque (786,432 pixels) | 4 ms |
| fill the whole surface, translucent source-over | 19 ms |
| scene: 24 rectangles and 40 lines of width 3 | 24 ms |
| PNG encode, flat color (21 KB file) | 209 ms |
| PNG decode, flat color | 70 ms |
| PNG encode, scene (63 KB file) | 216 ms |
| PNG decode, scene | 66 ms |
| PNG encode, noise, nothing compressible (2.9 MB file) | 633 ms |
| PNG decode, noise | 287 ms |

```sh
cd bench && yerux lock && yerux build src/main.yx -o bench && ./bench
```

## Phase 2: paths and strokes on a 1024 by 768 surface

Same machine and build; two runs agreed to within 2 ms. The program is the same `bench/src/main.yx` (the first
block it prints).

| Step | Time |
|---|---|
| fill a circle of radius 380, opaque (about 454,000 pixels, 4 cubic curves) | 5 ms |
| fill a circle of radius 300, translucent source-over | 8 ms |
| 1,000 small paths (a quadratic curve and two lines, about 25 by 30 pixels each), one call each | 22 ms (22 microseconds per path) |
| one thick stroke: width 40, round joins and caps, two cubic curves and one quadratic | 6 ms |
| 200 long polylines of two segments, width 2 (each about 1,200 pixels long) | 101 ms (0.5 ms per polyline) |

Interior pixels of a large shape cost almost nothing: the scan keeps one coverage sum per pixel column, and every run
of pixels with the same coverage is blended with one call, so a fill costs in proportion to its edge length plus the
run blends, not to its area times a per-pixel division. The polylines are the slow case because each of them has a couple of
thousand anti-aliased pixels along a slanted border, where nearly every pixel is its own run.

## Phase 3: gradients, clips, images and shadows on a 1024 by 768 surface

Same machine and build; two runs agreed to within 5 ms except where noted. The program is the same `bench/src/main.yx`
(the first block it prints). "Gradient" has three stops, one of them translucent.

| Step | Time |
|---|---|
| full-screen linear gradient (786,432 pixels) | 42 ms |
| full-screen radial gradient | 51 ms |
| gradient fill of a circle of radius 380 (round edge, about 454,000 pixels) | 28 ms |
| 200 times: `save`, `clip_path` by a circle of 40 pixels, a gradient rectangle through it, `restore` | 26 ms (0.13 ms each) |
| 200 `clip_path` calls in a row (circles shrinking from 500 to 33 pixels) | 1,010 ms (5 ms each; one mask is kept) |
| full-screen gradient through the mask of a circle of radius 380 | 33 ms |
| full-screen translucent color through the same mask | 23 ms |
| image 256 by 256 scaled to the whole surface, nearest | 34 ms |
| the same, bilinear | 75 ms |
| image 256 by 256 rotated 30 degrees and enlarged 3 times, bilinear | 45 ms |
| image 1024 by 768 reduced to 512 by 384, bilinear | 19 ms |
| image 256 by 256 copied at scale one | 2 ms |
| shadow of a 300 by 200 rectangle, blur radius 8 | 11 ms |
| the same, blur radius 32 | 24 ms |
| blur of the whole surface, radius 4 (four channels, six passes each) | 540 ms |

What the numbers say:

- A shader costs a per-pixel position and four table reads instead of one color: a full-screen gradient takes about ten
  times a flat translucent fill (19 ms), and still a tenth of a second is far off. A radial gradient adds one integer
  square root per pixel.
- A clip by a small path is cheap because the mask covers only the bounds of the path. A clip by a big path pays for
  its whole area: building the coverage buffer and multiplying it by the previous mask costs about 5 ms for 786,000
  pixels. A loop of such clips does not accumulate memory (one mask per level of `save`).
- Drawing through a mask goes pixel by pixel, without the run shortcuts of a plain fill: a translucent full-surface
  fill through a circle mask takes 23 ms for about 454,000 pixels, against 19 ms for 786,000 pixels with no mask.
- Bilinear sampling costs about twice nearest sampling (16 byte reads per pixel plus four weights). Nothing here uses
  a mipmap, so strong reductions are not filtered beyond the four-texel kernel.
- The whole-surface blur is the slowest item: its cost is linear in the pixel count (about 0.7 microseconds per
  pixel and channel) and independent of the radius. A shadow of a typical control (a few thousand pixels with
  margins) takes a millisecond or two.

## Phase 4: text

Same machine and build; two runs agreed to within 1 ms. The program is the same `bench/src/main.yx` (the block that starts with `text,`; it reads the test font
`tests/fonts/sans-subset.ttf`, so run it from the `bench` directory). The paragraph is about 2,000 characters in 22 lines of
about 90, drawn at 16 pixels on an 900 by 400 surface; the title is 17 characters at 96 pixels. "Cold" is a new glyph
cache, "hot" the same call again on the same cache. Times are microseconds or milliseconds of one call.

| Step | Time |
|---|---|
| lay out the paragraph (2,037 characters, 2,016 glyphs, 22 lines), no drawing | 0.5 ms |
| draw the paragraph at 16 px, cache cold (1,617 glyphs reach the surface) | 11.4 ms |
| draw it again, cache hot | 10.4 ms |
| draw the title at 96 px, cache cold | 1.4 ms |
| draw it again, cache hot | 0.64 ms |
| 10,000 glyphs of a paragraph at 16 px on a tall surface, cache cold (61 distinct glyphs rasterized) | 52 ms |
| the same 10,000 glyphs, cache hot (8,008 reach the surface) | 51 ms |
| rasterize 10,000 distinct masks (every glyph at sizes 10 to 40 and all four quarters), no cache, 2.1 Mpixels of mask | 163 ms (16 microseconds each) |
| 10,000 `get` calls on the smallest cache (1 MiB) for sizes 40 to 109, 9,377 evictions | 395 ms (40 microseconds each, all misses) |

What the numbers say:

- A screen of body text (a paragraph of 2,000 characters) redraws in about ten milliseconds, a tenth of the budget of
  a frame, with or without the cache warm: at 16 pixels the cost is the blending of about 6 microseconds per glyph
  (a few dozen runs of a few pixels each), not the rasterization. The cache matters for large glyphs: the title takes
  half the time once its masks exist, and the miss path costs 16 microseconds per small glyph and 40 for a large one.
- The ten thousand glyphs drawn with a hot cache cost the same as with a cold one because a paragraph at one size only
  has 61 distinct glyph and quarter pairs: the cold cost is 61 rasterizations, under a millisecond. The row for
  rasterization with no cache and the row for the smallest cache are the worst cases: every glyph a miss.
- Layout (decoding, advances, kerning by binary search over the pairs) costs 0.25 microseconds per character.

## Phase 3b: JPEG decoding

Same machine and build. The program is the same `bench/src/main.yx` (the first lines it prints; run it from the `bench`
directory, which holds `data/photo_base.jpg` and `data/photo_prog.jpg`). Both are 1024 by 768 (0.79 Mpx) pictures with
smooth shading, texture and a little noise, written by another encoder at quality 85 (`tools/make_jpeg_fixtures.py`).
Each file is decoded five times; the best and the worst are shown. `decode` includes everything: header, tables,
entropy decoding, inverse DCT, upsampling, color conversion and the surface.

| File | Size | Best | Worst | Rate |
|---|---|---|---|---|
| baseline, 4:2:0 | 131,907 bytes | 64 ms | 69 ms | 12 Mpx/s |
| progressive, 4:4:4 (several scans with refinement) | 117,164 bytes | 87 ms | 92 ms | 9 Mpx/s |
| header only (`info`, including reading the file) | | 1 ms | | |

What the numbers say:

- A full-screen photograph (1 Mpx) loads in under 100 ms, which is within the 100 ms the plan allows for an interface frame, and a typical thumbnail or
  icon in a few milliseconds (a 320 by 180 file takes 5 ms, a 600 by 800 file 40 ms). Decoding happens when an asset is
  loaded, not when it is drawn.
- Progressive costs about a third more than baseline for the same picture: the coefficients are stored (two bytes each)
  and every scan walks the blocks again; a 4:4:4 file also carries three full-size planes against one and a half.
- The time is in the entropy decoder (one table lookup per code, two integer divisions to take bits out of the 56-bit
  accumulator) and the inverse DCT; the color conversion and upsampling take about a tenth.

## Against the budget of the plan

| Budget | Measured | Verdict |
|---|---|---|
| fill of 1 Mpx opaque under 0.5 s | about 5 ms per Mpx | met by two orders of magnitude |
| a typical interface frame (800 by 600) under 100 ms | one full-surface translucent fill costs 19 ms per 0.79 Mpx; 1,000 small paths cost 22 ms; a full-screen gradient 42 ms; an image drawn over the whole surface 34 to 75 ms | met for rectangles, paths, gradients, images and text (a 2,000-character paragraph costs about 10 ms) |

PNG encoding is the slowest step: about 210 ms for a 0.8 Mpx image that compresses well, 630 ms for noise. It happens
when a picture is saved, not when it is drawn, so it is not on the repaint path. Decoding takes under 100 ms for the
same images, which matters for loading assets.

## Phase 5: blend modes and dashes

Measured with `bench` (1024 by 768 surface, a Ryzen 5 4600H shared with other jobs, so absolute numbers are noisy; the two
runs agreed to the millisecond): a translucent full-surface rectangle 47 and 48 ms with source-over, 55 ms with
multiply and 37 ms with destination-over. A curve stroke of 3 px takes 1 ms plain and 1 ms dashed in a pattern of 8 and 6
pixels (522 edges against 222). The extended modes go through the general per-pixel path, which is a little slower than the
source-over shortcut for opaque colors; no claim is made about the speed of the first five modes against 0.1.0 beyond
what the table of the changelog says.

## What dominates

- The pixel loops are fast because the native backend turns `List<UInt8>` indexing into one bounds check and one
  store. Nothing here removes a check to gain speed.
- Encoding spends its time in the row filters (five candidates per row, each a pass over the row) and in the match
  search. If encoding ever sits on a hot path, the first change is to try fewer filters per row (the heuristic cost of
  a filter is already computed), then dynamic Huffman blocks to shrink the output.

## Plan B, if a later phase is too slow

The plan of the design document, kept here so it is not lost: cap the default surface size lower than the library
limit; repaint only the dirty region (Yonder already computes one); keep a coverage accumulator per row in place of
per-pixel edges; render glyphs once into masks and cache them (phase 4 does the last one). None of the others was needed.

## Blend modes: 0.1.0, 0.2.0 and after the fix

Measured on 2026-12-24 with Yerux 3.4.0 on the same 12-thread laptop, native backend, other work running on the
machine. The program is `bench/src/blend_fill.yx` (1024 by 768, `yerux build src/blend_fill.yx -o blend_fill` in
`bench/`); the three versions were built and run in turn, and each figure is the median of 9 runs, in milliseconds.

0.2.0 sent the five original modes through the routine of the twelve new ones, and filled up to 2.4 times slower
than 0.1.0. They have their own loops again, with the same pixels as 0.2.0.

| Case | 0.1.0 | 0.2.0 | fixed |
|---|---|---|---|
| rectangle, source-over, opaque | 3.88 | 4.08 | 3.95 |
| rectangle, source-over, translucent | 18.96 | 44.71 | 18.73 |
| rectangle, source | 3.88 | 4.20 | 4.00 |
| rectangle, clear | 3.88 | 4.08 | 3.94 |
| rectangle, destination-in | 20.57 | 46.33 | 19.51 |
| rectangle, destination-out | 22.17 | 47.22 | 21.11 |
| through a circle mask, source-over | 23.71 | 38.21 | 23.09 |
| through a circle mask, source | 21.86 | 35.47 | 21.60 |
| through a circle mask, destination-in | 24.33 | 39.14 | 24.86 |
| through a circle mask, destination-out | 25.15 | 40.61 | 25.47 |
| through a circle mask, clear | 22.00 | 36.41 | 22.09 |
| linear gradient, source-over | 42.35 | 68.20 | 42.74 |
| 150 thin triangles (mostly edge pixels), source-over | 67.10 | 77.71 | 64.81 |
| 150 thin triangles, source | 54.23 | 62.38 | 56.72 |
| 150 thin triangles, destination-out | 59.24 | 71.62 | 61.79 |

The last two stay 4 to 5% over 0.1.0; every other case is within 3% of it or faster. These loops are sensitive to
where the compiler places them: edits to a neighbouring function moved single cases by up to 45%, so measure again
after touching `surface.yx`.

