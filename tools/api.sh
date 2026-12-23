#!/usr/bin/env bash
# The public surface of the library, one line each, from src/. docs/API.txt is its committed copy: `check.sh`
# compares them, so a change of API shows in the diff of the commit that makes it. Names listed in tools/internal
# are public only because the modules of the library need them from each other.
set -euo pipefail
root="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
internal="$(cd "$(dirname "$0")" && pwd)/internal"
for file in "$root"/src/*.yx; do
  module="$(basename "$file" .yx)"
  :
  awk -v module="$module" '
    function sig(line) { sub(/^[ \t]+/, "", line); sub(/ [{].*$/, "", line); return line }
    function typename(line) { sub(/^pub (struct|enum|trait) /, "", line); sub(/[ <{(:].*/, "", line); return line }
    block != "" {
      if ($0 ~ /^}/) { block = ""; next }
      if (block == "enum" && $0 ~ /^  [A-Z]/) { v = $0; sub(/^  /, "", v); sub(/,[ \t]*(\/\/.*)?$/, "", v); print module ": " owner "." v }
      if (block == "trait" && $0 ~ /^  fn /) print module ": " owner "." sig($0)
      if (block == "impl" && $0 ~ /^  fn /) print module ": " owner "." sig($0)
      next
    }
    /^pub fn / || /^pub shared fn / { line = $0; sub(/^pub /, "", line); print module ": " sig(line); next }
    /^pub const / { line = $0; sub(/^pub /, "", line); sub(/ *=.*/, "", line); print module ": " line; next }
    /^pub struct / { owner = typename($0); print module ": struct " owner; if ($0 !~ /}[ \t]*$/ && $0 ~ /{[ \t]*$/) { block = "fields" }; next }
    /^pub enum / { owner = typename($0); print module ": enum " owner; if ($0 ~ /{[ \t]*$/) block = "enum"; else { v = $0; sub(/^[^{]*{ */, "", v); sub(/ *}.*/, "", v); print module ": " owner " = " v }; next }
    /^pub trait / { owner = typename($0); print module ": trait " owner; if ($0 ~ /{[ \t]*$/) block = "trait"; next }
    /^impl/ && !/ for / { owner = $0; sub(/^impl *(<[^>]*>)? */, "", owner); sub(/[ <{].*/, "", owner); if ($0 ~ /{[ \t]*$/) block = "impl"; next }
  ' "$file"
done | { if [[ -f "$internal" ]]; then grep -v -E -f <(grep -v '^#' "$internal") ; else cat; fi; } | LC_ALL=C sort
