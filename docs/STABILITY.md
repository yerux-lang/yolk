# API stability

Yolk is at 0.x: the API may change between minor versions, and each change is listed in the
[changelog](../CHANGELOG.md). From 1.0.0 it follows [semantic versioning](https://semver.org/).

## What a release promises today

- Every line of [API.txt](API.txt) is the public surface. `check.sh` regenerates it from the sources
  (`tools/api.sh`) and fails when they differ, so a change of API shows in the diff of the commit that makes it.
- The behavior the README and these docs describe, in particular that output is deterministic: the same calls on the
  same version give the same bytes. A release that changes any pixel of any golden image says so in the changelog.
- The caps in `limits.yx` only grow in a minor release, never shrink, except to fix a security problem.

## What is not promised

- The names listed in `tools/internal`: public only because the library's modules need them.
- The exact bytes of a PNG file the encoder writes (a better compressor changes them; the pixels never change).
- The text of error messages.
- The exact pixels of text: a change in how a glyph outline is scaled or positioned moves partly covered pixels (the
  goldens change and the changelog says so).
- The flattening tolerance and the exact pixels of curved edges: a better flattener or a change of the method for
  crossing contours may move partly covered pixels (the goldens change and the changelog says so).

## Yerux

Yolk is tested with Yerux 3.2.7 (`check.sh` refuses another version unless `YERUX_VERSION` says so).
