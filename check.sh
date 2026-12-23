#!/usr/bin/env bash
# Test the library, check the documentation and the golden images against a second decoder, and build the benchmark.
set -euo pipefail
cd "$(dirname "$0")"
want="${YERUX_VERSION:-3.2.7}"
[[ "$(yerux --version)" == "yerux $want" ]] || { echo "check.sh needs yerux $want, found: $(yerux --version)" >&2; exit 1; }
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
python3 -I tools/check_docs.py
python3 -I docs/check_snippets.py
# the public API is what docs/API.txt says (regenerate with `bash tools/api.sh > docs/API.txt`)
diff -u docs/API.txt <(bash tools/api.sh)
yerux lock --locked
yerux test src tests
# every golden is a PNG that Python's own zlib and a plain filter reader accept
python3 -I tools/png_check.py tests/golden/*.png > /dev/null
for manifest in examples/*/yerux.toml; do
  (
    cd "${manifest%/yerux.toml}"
    yerux lock --locked
    yerux test src tests
    yerux build src/main.yx -o "$temp/example"
    "$temp/example"
    "$temp/example" "$temp/example.png"
    python3 -I ../../tools/png_check.py "$temp/example.png"
  )
done
(cd bench && yerux lock --locked && yerux build src/main.yx -o "$temp/bench")
