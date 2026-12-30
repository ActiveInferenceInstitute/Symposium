# GNN conformance

The canonical pin is [`.github/gnn-pin.json`](gnn-pin.json), schema
`gnn-importer-pin/v1`:

| Field | Value |
| --- | --- |
| `repository` | `ActiveInferenceInstitute/Generalized_Notation_Notation` |
| `revision` | `fe5f9cc0d717e71e3855e0029843da4cc98ef3d4` |
| `tag` | `v6.0.0` |
| `recorded` | `2026-12-06` |

The pin file is the sole executable source of that revision: the job reads it and
does not restate it, so a bump is one edit. The table above copies the values for
readers only.

## Job

| | |
| --- | --- |
| Workflow | [`.github/workflows/ci.yml`](workflows/ci.yml) |
| Job key | `gnn-conformance` |
| Display name | `gnn conformance (pinned)` |
| Command | `./gate.sh gnn` |

The arm creates an isolated environment (`.gate/gnn`), installs the pinned helper
dependencies, then installs the pinned package with `--no-deps` from
`git+https://github.com/<repository>.git@<revision>`. It needs no project
dependency environment, and it is not part of the test matrix.

## Pinned helper environment

The parser is installed with `--no-deps`, so its conformance result is determined by
the pin revision and these exact helper versions:

| Package | Version |
| --- | --- |
| `defusedxml` | `0.7.1` |
| `psutil` | `7.2.2` |
| `pyyaml` | `6.0.4` |

`gate.sh` passes `UV_HTTP_TIMEOUT=60` to bound uv's network operations. CI runs this
arm on Python 3.12 with uv `0.13.5`.

## What it parses

[`scripts/gnn_conformance.py`](../scripts/gnn_conformance.py) validates the pin
(`schema`, `repository`, `revision`, `tag` present and the schema exact), requires the
installed `gnn.__version__` to equal `tag` without its `v`, then:

- **Repository sketches.** Every `*.gnn.md` in the tree must parse with
  `gnn.parsers.basic.parse_gnn_formal` with no `parse_errors`, pass
  `validate_gnn_syntax` (called with `is_content=True`), and be accepted by
  `gnn.type_checker.GNNTypeChecker`. `validate_gnn_files` returns `True` when every file
  validates, `2` when files are invalid or none were found, and `False` on a hard
  failure; the gate requires exactly `True` and reports any other value.
- **No sketches.** By default it fetches
  `https://raw.githubusercontent.com/<repository>/<revision>/input/gnn_files/basics/static_perception.md`
  with a 60-second timeout and applies the same parse, syntax and type checks to that
  exemplar. A timeout or HTTP failure exits with the URL, timeout and underlying
  error.

The run prints one JSON line: `gnn-version`, `pin-revision`, `models`, `source`
(`repository` or `pinned-exemplar`) and `result`. `result` depends on the source:
`repository-content-passed` when repository sketches were checked, and
`pinned-exemplar-baseline-passed` when only the pinned upstream exemplar was.

This repository currently has no `*.gnn.md` sketch, so the job checks the pinned
exemplar. That is a pipeline and pin conformance baseline, not a claim that the
repository already contains a model.

## Offline exemplar

Repository sketches take precedence. With no sketches, the default is the pinned
download. To use a trusted local GNN checkout or bare Git directory, set
`GNN_TAG_STORE` to its absolute path. Git must support `--no-lazy-fetch` and have
the release tag, commit and exemplar locally.

```bash
GNN_TAG_STORE=/path/to/gnn UV_OFFLINE=1 ./gate.sh gnn
```

The client requires the upstream repository, full commit ID and release tag in
the pin. It reads the exact tag and committed blob with replacements and lazy
fetching disabled, then verifies the commit and file bytes before the usual checks.
An empty or invalid store, a mismatched tag or missing data fails the arm without
a download retry. The store supplies only the exemplar. Seed uv separately with
the pinned package and its dependencies before running offline.
