# Security policy

## Reporting

Report suspected vulnerabilities privately using GitHub Security Advisories.
If private reporting is unavailable, contact a maintainer privately before publishing
details. Include the version, the input that triggers the problem and its impact.
[Report a vulnerability](https://github.com/yerux-lang/yolk/security/advisories/new)

## Threat model

The PNG and JPEG decoders and the inflater read bytes that an attacker may control. The caller of the drawing API may pass any
integers. The caller, the files it chooses to open and the machine are trusted.

- A malformed, truncated or oversized PNG is an `Err`, never a crash. The decoder checks the signature, every chunk
  length against the bytes left, every chunk CRC-32, the order of chunks, the header limits (sides, pixel count,
  bit depth) before any buffer is reserved, the zlib header and Adler-32, and that no byte follows the end chunk.
- A malformed, truncated or oversized JPEG is an `Err`, never a crash. The reader checks the signature, the length of
  every segment against the bytes left, every table when it is read (over-subscribed Huffman codes, ranges), the frame
  against its caps (sides and pixel count, components, sampling factors) and against the size of the file (a few bytes
  cannot claim a large image), every scan against the frame, restart markers in order, every coefficient index, and
  that a scan does not run out of data. Memory is reserved only after those checks and under hard caps for planes,
  coefficients and scans; every array access is bounds-checked, and the arithmetic of the transform cannot overflow
  because coefficients are clamped first.
- Decompression is bounded: the output may not exceed the size the header promises, so a small file cannot expand
  into a large buffer. The same cap protects `zlib.inflate_zlib` for any caller.
- Surface sizes, save depth, line width and coordinates are capped (see `limits.yx`); an argument above a cap is
  refused or clamped, and arithmetic on clamped values cannot overflow. Arithmetic is checked everywhere.
- Yolk never opens a file you did not name, reads no environment and uses no system fonts.
- Not covered: the time a large but valid image takes to decode (bounded by the caps, not by a deadline) and the
  memory of the process as a whole.
