# Public program and organizer publication

The 2026 program is dated November 12–13 (UTC). The Pages explorer
publishes approved program abstracts and consented participant answers, with
available presenter dossiers, participant briefs, an abstract book, and explicit
session times. It needs no paid AI calls. Existing analysis and generation commands
remain optional, separate workflows; their generated claims do not enter this
public projection automatically.

## Public build

Follow the [public site preview](public_site_preview.md) to validate the
approved snapshot and inspect a local build. This guide covers organizer
inputs, consent, artifact assembly, and release operations.

<a id="reproduce-the-explorer-locally"></a>
<a id="build-through-the-python-api"></a>

- [Reproduce the explorer locally](public_site_preview.md#reproduce-the-explorer-locally)
- [Build through the Python API](public_site_preview.md#build-through-the-python-api)

## Private source mapping and snapshot

Keep the mapping and source snapshots in an organizer-owned workspace outside the
public repository. `bridge.validate_mapping` requires separate organizer and public
documents, three distinct table URIs, and a complete, unique column mapping using
`bridge.FIELDS`. Participant data comes from the organizer document; presentations
and sessions come from the public program document.

This illustrative mapping generator uses symbolic identifiers only. Replace every
symbol with verified source identifiers in the private workspace before use:

```python
from symposium.organizing.bridge import FIELDS, validate_mapping

mapping = {
    "schema_version": 1,
    "organizer_document": "ORGANIZER_DOCUMENT",
    "public_document": "PUBLIC_PROGRAM_DOCUMENT",
    "sources": {},
}
for kind, fields in FIELDS.items():
    document = mapping["organizer_document" if kind == "participants" else "public_document"]
    mapping["sources"][kind] = {
        "uri": f"superhuman://docs/{document}/tables/TABLE_{kind.upper()}",
        "fields": {field: "COLUMN_" + field.upper() for field in sorted(fields)},
    }
validate_mapping(mapping)
```

`bridge.pull_snapshot(mapping, transport, public_root=..., workspace=...)` reads
schema and complete table pages into a new private snapshot. A connected Docs
transport can supply the read operations. The optional `InstituteOSTransport(root)`
uses a separately installed InstituteOS checkout and its external Python interpreter;
it requires `SUPERHUMAN_DOCS_MCP_TOKEN` in the operator environment. Neither that
checkout nor its token is a package or Pages dependency. Never place the token in
source, shell history, logs, mapping files, or GitHub Pages secrets.

## Projection, consent, and approval

`projection.project_snapshot(snapshot, event, resources)` returns an allowlisted
public bundle plus a private inclusion/exclusion ledger. Presenter entries derive
from the published program. Participant inclusion requires explicit affirmative
public-sharing consent. Contact fields and private document links are excluded;
public records use generated public identifiers rather than private row identifiers.
Duplicate identity or contribution ambiguity is recorded for organizer review;
do not silently merge conflicting answers or invent missing text. Preserve the
projection warnings and exclusions with the private snapshot.

Missing program abstracts remain visibly missing. Participant answers are
self-reported, not assessed expertise or verified identity. Dossiers summarize the
provided contribution and sources; participant briefs retain stated background,
applications, learning needs, and organizer-supplied resources. Neither supplies
invented research, rankings, inferred collaborations, or AI-generated biographies.

Only explicit UTC session records become schedule entries or calendar events.
An accepted abstract is not evidence of a speaking time. Pending sessions remain
pending, and the official program is the revision authority. A published site is a
snapshot, not a live synchronization promise.

Typed Docs datetime cells with an `epoch` use finite Unix seconds in UTC; their
localized `input` display text does not determine a session's time. Invalid epochs
are rejected without falling back to display text. Plain timestamp strings still
require an explicit timezone offset.

An optional event `snapshot_date_utc` supplies the visible program snapshot stamp.
Use the source capture's UTC calendar date; staging rejects a mismatched date.
Older approved bundles without this field remain readable and are not assigned
a guessed capture date. The live public program, including its Sessions page,
remains the revision authority.

`publication.stage_public(..., apply=True)` rechecks the snapshot, its age, the
projection, the private ledger, approved media and artifact bindings before creating
a new public tree. The default snapshot freshness limit is one hour; the API permits
an explicit limit no greater than one day. Retain the original private warnings,
including any media omission receipts. Review the resulting public content before
integrating the tree into the repository. Never broaden consent because a file is
needed for a layout or to increase the directory count.

## Dossiers, briefs, calendar, and native abstract book

Use `artifacts.write_dossiers` and `publication.write_participant_briefs` with the
validated bundle and new output directories. `publication.write_calendar` exports
only explicit sessions. These deterministic outputs require no LLM provider.

`artifacts.stage_abstract_book` stages a separate manuscript project.
`artifacts.render_abstract_book(bundle, workspace, template_root)` invokes the
existing Template repository's native rendering pipeline with its own Python 3.14
environment. Use a fresh render workspace outside Template. The launcher verifies
that the active interpreter belongs to Template’s `.venv` directory. Rendering records stdout/stderr and preserves intermediate evidence.
The native DOCX/PDF outputs require their own visual inspection; text equivalence
alone does not establish layout quality. A draft book is labeled as a draft.

The optional `BookDesign(cover_image, frontispiece_image, title=None, doi=None)` argument to
`stage_abstract_book` and `render_abstract_book` adds a designed cover and a second
physical page containing generated conceptual artwork. Its author order starts
with **Active Inference Institute**, followed by every person named in the
presenter display labels, in the deterministic contribution order. A comma or an
ampersand separates people in a published label ("Dan Corva, Kevin Backhouse";
"Jesse Parent & Avery Lim"), so each person becomes one author, credited once and
spelled exactly as published; a split that would leave an empty part keeps the label
whole. The adapter does not merge near-matches (for example "Jes Parent" and
"Jesse Parent") or invent affiliations. Each contribution's own "Presenter:" line
keeps its whole published label, and exact presenter profiles still bind to whole
labels only.

ORCIDs and affiliations for individual authors come only from an optional private
file the organizer reviews, passed as `--credit-identifiers` to `organize book`
(with the cover artwork): `{"schema_version": 1, "people": [{"name", "orcid",
"affiliation", "basis"}]}`. `name` must equal an individual cover credit exactly;
`orcid` is a bare iD whose check character is verified, or `null`; `affiliation` is
display text or `null`; `basis` records who supplied the values (for example the
presenter's written request) and stays in the private build manifest. The values
reach the Template author list (and therefore the book's metadata and the Zenodo
creators prepared from it); they are not inferred from registrations, email or
near-matching names. The cover includes the validated event dates, `https://symposium.activeinference.institute/`,
and the explicitly supplied organizational contact `blanket@activeinference.institute`.
These cover contacts do not relax participant contact-field exclusions. The cover
uses three columns at nine points and refuses a
credit list that exceeds its measured single-page budget instead of dropping names
or shrinking type further.

Artwork inputs must be absolute regular PNG paths without traversal or symlinks.
They are validated before project creation, copied independently into the fresh
private project, and hash-bound with the exact cover-credit list in its manifest.
No image or raw input is committed automatically. Omitting `design` retains the
standard coverless workflow. Both formats now use 18 mm margins.

Designed PDF front matter uses a checked process-local Template adapter: cover on
physical page 1, conceptual artwork on physical page 2, then linked contents with
space reserved for two-digit contribution numbers. Template source is unchanged.
The native DOCX body is preserved while equivalent cover/artwork/linked-contents
XML is prepended and its creator metadata receives the same institutional-first
credits. DOCX contents links target native heading bookmarks and omit page numbers,
which depend on the reader's word processor. Both formats still require actual
page-by-page visual inspection: declared page breaks and source order do not prove
physical pagination. Generated artwork is an illustration, not scientific evidence.

### Public presenter details in the book

Presenter pages use the heading **Abstract** and omit the visible "submitted source"
footer. Source URLs and abstract hashes remain in the private render manifest;
organizer dossiers retain their provenance blocks.

Optionally load `book_profiles.load_book_profiles(current_participants, bundle,
organizer_affiliations_path=None)` and pass the resulting immutable `BookProfiles`
as `presenter_profiles=` to staging or rendering. The participant input is the same
2026 designated-public-view capture accepted by the visualization loader. It is
not replaced by the older participant array in the approved program bundle.

Only exact whole presenter display strings are joined. Nonblank public affiliations,
ORCIDs and supplied backgrounds appear above the abstract; missing fields are
omitted. Composite strings remain atomic. No aliases, inferred identity matches,
web biographies or paid research drafts fill gaps. The optional same-document
2026 public co-organizing-team capture contributes only its supplied Name and
Affiliations fields, with exact contribution bindings. Conflicting source values,
duplicate names, changed projections, incomplete captures and private/contact text
are refused before the output workspace is created.

The manifest binds the source cohort/capture/team hashes and full derived profile
projection. It does not display raw source row IDs. Source acquisition and consent
review remain separate from file/hash validation. The analysis cohort remains the
complete designated public participant view; book-only organizer affiliation
supplements do not add people to participant analyses.

The CLI exposes these optional private input paths as `--public-participants` and
`--public-team`; `--public-team` requires `--public-participants`. For example, add:

```bash
  --public-participants "$SYMPOSIUM_PRIVATE_DIR/current-public-participants-2026.json" \
  --public-team "$SYMPOSIUM_PRIVATE_DIR/public-program-organizer-affiliations.json"
```

to the book command below. Keep both captures and the generated book outside the
public checkout. Inspect every new physical page after adding metadata or changing
margins; older page reviews do not prove the revised layout.

Build artifacts in a private staging directory, run
`publication.write_artifact_index(bundle, artifacts_dir)`, then pass that directory
to `stage_public`. The artifact index binds files to the exact public bundle; it is
not a substitute for reviewing their contents. The final public manifest binds the
actual bytes. Preserve earlier editions and `archive/`; do not overwrite historical
source data, rendered books, or prior review evidence to refresh the current edition.

## GitHub Pages deployment

On relevant pushes to `main`, [the Pages workflow](../../.github/workflows/pages.yml)
installs the locked Python 3.12 environment with the `dev` extra, runs
`./gate.sh site` against the approved snapshot, and stops after building `_site`.
The gate imports pytest and Ruff even for a site build. A push neither uploads
the artifact nor starts the deployment job.

Previously, a successful push build could proceed directly to publication. The
[December 21, 2026 build](https://github.com/ActiveInferenceInstitute/Symposium/actions/runs/50788136715)
installed only runtime dependencies and stopped before upload. Older workflow
revisions can still contain the automatic path. Review the revision before any
rerun. The legacy `gh-pages` publisher described below operates separately.

For an Actions publication, confirm owner approval of that route and the reviewed
site for the exact `main` commit. Verify that Pages uses GitHub Actions and the
[protected `github-pages` environment](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
restricts deployment to `main`. Changing the legacy source or environment rules
requires separate approval. Keep organizer secrets and private-source reads out of CI.

Leave the Actions [repository variable](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-variables#creating-configuration-variables-for-a-repository)
`SYMPOSIUM_PAGES_APPROVED_RUN` unset. Reserve this name across scopes. A matching
organization variable could supply a value when the repository variable is absent.
The build does not use the deployment environment's variables. This value is public
configuration. Never put credentials in it.

For each separately authorized Actions publication, follow these steps.

1. Confirm organizer consent and the exact lowercase `main` SHA. Check the
   [run history for this workflow](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-workflow)
   across all events, including pending runs. In a quiet window, the approving
   operator sets the variable before dispatch to `<full-lowercase-sha>:<next-run-number>`.
   Use one more than the latest `pages.yml` run number. Stop if uncertain.
2. Dispatch on `main` with that SHA as `approved_sha`. Check the assigned number,
   SHA and first attempt. A push can consume the number. A concurrent matching
   dispatch could use it. Never retarget a queued run or retry a prior attempt.
3. Clear the variable after the run finishes or immediately if abandoned.
   Cancel any unintended run and check its outcome. Clearing the variable cannot
   be relied on to stop an active run. Review afresh for each new run.

Repository writers may both dispatch and set variables. Require a separate
owner decision. To enforce two people, require independent review before upload
and disable self-review and bypass. A deployment-only review happens too late.

After an authorized publication, verify the run and the deployed `/Symposium/`
bytes against the approved build. Check attribution, search and reset, keyboard
controls, mobile layout, light and dark modes, no-JavaScript content and downloads.

### Branch publishing when Actions is unavailable

GitHub's built-in branch publisher does not depend on repository Actions minutes,
so it can serve the same verified output while custom workflows cannot run. Since
November 12, 2026 the repository's Pages source is the `gh-pages` branch at `/`
(build type `legacy`). That branch holds only the static output of the same
`verify_public_tree` and `build_site` calls the workflow makes, built locally from
`main`, plus `.nojekyll` and a `.gitattributes` of `* -text` so the CRLF calendar and
every other file are committed byte for byte.

Actual publication requires separate approval. Bind `PUBLISH_REMOTE` to the reviewed
publication remote and `SOURCE_COMMIT` to the reviewed revision used for the approved
build. The following continuation requires an existing `gh-pages` branch and a fresh
private site directory; it is not a branch-initialization or force-push recipe.

```bash
SITE="$SYMPOSIUM_PRIVATE_DIR/pages-site"   # must not exist yet
uv run python - "$SITE" <<'PY'
import sys
from pathlib import Path
from symposium.organizing.publication import verify_public_tree
from symposium.organizing.site import build_site
root = Path("data/public/2026")
build_site(verify_public_tree(root), Path(sys.argv[1]), assets_dir=root, artifacts_dir=root)
PY
touch "$SITE/.nojekyll"; printf '* -text\n' > "$SITE/.gitattributes"
(
  set -eu
  test ! -e "$SITE/.git"
  git -C "$SITE" init -q -b gh-pages
  git -C "$SITE" add -A
  STAGED_TREE="$(git -C "$SITE" write-tree)"
  git -C "$SITE" fetch -q "$PUBLISH_REMOTE" refs/heads/gh-pages
  PUBLISHED="$(git -C "$SITE" rev-parse --verify 'FETCH_HEAD^{commit}')"
  git -C "$SITE" update-ref refs/heads/gh-pages "$PUBLISHED" ""
  test "$(git -C "$SITE" write-tree)" = "$STAGED_TREE"
  if test "$STAGED_TREE" = "$(git -C "$SITE" rev-parse "$PUBLISHED^{tree}")"; then
    printf '%s\n' 'Approved site unchanged; no commit or push required.'
  else
    git -C "$SITE" commit -q -m "Publish approved site built from main $SOURCE_COMMIT"
    test "$(git -C "$SITE" rev-parse 'HEAD^')" = "$PUBLISHED"
    test "$(git -C "$SITE" rev-parse 'HEAD^{tree}')" = "$STAGED_TREE"
    git -C "$SITE" merge-base --is-ancestor "$PUBLISHED" HEAD
    git -C "$SITE" push "$PUBLISH_REMOTE" HEAD:refs/heads/gh-pages
  fi
)
```

The fresh branch is anchored at the fetched tip without changing the staged index.
An ordinary new commit therefore has that tip as its parent and the captured staged
tree as its tree. Identical trees require neither a commit nor a push. A concurrently
advanced remote must reject an ordinary stale push; do not force, reset or amend
around it.

A disposable-local-remote proof on 2026-11-13 exercised changed and identical trees,
exact parent/ancestry, committed CRLF calendar bytes, and stale-push rejection. It
did not publish or verify a hosted site. After an authorized Pages build reports
`built`, compare published files with the approved local output byte for byte.
Returning Pages to GitHub Actions remains a separate owner-approved deployment
change.

## Command-line workflow

`uv run symposium organize --help` lists the operator commands. Keep
`SYMPOSIUM_PRIVATE_DIR` outside every public checkout and set `INSTITUTEOS_ROOT`
and `TEMPLATE_ROOT` to their separately installed checkouts. The SDK pull requires
its environment token; an authenticated connected Docs transport can instead use
the Python transport protocol. Keep real mappings private.

```bash
uv run symposium organize pull --mapping "$SYMPOSIUM_PRIVATE_DIR/mapping.json" \
  --instituteos-root "$INSTITUTEOS_ROOT" --workspace "$SYMPOSIUM_PRIVATE_DIR/intake" --public-root .
# Select the newly saved snapshot; schema/rows and all raw answers remain private.
uv run symposium organize project --snapshot "$SYMPOSIUM_PRIVATE_DIR/snapshot.json" \
  --event "$SYMPOSIUM_PRIVATE_DIR/event.json" --resources "$SYMPOSIUM_PRIVATE_DIR/resources.json" \
  --workspace "$SYMPOSIUM_PRIVATE_DIR/projection" --public-root . --portraits
uv run symposium organize dossiers --bundle "$SYMPOSIUM_PRIVATE_DIR/projection/program.json" \
  --output-dir "$SYMPOSIUM_PRIVATE_DIR/artifacts/dossiers" --public-root .
uv run symposium organize participant-briefs --bundle "$SYMPOSIUM_PRIVATE_DIR/projection/program.json" \
  --output-dir "$SYMPOSIUM_PRIVATE_DIR/artifacts/participants" --public-root .
uv run symposium organize calendar --bundle "$SYMPOSIUM_PRIVATE_DIR/projection/program.json" \
  --output "$SYMPOSIUM_PRIVATE_DIR/artifacts/program.ics" --public-root .
uv run symposium organize book --bundle "$SYMPOSIUM_PRIVATE_DIR/projection/program.json" \
  --workspace "$SYMPOSIUM_PRIVATE_DIR/book" --template-root "$TEMPLATE_ROOT" --public-root . --render
```

To select the optional design, supply both `--cover-image` and
`--frontispiece-image` (paired absolute PNG paths); `--book-title` optionally
overrides the cover title. Optional `--doi` supplies the actual version-specific
book DOI for the cover and requires both artwork inputs. Use a bounded bare
identifier such as `10.5281/zenodo.23986505`, without a resolver URL, surrounding
whitespace or TeX delimiters. These options work with source staging and `--render`:

```bash
uv run symposium organize book --bundle "$SYMPOSIUM_PRIVATE_DIR/projection/program.json" \
  --workspace "$SYMPOSIUM_PRIVATE_DIR/designed-book" --public-root . \
  --cover-image "$SYMPOSIUM_PRIVATE_DIR/artwork/cover.png" \
  --frontispiece-image "$SYMPOSIUM_PRIVATE_DIR/artwork/spread.png" \
  --book-title "2026 Active Inference Symposium — Presenter Program" \
  --doi "10.5281/zenodo.23986505" \
  --template-root "$TEMPLATE_ROOT" --render
```

The example uses the published version 3.2.0 book identifier,
[10.5281/zenodo.23986505](https://doi.org/10.5281/zenodo.23986505); other books need
their own actual reservation. The exact supplied identifier is recorded as
`publication.doi` in the staged project configuration and as `doi`/`doi_url` in its
design manifest. It is printed on both covers and linked through `https://doi.org/`
in the PDF. Use the version-specific book DOI consistently in the cover, citation
and repository/release metadata; a concept DOI or software identifier identifies
a different object.

A reservation is an unpublished draft record. Cover rendering does not reserve or
publish a DOI, prove ownership, or certify that a DOI landing page resolves. After
independent review of every final PDF/Word page and exact file hashes, publish the
authorized record and versioned release. Read back the public record, download the
actual hosted files and compare them with those reviewed hashes before changing
documentation from reserved/pending to published. Track CI and website deployment
outcomes separately. See the [3.4.0 release record](../releases/release_3_4_0.md) for current status.

Review the native outputs and copy only the reviewed PDF/DOCX into the artifact
staging directory as `book.pdf` and `book.docx`. The renderer applies a documented,
process-local Template compatibility policy to preserve literal tilde and
middle-dot characters, fails if the expected Template contract changes, and sets
Word and PDF page geometry to A4 with 18 mm margins. It records original/native and final
artifact hashes. The PDF uses staged, hash-recorded DejaVu Serif font files from
the declared Matplotlib dependency; missing-glyph compiler diagnostics refuse
render success instead of silently dropping submitted characters. The PDF has a linked contents section; the editable Word version
uses heading styles and has no printed page numbers. The legacy editable edition
has no generated contents; the optional design adds linked contents after its
second physical page.

```bash
uv run symposium organize artifact-index --bundle "$SYMPOSIUM_PRIVATE_DIR/projection/program.json" \
  --artifacts-dir "$SYMPOSIUM_PRIVATE_DIR/artifacts" --public-root .
uv run symposium organize stage-public --bundle "$SYMPOSIUM_PRIVATE_DIR/projection/program.json" \
  --snapshot "$SYMPOSIUM_PRIVATE_DIR/snapshot.json" \
  --ledger "$SYMPOSIUM_PRIVATE_DIR/projection/approval-ledger.json" \
  --assets-dir "$SYMPOSIUM_PRIVATE_DIR/projection/portraits" \
  --artifacts-dir "$SYMPOSIUM_PRIVATE_DIR/artifacts" \
  --output-dir "$SYMPOSIUM_PRIVATE_DIR/approved-public" --public-root . --apply
uv run symposium organize check-public --public-dir "$SYMPOSIUM_PRIVATE_DIR/approved-public"
uv run symposium organize site --public-dir "$SYMPOSIUM_PRIVATE_DIR/approved-public" \
  --output-dir "$SYMPOSIUM_PRIVATE_DIR/site-preview"
```

All destinations are fresh: existing outputs are never overwritten. Review the
approved candidate and its diff before integrating it into `data/public/2026/`.
A confirmed consent withdrawal requires organizer review, a refreshed projection,
and an explicit decision to remove the record from the current public tree;
publication history and previously downloaded copies persist. Missing records do
not independently establish consent withdrawal.

For the return path, prepare a private JSON request with `page_uri`, fresh
`baseline_content`, `receipt_markdown`, and the actual `public_manifest_hash`.
`organize receipt-prepare --request ... --output ... --public-root .` creates a
plan without mutation. `organize receipt-apply --plan ... --instituteos-root ...
--output ... --public-root . --apply` appends once after a fresh page-hash check and
verifies readback. Reapplying an identical verified receipt is a no-op. A concurrent
edit fails; an uncertain write outcome must be inspected before retrying. This is
optimistic conflict detection, not a server-side atomic transaction. Receipts belong
on a dedicated private integration page; they never update acceptance, consent,
recording, scheduling, or email-sent fields automatically.


## Next-intake readiness and candidate comparison

The approved public snapshot and `data/inputs/aif_2026/` research scaffold are separate.
An empty research CSV does not mean the public roster is empty. Before adding more
people, validate a fresh candidate and compare it with the approved snapshot:

```bash
uv run symposium organize readiness --public-dir "$SYMPOSIUM_PRIVATE_DIR/approved-public"
uv run symposium organize readiness --public-dir "$SYMPOSIUM_PRIVATE_DIR/approved-public" --require-complete
uv run symposium organize review-update --previous-public-dir data/public/2026 \
  --candidate-public-dir "$SYMPOSIUM_PRIVATE_DIR/approved-public" \
  --output "$SYMPOSIUM_PRIVATE_DIR/update-review.json" --public-root .
```

Readiness emits JSON with pending abstracts and untitled sessions. Without
`--require-complete`, pending content is reported with exit zero; strict mode returns
nonzero while retaining the JSON report. Integrity failures return nonzero without a
readiness report. Source freshness is explicitly not checked.

Update review writes a new private report of entity additions/removals/changed fields
and artifact differences after verifying both trees. Its destination must be outside
the public checkout and both trees. It never integrates the candidate, deletes
records, infers renames, or interprets absence as consent revocation. Review changes
and resolve identity/consent questions with organizers before publication. See
[methods and evidence boundaries](../architecture/methods.md).

## Using the session study guide

Start with one title in the [study guide](../../specs/education/program-methods.json).
Ask each reader to write down a prediction, a measurement and a result that
would make them revise the prediction. Then compare answers. In the session on
inferring generative models from choices, for example, an agent may keep
choosing the same option because it expects a better outcome or because it
has a strong prior over that policy. Ask which additional observation could
distinguish these accounts. A good fit to the original choices alone leaves
that distinction open.

These are editorial prompts for independent study. The public program supplies
the exact session IDs, titles and order. The prompts do not report presenter
claims, attendance, outcomes or prerequisites. The sequence follows the event
schedule and creates no dependency edges. No participant records or contact
fields are part of the guide.

When the public program changes, check it first with `./gate.sh program`.
Compare each ID and title with the [approved snapshot](../../data/public/2026/program.json)
and review the corresponding exercise. Keep the snapshot unchanged during
editorial review. Use `uv run --no-sync python -m pytest --no-cov tests/test_program_education.py`
for the focused comparison. The [contract pointer](../../education-contract.json)
records the shared schema digest.
