"""Real publication files, consent revocation, and deliberate negative controls."""

import copy
import hashlib
import html
import json
import zipfile
from pathlib import Path

import pytest
from icalendar import Calendar
from PIL import Image, PngImagePlugin

from symposium.organizing.artifacts import write_dossiers
from symposium.organizing.bridge import FIELDS
from symposium.organizing.models import PublicationError, PublicBundle, content_hash, public_id
from symposium.organizing.projection import project_snapshot
from symposium.organizing.publication import (
    stage_public,
    verify_public_tree,
    write_artifact_index,
    write_calendar,
    write_participant_briefs,
)
from symposium.organizing.review import review_update
from symposium.organizing.site import build_site

NOW = "2026-10-26T12:00:00Z"


@pytest.fixture
def inputs():
    event = {
        "id": "synthetic-2026",
        "title": "Synthetic Symposium",
        "year": 2026,
        "start_date": "2026-11-01",
        "end_date": "2026-11-02",
        "timezone": "UTC",
        "livestreams": [],
    }
    for key in (
        "program_url",
        "participant_registration_url",
        "presenter_registration_url",
        "community_url",
        "donate_url",
    ):
        event[key] = "https://example.org/" + key
    mapping = {
        "schema_version": 1,
        "public_document": "synthetic-public",
        "organizer_document": "synthetic-private",
        "sources": {
            kind: {
                "uri": f"superhuman://docs/synthetic-{'private' if kind == 'participants' else 'public'}/tables/{kind}",
                "fields": {key: "c-" + key for key in fields},
            }
            for kind, fields in FIELDS.items()
        },
    }
    values = {
        "presentations": {
            "presenter": "Synthetic Presenter",
            "title": "Synthetic title",
            "abstract": "A full abstract.",
            "contribution_type": "Talk",
            "pictures": [],
        },
        "participants": {
            "name": "Synthetic Learner",
            "share_publicly": "Yes",
            "learning_needs": "Literal <script>x</script> $x$",
        },
        "sessions": {
            "title": "",
            "presenter": "",
            "kind": "Talk",
            "start_utc": "2026-11-01T12:00:00Z",
            "end_utc": "2026-11-01T13:00:00Z",
        },
    }
    tables = {
        kind: {
            "schema": [],
            "totalRows": 1,
            "rows": [
                {
                    "rowId": kind + "-private-row",
                    "values": {"c-" + key: {"value": values[kind].get(key, "")} for key in fields},
                }
            ],
        }
        for kind, fields in FIELDS.items()
    }
    snapshot = {"schema_version": 1, "mapping": mapping, "observed_at": NOW, "tables": tables}
    resources = [
        {
            "id": "resource-a",
            "title": "Methods",
            "description": "Provided starting point",
            "url": "https://example.org/methods",
            "category": "Methods",
        }
    ]
    bundle, ledger = project_snapshot(snapshot, event, resources)
    assert (
        len(bundle["participants"]) == len(bundle["presentations"]) == len(bundle["sessions"]) == 1
    )
    return bundle, snapshot, ledger


def stage(inputs, path, **kwargs):
    return stage_public(*inputs, path, apply=True, as_of=NOW, **kwargs)


def test_calendar_roundtrip_pending_stable_uid_no_invites(inputs, tmp_path):
    bundle = inputs[0]
    first = write_calendar(bundle, tmp_path / "one.ics", generated_at=NOW)
    second = write_calendar(bundle, tmp_path / "two.ics", generated_at=NOW)
    assert first.read_bytes() == second.read_bytes()
    parsed = Calendar.from_ical(first.read_bytes())
    events = parsed.walk("VEVENT")
    assert len(events) == 1
    event = events[0]
    assert str(event["summary"]) == "Session title not yet published"
    assert event.decoded("dtstart").isoformat() == "2026-11-01T12:00:00+00:00"
    assert event.decoded("dtend").isoformat() == "2026-11-01T13:00:00+00:00"
    assert all(not any(k in c for k in ("ATTENDEE", "ORGANIZER", "METHOD")) for c in parsed.walk())
    with pytest.raises(FileExistsError):
        write_calendar(bundle, first)


