# Preview the approved public program

The preview reads the [approved 2026 snapshot](../../data/public/2026/). It contains `program.json`, the
`publication.json` hash manifest, approved images under `assets/portraits/`, and
allowlisted artifacts at the public root: `book.pdf`, `book.docx`, `program.ics`,
`dossiers/<public-id>.md`, and `participants/<public-id>.md` when available.

## Reproduce the explorer locally

Start with the approved snapshot already in the repository. From the repository
root, provision the locked Python environment once:

```bash
uv sync --locked --extra dev
```

The remaining steps can run offline. The program gate validates the edition and
approved tree, reports which publication elements are present, and builds a
temporary site. Use the site arm to keep a second copy for inspection:

```bash
UV_OFFLINE=1 ./gate.sh program
preview_dir="$(mktemp -d)"
UV_OFFLINE=1 GATE_SITE_OUT="$preview_dir/site" ./gate.sh site
test -s "$preview_dir/site/index.html"
```

Edition validation reads the research scaffold and can warn about missing
rows there. The public-tree and readiness checks that follow read the approved
snapshot in `data/public/2026/`.

Open `$preview_dir/site/index.html` in a browser. Find a session in the explorer
and compare its time with the corresponding UTC entry in the approved
`program.json`. Follow an available local download from the preview to see how
the manifest controls what the build carries. The output target must be a new
path each time. This exercise uses approved public files and writes the site
only to the chosen temporary directory.

## Build through the Python API

```python
from pathlib import Path
from symposium.organizing.publication import verify_public_tree
from symposium.organizing.site import build_site

public_root = Path("data/public/2026")
bundle = verify_public_tree(public_root)
build_site(bundle, Path("_site"), assets_dir=public_root, artifacts_dir=public_root)
```

Run this with `uv run --no-sync python` after `uv sync --locked`. Use a new output
directory: the builder refuses overwrite. Verification rejects unexpected files,
symlinks, digest mismatches, forbidden fields, unsafe URLs, and malformed artifacts.
The site copies only named downloads and approved, hash-verified pictures. Raw
snapshots, private approval ledgers, transport receipts, and organizer credentials
never belong in this directory or Pages artifacts.

The generated HTML contains the full readable content. Native disclosure controls
work without JavaScript. JavaScript adds search, contribution-type filtering, reset,
result counts, anchor expansion, and UTC/local timezone display. Relative links
work under the `/Symposium/` project path. Local download links appear only when their
files exist. Edition-bound published proceedings link to their Zenodo record and official
files and have a separate public `proceedings.json` citation record. The published
book metadata does not change the approved program bundle. No analytics, runtime CDN, remote fonts, or private SDK is required.

[Organizer publication workflow](organizing_publication.md)
