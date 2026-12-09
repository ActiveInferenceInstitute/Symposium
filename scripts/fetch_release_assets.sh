#!/usr/bin/env bash
# fetch_release_assets.sh — download the large generated and retrieved files listed in
# release-manifest.tsv from the `large-files-2026-12` GitHub release to their original paths
# (gitignored on main), checking each SHA-256.
#   scripts/fetch_release_assets.sh            all files (about 221 MB)
#   scripts/fetch_release_assets.sh <pattern>  only paths matching a grep -E pattern, e.g. outputs/visualizations
set -euo pipefail
cd "$(dirname "$0")/.."
base=https://github.com/ActiveInferenceInstitute/Symposium/releases/download/large-files-2026-12
tail -n +2 release-manifest.tsv | grep -E -- "${1:-.}" | while IFS=$'\t' read -r asset bytes sha path; do
  if [ -f "$path" ] && echo "$sha  $path" | sha256sum -c --status; then continue; fi
  mkdir -p "$(dirname "$path")"
  curl -fsSL --retry 3 -o "$path.part" "$base/$asset"
  echo "$sha  $path.part" | sha256sum -c --status || { echo "checksum mismatch: $asset" >&2; rm -f "$path.part"; exit 1; }
  mv "$path.part" "$path"; echo "fetched $path"
done
