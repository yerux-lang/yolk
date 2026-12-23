# Security policy

## Reporting

Report suspected vulnerabilities privately using GitHub Security Advisories.
If private reporting is unavailable, contact a maintainer privately before publishing
details. Include the version, the input that triggers the problem and its impact.
[Report a vulnerability](https://github.com/yerux-lang/yolk/security/advisories/new)

## Threat model

The PNG decoder and the inflater read bytes that an attacker may control. The caller of the drawing API may pass any
integers. The caller, the files it chooses to open and the machine are trusted.

- A malformed, truncated or oversized PNG is an `Err`, never a crash. The decoder checks the signature, every chunk
  length against the bytes left, every chunk CRC-32, the order of chunks, the header limits (sides, pixel count,
  bit depth) before any buffer is reserved, the zlib header and Adler-32, and that no byte follows the end chunk.
- Decompression is bounded: the output may not exceed the size the header promises, so a small file cannot expand
  into a large buffer. The same cap protects `zlib.inflate_zlib` for any caller.
- Surface sizes, save depth, line width and coordinates are capped (see `limits.yx`); an argument above a cap is
  refused or clamped, and arithmetic on clamped values cannot overflow. Arithmetic is checked everywhere.
- Yolk never opens a file you did not name, reads no environment and uses no system fonts.
- Not covered: the time a large but valid image takes to decode (bounded by the caps, not by a deadline) and the
  memory of the process as a whole.