def test_briefs_literal_source_answers_and_resources(inputs, tmp_path):
    bundle = inputs[0]
    paths = write_participant_briefs(bundle, tmp_path / "participants")
    text = paths[0].read_text()
    assert bundle["participants"][0]["learning_needs"] in html.unescape(text)
    assert "<script>" not in text and "$x$" not in text
    assert "not an assessment" in text and "https://example.org/methods" in html.unescape(text)
    with pytest.raises(FileExistsError):
        write_participant_briefs(bundle, tmp_path / "participants")


def _write_docx(path: Path, *paragraphs: str) -> None:
    body = "".join(f"<w:p><w:r><w:t>{html.escape(text)}</w:t></w:r></w:p>" for text in paragraphs)
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body>{body}</w:body></w:document>",
        )
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        archive.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/></Relationships>',
        )


def _write_render_manifest(bundle: PublicBundle, root: Path, *formats: str) -> Path:
    outputs = {}
    for kind in formats:
        path = root / f"book.{kind}"
        outputs[kind] = {
            "path": str(path),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    manifest = root / "render_manifest.json"
    manifest.write_text(
        json.dumps({"schema_version": 1, "bundle_sha256": content_hash(bundle), "outputs": outputs})
    )
    return manifest


def test_stage_manifest_allowlist_and_real_docx(inputs, tmp_path):
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    write_calendar(inputs[0], artifacts / "program.ics", generated_at=NOW)
    write_participant_briefs(inputs[0], artifacts / "participants")
    _write_docx(artifacts / "book.docx", "Synthetic public abstract")
    _write_render_manifest(inputs[0], artifacts, "docx")
    (artifacts / "private.json").write_text('{"email":"private@example.org"}')
    index = write_artifact_index(inputs[0], artifacts)
    index_files = json.loads(index.read_text())["files"]
    assert "private.json" not in index_files
    assert "render_manifest.json" not in index_files
    output = tmp_path / "public"
    assert stage(inputs, output, artifacts_dir=artifacts) == output / "program.json"
    assert verify_public_tree(output) == inputs[0]
    assert not (output / "private.json").exists()
    assert not (output / "render_manifest.json").exists()
    assert (output / "book.docx").read_bytes() == (artifacts / "book.docx").read_bytes()
    assert "synthetic-private" not in (output / "publication.json").read_text()
    with pytest.raises(FileExistsError):
        stage(inputs, output, artifacts_dir=artifacts)


@pytest.mark.parametrize("fault", ["missing", "malformed", "missing_output", "wrong_digest"])
def test_invalid_book_binding_blocks_indexing_and_staging(inputs, tmp_path, fault):
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    _write_docx(artifacts / "book.docx", "Synthetic public abstract")
    manifest = _write_render_manifest(inputs[0], artifacts, "docx")
    index = write_artifact_index(inputs[0], artifacts)
    if fault == "missing":
        manifest.unlink()
    elif fault == "malformed":
        manifest.write_text("{")
    else:
        receipt = json.loads(manifest.read_text())
        if fault == "missing_output":
            del receipt["outputs"]["docx"]
        else:
            receipt["outputs"]["docx"]["sha256"] = "0" * 64
        manifest.write_text(json.dumps(receipt))

    with pytest.raises(PublicationError, match="(?i)book render manifest"):
        stage(inputs, tmp_path / "public", artifacts_dir=artifacts)
    assert not (tmp_path / "public").exists()
    index.unlink()
    with pytest.raises(PublicationError, match="(?i)book render manifest"):
        write_artifact_index(inputs[0], artifacts)
    assert not index.exists()


@pytest.mark.parametrize(
    "fault", ["noapply", "snapshot", "bundle", "ledger", "stale", "future", "consent", "text"]
)
def test_rejection_before_output(inputs, tmp_path, fault):
    bundle, snapshot, ledger = inputs
    if fault == "snapshot":
        snapshot["tables"]["participants"]["rows"][0]["rowId"] = "modified"
    elif fault == "bundle":
        bundle["participants"][0]["background"] = "forged"
    elif fault == "ledger":
        ledger["included"][0]["approval"] = "forged"
    elif fault in ("stale", "future"):
        snapshot["observed_at"] = (
            "2026-10-25T12:00:00Z" if fault == "stale" else "2026-10-26T12:06:00Z"
        )
        ledger["snapshot_sha256"] = content_hash(snapshot)
    elif fault == "consent":
        snapshot["tables"]["participants"]["rows"][0]["values"]["c-share_publicly"]["value"] = "No"
        ledger["snapshot_sha256"] = content_hash(snapshot)
    elif fault == "text":
        bundle["participants"][0]["background"] = "forged"
        ledger["public_sha256"] = content_hash(bundle)
    with pytest.raises(PublicationError):
        stage_public(
            bundle, snapshot, ledger, tmp_path / "rejected", apply=fault != "noapply", as_of=NOW
        )
    assert not (tmp_path / "rejected").exists()


@pytest.mark.parametrize(
    "fault", ["extra", "hidden", "modified", "symlink", "directory", "manifest"]
)
def test_tree_rejects_private_and_altered_entries(inputs, tmp_path, fault):
    output = tmp_path / "public"
    stage(inputs, output)
    if fault in ("extra", "hidden"):
        (output / (".env" if fault == "hidden" else "private.json")).write_text("private")
    elif fault == "modified":
        (output / "program.json").write_text("{}")
    elif fault == "symlink":
        (output / "leak").symlink_to(tmp_path)
    elif fault == "directory":
        (output / "private").mkdir()
    else:
        manifest = json.loads((output / "publication.json").read_text())
        manifest["files"]["../outside"] = "0" * 64
        (output / "publication.json").write_text(json.dumps(manifest))
    with pytest.raises(PublicationError):
        verify_public_tree(output)


def test_modified_artifact_is_rejected_before_staging(inputs, tmp_path):
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    briefs = write_participant_briefs(inputs[0], artifacts / "participants")
    write_artifact_index(inputs[0], artifacts)
    briefs[0].write_text("altered")
    with pytest.raises(PublicationError, match="Artifact digest mismatch"):
        stage(inputs, tmp_path / "altered", artifacts_dir=artifacts)
    assert not (tmp_path / "altered").exists()


def test_consent_withdrawal_rebuild_excludes_stale_brief_book_and_links(inputs, tmp_path):
    base, snapshot, _ = inputs
    table = snapshot["tables"]["participants"]
    consenting = table["rows"][0]
    consenting["values"]["c-background"] = {"value": "Synthetic withdrawal marker"}
    withheld = copy.deepcopy(consenting)
    withheld["rowId"] = "withheld-private-row"
    withheld_name = "Synthetic Withheld Learner"
    withheld_affiliation = "Synthetic Withheld Lab"
    withheld_id = public_id("person", withheld_name.casefold())
    withheld["values"].update(
        {
            "c-name": {"value": withheld_name},
            "c-affiliations": {"value": withheld_affiliation},
            "c-background": {"value": "Synthetic withheld marker"},
            "c-share_publicly": {"value": "No"},
        }
    )
    table["rows"].append(withheld)
    table["totalRows"] = 2
    snapshot["tables"]["presentations"]["rows"][0]["values"]["c-abstract"] = {"value": ""}

    # Flipping consent alone makes this registration publishable.
    withheld["values"]["c-share_publicly"]["value"] = "Yes"
    eligible, _ = project_snapshot(snapshot, base["event"], base["resources"])
    assert withheld_id in {item["id"] for item in eligible["participants"]}
    withheld["values"]["c-share_publicly"]["value"] = "No"

    before, before_ledger = project_snapshot(snapshot, base["event"], base["resources"])
    (person,) = before["participants"]
    brief = f"participants/{person['id']}.md"
    download = f"downloads/{brief}"
    book = "book.docx"
    book_download = f"downloads/{book}"
    pending = "No program abstract has been published for this presentation yet."

    def rebuild(label, bundle, ledger, *, book_paragraphs, stale_brief=None):
        workspace = tmp_path / label
        artifacts = workspace / "artifacts"
        artifacts.mkdir(parents=True)
        write_dossiers(bundle, artifacts / "dossiers")
        write_calendar(bundle, artifacts / "program.ics", generated_at=NOW)
        write_participant_briefs(bundle, artifacts / "participants")
        if stale_brief is not None:
            (artifacts / brief).write_bytes(stale_brief)
        _write_docx(artifacts / book, *book_paragraphs)
        _write_render_manifest(bundle, artifacts, "docx")
        write_artifact_index(bundle, artifacts)
        public = workspace / "public"
        stage((bundle, snapshot, ledger), public, artifacts_dir=artifacts)
        site = workspace / "site"
        build_site(verify_public_tree(public), site, assets_dir=public, artifacts_dir=public)
        return artifacts, public, site

    old_artifacts, old_public, old_site = rebuild(
        "before",
        before,
        before_ledger,
        book_paragraphs=("Synthetic program book", person["name"], person["background"]),
    )
    assert person["name"] == consenting["values"]["c-name"]["value"]
    old_html = (old_site / "index.html").read_text()
    assert f'id="participant-{person["id"]}"' in old_html
    assert f'href="{download}"' in old_html and person["background"] in old_html
    old_brief = (old_public / brief).read_bytes()
    assert person["background"].encode() in old_brief
    assert (old_site / download).read_bytes() == old_brief
    assert f'href="{book_download}"' in old_html
    old_book = (old_public / book).read_bytes()
    assert (old_site / book_download).read_bytes() == old_book
    with zipfile.ZipFile(old_site / book_download) as archive:
        body = archive.read("word/document.xml")
    assert person["name"].encode() in body and person["background"].encode() in body

    consenting["values"]["c-share_publicly"]["value"] = "No"
    revised, revised_ledger = project_snapshot(snapshot, base["event"], base["resources"])
    rejected = tmp_path / "rejected"
    with pytest.raises(PublicationError, match="Artifact index is not bound to this bundle"):
        stage((revised, snapshot, revised_ledger), rejected, artifacts_dir=old_artifacts)
    assert not rejected.exists()

    retained = tmp_path / "retained"
    retained.mkdir()
    (retained / book).write_bytes(old_book)
    receipt = "render_manifest.json"
    old_receipt = (old_artifacts / receipt).read_bytes()
    (retained / receipt).write_bytes(old_receipt)
    with pytest.raises(PublicationError, match="Book render manifest is not bound to this bundle"):
        write_artifact_index(revised, retained)
    assert not (retained / "artifact_index.json").exists()
    assert (retained / book).read_bytes() == old_book
    assert (retained / receipt).read_bytes() == old_receipt

    artifacts, public, site = rebuild(
        "after",
        revised,
        revised_ledger,
        book_paragraphs=("Synthetic program book", pending),
        stale_brief=old_brief,
    )
    assert (artifacts / brief).read_bytes() == (old_public / brief).read_bytes() == old_brief
    assert brief not in json.loads((artifacts / "artifact_index.json").read_text())["files"]
    assert not (public / brief).exists() and not (site / download).exists()
    new_html = (site / "index.html").read_text()
    assert f'href="{download}"' not in new_html
    assert f'href="{book_download}"' in new_html
    assert (public / book).read_bytes() == (site / book_download).read_bytes() != old_book

    for roots, forbidden in (
        (
            (old_public, old_site, public, site),
            (withheld_name, withheld_affiliation, withheld_id),
        ),
        ((public, site), (person["id"], person["name"], person["background"])),
    ):
        tokens = tuple(token.encode() for token in forbidden)
        for root in roots:
            for path in root.rglob("*"):
                name = path.relative_to(root).as_posix().encode()
                assert not any(token in name for token in tokens), path
                if path.is_file():
                    if path.suffix == ".docx":
                        with zipfile.ZipFile(path) as archive:
                            payload = archive.read("word/document.xml")
                    else:
                        payload = path.read_bytes()
                    assert not any(token in payload for token in tokens), path

    for tree, preview in ((old_public, old_site), (public, site)):
        (talk,) = json.loads((tree / "program.json").read_text())["presentations"]
        assert talk["abstract"] == ""
        dossier = f"dossiers/{talk['id']}.md"
        assert pending in (tree / dossier).read_text()
        assert pending in (preview / "downloads" / dossier).read_text()
        assert pending in (preview / "index.html").read_text()
        discovery = json.loads((preview / "search-index.json").read_text())
        (entry,) = [item for item in discovery["entries"] if item["kind"] == "presentation"]
        assert entry["id"] == talk["id"] and entry["text"] == ""
        downloaded_calendar = (preview / "downloads/program.ics").read_bytes()
        assert downloaded_calendar == (tree / "program.ics").read_bytes()

    calendar = (public / "program.ics").read_bytes()
    assert calendar == (old_public / "program.ics").read_bytes()
    (session,) = Calendar.from_ical(calendar).walk("VEVENT")
    assert session.decoded("dtstart").isoformat() == "2026-11-01T12:00:00+00:00"

    # This review stays separate from both public trees; it does not decide why a record vanished.
    review = review_update(old_public, public)
    assert review["participant_removals_require_review"] is True
    assert review["records"]["participants"]["removed"] == [
        {"id": person["id"], "name": person["name"]}
    ]
    assert review["artifacts"] == {"added": [], "removed": [brief], "changed": [book]}


@pytest.mark.parametrize("fault", ["none", "metadata", "sha", "origin", "symlink"])
def test_real_portrait_validation(inputs, tmp_path, fault):
    bundle, snapshot, ledger = inputs
    url = "https://codahosted.io/docs/synthetic-public/blobs/portrait"
    if fault == "origin":
        url = "https://example.org/private-portrait"
    snapshot["tables"]["presentations"]["rows"][0]["values"]["c-pictures"]["value"] = [{"url": url}]
    bundle, ledger = project_snapshot(snapshot, bundle["event"], bundle["resources"])
    assets = tmp_path / "assets" / "portraits"
    assets.mkdir(parents=True)
    metadata = PngImagePlugin.PngInfo()
    if fault == "metadata":
        metadata.add_text("Contact", "private@example.org")
    Image.new("RGB", (8, 8), "blue").save(assets / "portrait.png", pnginfo=metadata)
    raw = (assets / "portrait.png").read_bytes()
    bundle["presentations"][0]["pictures"] = [
        {
            "path": "assets/portraits/portrait.png",
            "sha256": hashlib.sha256(raw).hexdigest(),
            "alt": "Synthetic portrait",
        }
    ]
    if fault == "sha":
        bundle["presentations"][0]["pictures"][0]["sha256"] = "0" * 64
    if fault == "symlink":
        (assets / "portrait.png").rename(assets / "original.png")
        (assets / "portrait.png").symlink_to(assets / "original.png")
    ledger["public_sha256"] = content_hash(bundle)
    if fault == "none":
        stage((bundle, snapshot, ledger), tmp_path / "public", assets_dir=tmp_path)
        assert verify_public_tree(tmp_path / "public") == bundle
    else:
        with pytest.raises(PublicationError):
            stage((bundle, snapshot, ledger), tmp_path / "public", assets_dir=tmp_path)
        assert not (tmp_path / "public").exists()


@pytest.mark.parametrize(
    "fault", ["private", "symlink", "traversal", "wrong_bundle", "bad_pdf", "bad_zip"]
)
def test_artifact_boundaries(inputs, tmp_path, fault):
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    if fault == "private":
        (artifacts / "program.ics").write_text("private@example.org")
    elif fault == "symlink":
        (tmp_path / "outside").write_text("private")
        (artifacts / "program.ics").symlink_to(tmp_path / "outside")
    elif fault == "bad_pdf":
        (artifacts / "book.pdf").write_text("not a PDF")
        _write_render_manifest(inputs[0], artifacts, "pdf")
    elif fault == "bad_zip":
        (artifacts / "book.docx").write_text("not a ZIP")
        _write_render_manifest(inputs[0], artifacts, "docx")
    if fault in {"private", "symlink", "bad_pdf", "bad_zip"}:
        with pytest.raises(PublicationError):
            write_artifact_index(inputs[0], artifacts)
        assert not (artifacts / "artifact_index.json").exists()
    else:
        path = write_artifact_index(inputs[0], artifacts)
        index = json.loads(path.read_text())
        if fault == "traversal":
            index["files"]["../private.json"] = "0" * 64
        else:
            index["bundle_sha256"] = "0" * 64
        path.write_text(json.dumps(index))
        with pytest.raises(PublicationError):
            stage(inputs, tmp_path / "public", artifacts_dir=artifacts)
        assert not (tmp_path / "public").exists()


@pytest.mark.parametrize(
    "fault",
    ["none", "url_hash", "index", "reason", "duplicate", "missing_receipt", "projection_warning"],
)
def test_explicit_portrait_omission_receipt(inputs, tmp_path, fault):
    bundle, snapshot, ledger = inputs
    url = "https://codahosted.io/docs/synthetic-public/blobs/withheld"
    snapshot["tables"]["presentations"]["rows"][0]["values"]["c-pictures"]["value"] = [{"url": url}]
    bundle, ledger = project_snapshot(snapshot, bundle["event"], bundle["resources"])
    warning = {
        "kind": "portrait",
        "public_id": bundle["presentations"][0]["id"],
        "attachment_index": 0,
        "reason": "HTTPError",
        "source_url_sha256": hashlib.sha256(url.encode()).hexdigest(),
    }
    if fault == "url_hash":
        warning["source_url_sha256"] = "0" * 64
    elif fault == "index":
        warning["attachment_index"] = 1
    elif fault == "reason":
        warning["reason"] = "IgnoreEverything"
    ledger["warnings"].append(warning)
    ledger["portrait_count"] = 0
    if fault == "duplicate":
        ledger["warnings"].append(dict(warning))
    elif fault == "missing_receipt":
        ledger["warnings"] = []
    elif fault == "projection_warning":
        ledger["warnings"].insert(0, {"kind": "participant", "reason": "forged"})
    if fault == "none":
        stage((bundle, snapshot, ledger), tmp_path / "public")
        assert verify_public_tree(tmp_path / "public") == bundle
        assert len(bundle["presentations"]) == len(bundle["participants"]) == 1
    else:
        with pytest.raises(PublicationError):
            stage((bundle, snapshot, ledger), tmp_path / "public")
        assert not (tmp_path / "public").exists()


def pdf_fixture(
    *,
    text="Approved synthetic abstract.",
    metadata="Public book",
    uri="https://example.org/program",
    annotation="Public reference",
    catalog_extra="",
    action=None,
    xmp=None,
):
    """Create a real one-page PDF with byte-accurate xref and a Helvetica text stream."""

    def literal(value):
        return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    stream = f"BT /F1 12 Tf 72 720 Td ({literal(text)}) Tj ET".encode("ascii")
    action = action or f"<< /S /URI /URI ({literal(uri)}) >>"
    objects = [
        f"<< /Type /Catalog /Pages 2 0 R {catalog_extra} {'/Metadata 8 0 R' if xmp else ''} >>".encode(),
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R /Annots [7 0 R] >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        f"<< /Title ({literal(metadata)}) >>".encode(),
        f"<< /Type /Annot /Subtype /Link /Rect [72 700 300 720] /Contents ({literal(annotation)}) /A {action} >>".encode(),
    ]
    if xmp:
        payload = xmp.encode()
        objects.append(
            b"<< /Type /Metadata /Subtype /XML /Length "
            + str(len(payload)).encode()
            + b" >>\nstream\n"
            + payload
            + b"\nendstream"
        )
    result = bytearray(b"%PDF-1.7\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(result))
        result.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(result)
    result.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        result.extend(f"{offset:010d} 00000 n \n".encode())
    result.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 6 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(result)


def test_pdf_real_parse_public_text_links_and_metadata(inputs, tmp_path):
    from pypdf import PdfReader

    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    raw = pdf_fixture()
    (artifacts / "book.pdf").write_bytes(raw)
    parsed = PdfReader(artifacts / "book.pdf", strict=True)
    assert parsed.pages[0].extract_text() == "Approved synthetic abstract."
    assert parsed.metadata.title == "Public book"
    _write_render_manifest(inputs[0], artifacts, "pdf")
    index = write_artifact_index(inputs[0], artifacts)
    assert json.loads(index.read_text())["files"]["book.pdf"] == hashlib.sha256(raw).hexdigest()
    stage(inputs, tmp_path / "public", artifacts_dir=artifacts)
    assert verify_public_tree(tmp_path / "public") == inputs[0]


def test_pdf_page_without_indirect_reference_is_rejected(inputs, tmp_path):
    import io

    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    pages = writer.root_object["/Pages"]
    pages[NameObject("/Kids")] = ArrayObject([DictionaryObject(page)])
    output = io.BytesIO()
    writer.write(output)
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    (artifacts / "book.pdf").write_bytes(output.getvalue())
    _write_render_manifest(inputs[0], artifacts, "pdf")
    with pytest.raises(PublicationError, match="PDF page has no indirect reference"):
        write_artifact_index(inputs[0], artifacts)
    assert not (artifacts / "artifact_index.json").exists()


@pytest.mark.parametrize(
    "fault",
    [
        "email",
        "private_link",
        "metadata",
        "annotation",
        "uri_private",
        "uri_local",
        "uri_credential",
        "uri_http",
        "javascript",
        "open_action",
        "additional_action",
        "embedded_file",
        "launch",
        "remote_goto",
        "xmp",
        "fake_header_eof",
        "encrypted",
    ],
)
def test_pdf_rejects_private_content_and_active_features(inputs, tmp_path, fault):
    options = {}
    if fault == "email":
        options["text"] = "Private synthetic@example.org"
    elif fault == "private_link":
        options["text"] = "https://docs.google.com/document/d/private"
    elif fault == "metadata":
        options["metadata"] = "/Users/synthetic/private-book"
    elif fault == "annotation":
        options["annotation"] = "private@example.org"
    elif fault.startswith("uri_"):
        options["uri"] = {
            "uri_private": "https://coda.io/private",
            "uri_local": "https://127.0.0.1/private",
            "uri_credential": "https://example.org/?token=secret",
            "uri_http": "http://example.org",
        }[fault]
    elif fault == "javascript":
        options["catalog_extra"] = (
            "/Names << /JavaScript << /Names [(script) << /S /JavaScript /JS (alert) >>] >> >>"
        )
    elif fault == "open_action":
        options["catalog_extra"] = "/OpenAction << /S /JavaScript /JS (alert) >>"
    elif fault == "additional_action":
        options["catalog_extra"] = "/AA << /WC << /S /JavaScript /JS (alert) >> >>"
    elif fault == "embedded_file":
        options["catalog_extra"] = (
            "/Names << /EmbeddedFiles << /Names [(private.txt) << /Type /Filespec /F (private.txt) /EF << /F 5 0 R >> >>] >> >>"
        )
    elif fault == "launch":
        options["action"] = "<< /S /Launch /F (private.txt) >>"
    elif fault == "remote_goto":
        options["action"] = "<< /S /GoToR /F (private.pdf) /D [0 /Fit] >>"
    elif fault == "xmp":
        options["xmp"] = '<?xml version="1.0"?><metadata>private@example.org</metadata>'
    raw = pdf_fixture(**options)
    if fault == "fake_header_eof":
        raw = b"%PDF-1.7\nThis is not a real PDF.\n%%EOF\n"
    elif fault == "encrypted":
        import io

        from pypdf import PdfWriter

        writer = PdfWriter(clone_from=io.BytesIO(raw))
        writer.encrypt("synthetic-password")
        target = io.BytesIO()
        writer.write(target)
        raw = target.getvalue()
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    (artifacts / "book.pdf").write_bytes(raw)
    _write_render_manifest(inputs[0], artifacts, "pdf")
    with pytest.raises(PublicationError):
        write_artifact_index(inputs[0], artifacts)
    assert not (artifacts / "artifact_index.json").exists()


@pytest.mark.parametrize("view", ["[3 0 R /Fit]", "[3 0 R /FitB]"])
def test_pdf_initial_view_is_bounded_internal_destination(inputs, tmp_path, view):
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    (artifacts / "book.pdf").write_bytes(pdf_fixture(catalog_extra="/OpenAction " + view))
    _write_render_manifest(inputs[0], artifacts, "pdf")
    write_artifact_index(inputs[0], artifacts)
    stage(inputs, tmp_path / "public", artifacts_dir=artifacts)
    assert verify_public_tree(tmp_path / "public") == inputs[0]


@pytest.mark.parametrize(
    "view",
    [
        "<< /S /JavaScript /JS (alert) >>",
        "<< /S /URI /URI (https://example.org/) >>",
        "[4 0 R /Fit]",
        "[3 0 R /Fit 99]",
        "[3 0 R /Launch]",
        "[0 /Fit]",
    ],
)
def test_pdf_initial_view_rejects_actions_or_nonpage_destinations(inputs, tmp_path, view):
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    (artifacts / "book.pdf").write_bytes(pdf_fixture(catalog_extra="/OpenAction " + view))
    _write_render_manifest(inputs[0], artifacts, "pdf")
    with pytest.raises(PublicationError):
        write_artifact_index(inputs[0], artifacts)


def test_snapshot_stamp_bound_to_source_capture(inputs, tmp_path):
    bundle, snapshot, _ = inputs
    event = {**bundle["event"], "snapshot_date_utc": "2026-10-25"}
    projected, ledger = project_snapshot(snapshot, event, bundle["resources"])
    with pytest.raises(PublicationError, match="Snapshot date"):
        stage((projected, snapshot, ledger), tmp_path / "rejected-date")
    assert not (tmp_path / "rejected-date").exists()


def test_snapshot_stamp_accepts_matching_utc_day(inputs, tmp_path):
    bundle, snapshot, _ = inputs
    snapshot["observed_at"] = "2026-10-26T01:30:00Z"
    event = {**bundle["event"], "snapshot_date_utc": "2026-10-26"}
    projected, ledger = project_snapshot(snapshot, event, bundle["resources"])
    destination = tmp_path / "matching-date"
    stage_public(projected, snapshot, ledger, destination, apply=True, as_of="2026-10-26T01:30:01Z")
    assert verify_public_tree(destination)["event"]["snapshot_date_utc"] == "2026-10-26"


def test_snapshot_capture_retains_explicit_utc_contract(inputs, tmp_path):
    bundle, snapshot, _ = inputs
    snapshot["observed_at"] = "2026-10-25T23:30:00-02:00"
    event = {**bundle["event"], "snapshot_date_utc": "2026-10-26"}
    projected, ledger = project_snapshot(snapshot, event, bundle["resources"])
    with pytest.raises(PublicationError, match="Expected explicit UTC timestamp"):
        stage_public(
            projected,
            snapshot,
            ledger,
            tmp_path / "non-utc-capture",
            apply=True,
            as_of="2026-10-26T01:30:01Z",
        )


@pytest.mark.parametrize("fault", ["missing", "null", "nontext"])
def test_snapshot_capture_requires_string_timestamp_before_output(inputs, tmp_path, fault):
    bundle, snapshot, ledger = inputs
    if fault == "missing":
        del snapshot["observed_at"]
    else:
        snapshot["observed_at"] = None if fault == "null" else b"2026-10-26T12:00:00Z"
    output = tmp_path / "rejected-timestamp"
    with pytest.raises(PublicationError, match="Expected explicit UTC timestamp"):
        stage_public(bundle, snapshot, ledger, output, apply=True, as_of=NOW)
    assert not output.exists()
