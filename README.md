# Symposium: Active Inference Symposium Research Tools

[![Tests](https://github.com/ActiveInferenceInstitute/Symposium/actions/workflows/ci.yml/badge.svg)](https://github.com/ActiveInferenceInstitute/Symposium/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Python tools for presenter research profiles, participant learning plans, project
proposals, text visualizations, and calendar exports for the Active Inference Symposium.

**Version 3.4.1 updates the 2026 Presenter Program.**
Explore the [2026 public program](https://ActiveInferenceInstitute.github.io/Symposium/),
including abstracts, consenting participant profiles, downloadable source dossiers,
and the [PDF](data/public/2026/book.pdf) and [Word](data/public/2026/book.docx) books.
Find the book on [Zenodo](https://doi.org/10.5281/zenodo.24838459) and the
[GitHub v3.4.1 release](https://github.com/ActiveInferenceInstitute/Symposium/releases/tag/v3.4.1). See the
[release record](docs/releases/release_3_4_1.md) for downloads and verification.
Private organizing inputs remain outside this repository;
2024/2025 archives and the offline 2026 intake templates are preserved.

## Contents

- [Find a method or repository](#find-a-method-or-repository)
- [Quick start for 2026](#quick-start-for-2026)
- [Interactive interface](#interactive-interface)
- [Configure paid analysis](#configure-paid-analysis)
- [Command-line workflows](#command-line-workflows)
- [Features and package API](#features-and-package-api)
- [Review the next intake before publication](#review-the-next-intake-before-publication)
- [Development and verification](#development-and-verification)
- [Public Symposium program](#public-symposium-program)
- [Documentation](#documentation)
- [Citation](#citation)

## Find a method or repository

Start with the [searchable methods hub](https://activeinferenceinstitute.github.io/Symposium/methods.html),
[workflow catalog](docs/architecture/integrations.md), or [methods and evidence boundaries](docs/architecture/methods.md).
Nine workflows link ten reviewed public repositories, with pinned source evidence
and explicit handoff limits. The native Template renderer is an existing integration;
other cards guide separate learning, modeling, transcription or collaboration work.

```bash
uv run symposium organize methods
uv run symposium organize methods --format json
uv run symposium organize capabilities
```

These commands run offline without API keys. The website publishes a page sitemap,
canonical/structured metadata, public discovery index and source guidance. Participant
self-reports are excluded from the additional discovery index. See
[indexing](docs/architecture/discovery.md) and [optional credentials](docs/reference/credentials.md).

## Quick start for 2026

Requires Python 3.12 or newer and [uv](https://docs.astral.sh/uv/). The development
runtime is pinned to Python 3.12; installations use the committed dependency lock.

```bash
git clone https://github.com/ActiveInferenceInstitute/Symposium.git
cd Symposium
uv sync --locked --extra dev
uv run symposium --version

# The supplied 2026 scaffold is safe to initialize again.
uv run symposium edition init --year 2026
uv run symposium edition validate --year 2026

# Check the approved public snapshot and report pending program content.
uv run symposium organize readiness --public-dir data/public/2026
```

Initialization and validation run offline without API credentials. Edition initialization
currently supports macOS and Linux. Default validation
checks structure and reports empty inputs as warnings. Before processing real data:

```bash
uv run symposium edition validate --year 2026 --require-data
```

The last command deliberately exits nonzero until both eligible participants and
valid presenter exports are present. Follow the [2026 organizer guide](docs/guides/2026_setup.md)
to populate the workspace, validate it, and run analysis.

```text
data/inputs/aif_2026/
├── Public_Participant_Information.csv  # Header only until organizers add data
├── presenters/                       # One folder per new presenter
└── ...                               # Onboarding instructions and templates

outputs/2026_symposium/               # Generated locally when processing runs
├── people/
├── presenters/
├── proposals/
└── visualizations/
```

Large generated and retrieved files (historical `outputs/` visualizations and column word clouds,
archived ISM figures and OpenAlex exports, each over 5 MB) are served from the
[`large-files-2026-12` release](https://github.com/ActiveInferenceInstitute/Symposium/releases/tag/large-files-2026-12)
instead of git; [`release-manifest.tsv`](release-manifest.tsv) lists them and
`scripts/fetch_release_assets.sh` restores them with SHA-256 checks.

## Interactive interface

```bash
uv run python run.py                   # Default: 2026
uv run python run.py --year 2025        # Explicit historical edition
uv run python launch.py --year 2026
./symposium.sh --year 2026
```

The menu offers data inspection, participant analysis, column summaries and word
clouds, single-person background research and curricula, visualizations, and
configuration checks. All edition-specific inputs and reports use the selected
year. Importing the runner does not change the working directory or create files.

## Configure paid analysis

Copy `.env.example` to `.env` and set the credentials needed for your chosen workflow.
Copy `config.example.json` to the ignored `config.json` to customize models and paths.

```bash
if [ ! -e .env ] && [ ! -L .env ]; then cp .env.example .env; fi
if [ ! -e config.json ] && [ ! -L config.json ]; then cp config.example.json config.json; fi
```

Configuration precedence is defaults → explicitly loaded JSON → environment.
The runner loads project-local `config.json`; the CLI accepts `--config config.json`
before the command. Explicit CLI paths select the input and output for that command.
`SYMPOSIUM_YEAR` selects the runner edition; its `--year` option overrides that value.
`SYMPOSIUM_DATA_DIR` and `SYMPOSIUM_OUTPUTS_DIR` change the base storage paths.

Perplexity is used for web-assisted background research; OpenRouter supports
profile analysis and curricula. Existing model defaults remain configurable; verify
provider availability before a paid run. Setup and tests make no paid API calls.
AI-generated research profiles and proposals require organizer review before sharing.

## Command-line workflows

All existing explicit-path commands remain available. These examples process the
new edition once authorized data has been added:

```bash
# Profile analysis (choose the provider explicitly).
uv run symposium --config config.json analyze participants \
  --csv-file data/inputs/aif_2026/Public_Participant_Information.csv \
  --output-dir outputs/2026_symposium/people --api-provider openrouter

# Background-only research and curriculum-only generation.
uv run symposium analyze backgrounds \
  --csv-file data/inputs/aif_2026/Public_Participant_Information.csv \
  --output-dir outputs/2026_symposium/people
uv run symposium analyze curricula \
  --csv-file data/inputs/aif_2026/Public_Participant_Information.csv \
  --output-dir outputs/2026_symposium/people --api-provider openrouter

# Presenter publications: OpenAlex topic and works CSVs, one folder per person.
uv run symposium analyze presenters \
  --data-dir data/inputs/aif_2026/presenters \
  --output-dir outputs/2026_symposium/presenters
uv run symposium generate profiles \
  --data-dir data/inputs/aif_2026/presenters \
  --output-dir outputs/2026_symposium/presenters --include-methods

# Visualizations read Markdown reports, rather than registration CSVs.
uv run symposium visualize all \
  --input-dir outputs/2026_symposium/people \
  --output-dir outputs/2026_symposium/visualizations --method pca --layout spring
```

`generate projects` accepts `--profiles-dir`, `--output-dir`, a user-supplied
`--domain-file`, and a catechism such as `KarmaGAP`, `EUGrants`, or `Synthetic`.
See `uv run symposium generate projects --help` for options.

Participant imports accept the 2025 survey questions, corresponding short labels,
and canonical field names. The future-impact question supports subsequent years.
Optional survey null markers are normalized to empty strings. Missing name/consent
headers, duplicate fields, malformed CSV rows, duplicate eligible
names, and colliding report filenames are rejected. Only explicit affirmative public
sharing consent (`yes`, `y`, `true`, `1`, ignoring case) permits inclusion.

## Features and package API

- Presenter analysis from OpenAlex topic and publication exports.
- Participant profiles, background research, curricula, and column summaries.
- Profile and methods synthesis, catechism-based project proposals.
- Markdown and JSON reports; PNG visualizations of text embeddings, networks,
  distributions, word clouds, and PCA diagnostics.
- Calendar utilities through `symposium.ScheduleExporter` (ICS, JSON, CSV).
- Generic explicit-path CLI commands and year-separated organizer workflows.

```python
from pathlib import Path
from symposium.core.edition import Edition
from symposium.core.data_loader import DataLoader

edition = Edition(year=2026)
participants = DataLoader.load_participant_data(edition.participants_csv)
print(f"{len(participants)} eligible registrations")
```

## Review the next intake before publication

Python 3.10/3.11 support ended in version 3.0. Upgrade to Python 3.12+
and recreate the environment with `uv sync --locked --extra dev`; the development
pin remains 3.12. CI verifies 3.12, 3.13, and 3.14. The separate native Template
renderer continues to use its own Python 3.14 environment.

Keep raw registrations, real source mappings, consent decisions and candidate
workspaces outside public checkouts. Build the candidate with the
[organizing workflow](docs/guides/organizing_publication.md), then compare its verified
public files with the current snapshot:

```bash
uv run symposium organize review-update \
  --previous-public-dir data/public/2026 \
  --candidate-public-dir "$SYMPOSIUM_PRIVATE_DIR/approved-public" \
  --output "$SYMPOSIUM_PRIVATE_DIR/intake-review.json" --public-root .
```

The report identifies additions, removals, changed public fields and artifact changes.
Participant removals require organizer review; the report does not guess why consent
or identity changed. Readiness reports content gaps separately from file integrity;
`--require-complete` fails when a published abstract or session title is missing.
Neither command certifies fresh consent or publishes changes. Presenter
profiles use only exact whole-label matches from reviewed current public sources.
See the [book release record](docs/releases/release_3_4_1.md) for the program snapshot.
See the
[methods guide](docs/architecture/methods.md) for the boundaries between source-grounded public
materials and optional AI-generated research drafts.

## Development and verification

```bash
uv sync --locked --extra dev
./gate.sh          # default arm: test-fast
./gate.sh all      # every arm (see ./gate.sh list)
```

[`gate.sh`](gate.sh) is the one entry point. The workflow jobs call these arms
instead of restating commands (`test-fast` is local-only), so the coverage gate and
the lint, build, program and documentation checks are the same text in both places.
The coverage regression gate is 80%. Tests cover historical
workflows, real temporary CSV files, offline onboarding, failure cases, and generated
reports. Tests requiring live providers are opt-in (`uv run python -m pytest
--run-real-api -m real_api`) and require credentials. Recorded wall times per arm are
generated in [gate measurements](docs/_generated/gate-measurements.md); the pinned GNN
conformance baseline is described in [.github/GNN.md](.github/GNN.md).

## Public Symposium program

For a study group, choose a session in the [portable study guide](specs/education/program-methods.json).
Its prompts are independent learning exercises. The [facilitator notes](docs/guides/organizing_publication.md#using-the-session-study-guide)
explain how to use them without attributing claims or learning outcomes to a presenter.

The [Symposium Pages site](https://activeinferenceinstitute.github.io/Symposium/)
presents approved abstracts, consenting participant profiles, available dossiers and
abstract-book downloads, and explicitly scheduled sessions. The 2026 Symposium is
online and free, November 12–13 (UTC). The public build uses only the verified
`data/public/2026` snapshot; it requires no organizer credentials or paid AI service.
The **November 21, 2026 UTC** snapshot includes 55 contributions, 19 UTC
sessions, and 131 consenting participant profiles. The participant charts use
the separately admitted **55-record public 2026 view** of November 5. The book
marks two abstracts pending and credits Active Inference Institute first,
followed by each named presenter once.
See the [publication and organizer guide](docs/guides/organizing_publication.md) for source
mapping, approval checks, native abstract-book production, and deployment boundaries.

## Documentation

[Manuscript source and rendering](docs/manuscript/README.md).

- [Method catalog](docs/architecture/integrations.md), [indexing](docs/architecture/discovery.md), [credentials](docs/reference/credentials.md).
- [2026 organizer guide](docs/guides/2026_setup.md): inputs, schema, readiness, analysis, review.
- [Documentation index](docs/README.md): user, API, architecture, and development guides.
- [Public site preview](docs/guides/public_site_preview.md) for a local build from the approved snapshot.
- [Data guide](data/README.md): historical and current data organization.
- [Changelog](CHANGELOG.md), [citation](CITATION.cff), [license](LICENSE).
- [Contributing](docs/development/contributing.md), [issues](https://github.com/ActiveInferenceInstitute/Symposium/issues).

## Citation

For the software:

```bibtex
@software{symposium2026,
  title = {Symposium: Research Analysis Tools for Active Inference Symposium},
  author = {Active Inference Institute},
  version = {3.4.1},
  year = {2026},
  url = {https://github.com/ActiveInferenceInstitute/Symposium}
}
```

For the book, cite the [version DOI](https://doi.org/10.5281/zenodo.24838459). The [all-versions book DOI](https://doi.org/10.5281/zenodo.23986504)
resolves to the latest published edition. The repository and release
metadata use the [MIT license](LICENSE).

Maintained by the [Active Inference Institute](https://activeinference.institute/).

## InstituteOS sidecar

This repository carries a committed [`.aii/`](.aii/README.md) sidecar with curated
InstituteOS metadata (`aii-sidecar/v1`): category, maturity, ecosystem relations,
key artifacts, provenance, and portable tasks. InstituteOS reads this metadata.

## Active Inference Skills

See the [repository skill bundle](skills/README.md) for portable procedures, their source revisions, and installation instructions.
