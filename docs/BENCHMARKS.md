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

## Against the budget of the plan

| Budget | Measured | Verdict |
|---|---|---|
| fill of 1 Mpx opaque under 0.5 s | about 5 ms per Mpx | met by two orders of magnitude |
| a typical interface frame (800 by 600) under 100 ms | one full-surface translucent fill costs 19 ms per 0.79 Mpx; 1,000 small paths cost 22 ms; a full-screen gradient 42 ms; an image drawn over the whole surface 34 to 75 ms | met for rectangles, paths, gradients and images; text (phase 4) is the loop left to measure |

PNG encoding is the slowest step: about 210 ms for a 0.8 Mpx image that compresses well, 630 ms for noise. It happens
when a picture is saved, not when it is drawn, so it is not on the repaint path. Decoding takes under 100 ms for the
same images, which matters for loading assets.

## What dominates

- The pixel loops are fast because the native backend turns `List<UInt8>` indexing into one bounds check and one
  store. Nothing here removes a check to gain speed.
- Encoding spends its time in the row filters (five candidates per row, each a pass over the row) and in the match
  search. If encoding ever sits on a hot path, the first change is to try fewer filters per row (the heuristic cost of
  a filter is already computed), then dynamic Huffman blocks to shrink the output.

## Plan B, if a later phase is too slow

The plan of the design document, kept here so it is not lost: cap the default surface size lower than the library
limit; repaint only the dirty region (Yonder already computes one); keep a coverage accumulator per row in place of
per-pixel edges; render glyphs once into masks and cache them. None of these was needed for phases 1 to 3.
