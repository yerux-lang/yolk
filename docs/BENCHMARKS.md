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

## Against the budget of the plan

| Budget | Measured | Verdict |
|---|---|---|
| fill of 1 Mpx opaque under 0.5 s | about 5 ms per Mpx | met by two orders of magnitude |
| a typical interface frame (800 by 600) under 100 ms | one full-surface translucent fill costs 19 ms per 0.79 Mpx | rectangles are cheap; paths and text of phases 2 and 4 are the loops to measure next |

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
per-pixel edges; render glyphs once into masks and cache them. None of these is needed for phase 1.
