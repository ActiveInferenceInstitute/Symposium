"""Fail-closed behaviour of scripts/gnn_conformance.py without the GNN package.

The real parser lives in an isolated gate environment, so these tests inject minimal
stand-ins for the ``gnn`` modules the script imports lazily.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import types
import urllib.response
from email.message import Message
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "gnn_conformance.py"
PINNED_VERSION = json.loads((ROOT / ".github" / "gnn-pin.json").read_text(encoding="utf-8"))[
    "tag"
].removeprefix("v")


@pytest.fixture
def conformance(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("GNN_TAG_STORE", raising=False)
    spec = importlib.util.spec_from_file_location("gnn_conformance_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _install_fake_gnn(
    monkeypatch: pytest.MonkeyPatch, outcome: object, *, version: str = PINNED_VERSION
) -> list[dict]:
    syntax_calls: list[dict] = []

    class FakeChecker:
        def validate_gnn_files(self, model_dir, output_dir):
            return outcome

    def validate_gnn_syntax(text, **kwargs):
        syntax_calls.append(kwargs)
        return True, []

    def parse_gnn_formal(path):
        return types.SimpleNamespace(parse_errors=[])

    gnn = types.ModuleType("gnn")
    gnn.__version__ = version
    modules = {
        "gnn": gnn,
        "gnn.parsers": types.ModuleType("gnn.parsers"),
        "gnn.parsers.basic": types.SimpleNamespace(
            parse_gnn_formal=parse_gnn_formal, validate_gnn_syntax=validate_gnn_syntax
        ),
        "gnn.type_checker": types.SimpleNamespace(GNNTypeChecker=FakeChecker),
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    return syntax_calls


# 2 is the sentinel the original ``not`` check let through; 1 is truthy and equal to
# True, so only an identity check rejects it. Both are covered.
@pytest.mark.parametrize("outcome", [2, 1, False, None, 0])
def test_type_checker_non_true_outcome_fails(conformance, monkeypatch, tmp_path, outcome):
    _install_fake_gnn(monkeypatch, outcome)
    sketch = tmp_path / "a.gnn.md"
    sketch.write_text("# model\n", encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        conformance.type_check([sketch], out)
    assert f"returned {outcome!r}" in str(excinfo.value)


def test_type_checker_true_passes(conformance, monkeypatch, tmp_path):
    _install_fake_gnn(monkeypatch, True)
    sketch = tmp_path / "a.gnn.md"
    sketch.write_text("# model\n", encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    conformance.type_check([sketch], out)


def test_syntax_check_treats_text_as_content(conformance, monkeypatch, tmp_path):
    calls = _install_fake_gnn(monkeypatch, True)
    sketch = tmp_path / "a.gnn.md"
    sketch.write_text("# model\n", encoding="utf-8")
    conformance.check_parsed(sketch)
    assert calls == [{"is_content": True}]


def _patch_exemplar_download(
    conformance, monkeypatch: pytest.MonkeyPatch, *, length: int | None = None
) -> list[tuple[str, float | None]]:
    """Serve synthetic exemplar content in place of the network download."""
    downloads: list[tuple[str, float | None]] = []

    def urlopen(url, timeout=None):
        downloads.append((url, timeout))
        headers = Message()
        if length is not None:
            headers["Content-Length"] = str(length)
        return urllib.response.addinfourl(io.BytesIO(b"# exemplar\n"), headers, url)

    request = types.SimpleNamespace(urlopen=urlopen)
    monkeypatch.setattr(conformance, "urllib", types.SimpleNamespace(request=request))
    return downloads


def test_main_labels_repository_content_receipt(conformance, monkeypatch, tmp_path, capsys):
    _install_fake_gnn(monkeypatch, True)
    monkeypatch.setattr(conformance, "ROOT", tmp_path)
    (tmp_path / "one.gnn.md").write_text("# model\n", encoding="utf-8")
    (tmp_path / "two.gnn.md").write_text("# model\n", encoding="utf-8")

    assert conformance.main() == 0

    receipt = json.loads(capsys.readouterr().out)
    assert (receipt["source"], receipt["result"]) == ("repository", "repository-content-passed")
    assert receipt["models"] == 2
    assert receipt["gnn-version"] == PINNED_VERSION


def test_main_labels_pinned_exemplar_baseline_receipt(conformance, monkeypatch, tmp_path, capsys):
    _install_fake_gnn(monkeypatch, True)
    monkeypatch.setattr(conformance, "ROOT", tmp_path)
    downloads = _patch_exemplar_download(conformance, monkeypatch)

    assert conformance.main() == 0

    receipt = json.loads(capsys.readouterr().out)
    assert (receipt["source"], receipt["result"]) == (
        "pinned-exemplar",
        "pinned-exemplar-baseline-passed",
    )
    assert receipt["models"] == 1
    assert receipt["gnn-version"] == PINNED_VERSION
    assert len(downloads) == 1
    url, timeout = downloads[0]
    assert url.endswith(conformance.EXEMPLAR_PATH)
    assert conformance.load_pin()["revision"] in url
    assert timeout == conformance.DOWNLOAD_TIMEOUT_SECONDS
    assert timeout > 0


def test_short_exemplar_cannot_produce_a_passing_receipt(
    conformance, monkeypatch, tmp_path, capsys
):
    calls = _install_fake_gnn(monkeypatch, True)
    monkeypatch.setattr(conformance, "ROOT", tmp_path)
    _patch_exemplar_download(conformance, monkeypatch, length=20)

    with pytest.raises(SystemExit, match="received 11 bytes, expected 20"):
        conformance.main()

    assert calls == []
    assert capsys.readouterr().out == ""


def test_main_reports_exemplar_download_timeout(conformance, monkeypatch, tmp_path):
    _install_fake_gnn(monkeypatch, True)
    monkeypatch.setattr(conformance, "ROOT", tmp_path)

    def urlopen(url, timeout=None):
        raise TimeoutError("timed out")

    request = types.SimpleNamespace(urlopen=urlopen)
    monkeypatch.setattr(conformance, "urllib", types.SimpleNamespace(request=request))

    with pytest.raises(SystemExit) as excinfo:
        conformance.main()
    message = str(excinfo.value)
    assert "could not download pinned exemplar" in message
    assert str(conformance.DOWNLOAD_TIMEOUT_SECONDS) in message
    assert "timed out" in message


@pytest.fixture
def tagged_pin(conformance, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, str]:
    """A local release with a conflicting checkout and Git replacement blob."""
    store = tmp_path / "upstream"
    store.mkdir()

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
            cwd=store,
            env={
                "PATH": os.environ["PATH"],
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
            },
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=True,
            text=True,
            timeout=15,
        ).stdout.strip()

    pin = conformance.load_pin()
    model = store / conformance.EXEMPLAR_PATH
    model.parent.mkdir(parents=True)
    model.write_bytes(b"# committed\r\n")
    git("init", "--quiet", "--template=", "--object-format=sha1")
    git("add", "--", conformance.EXEMPLAR_PATH)
    git("commit", "-qm", "exemplar")
    git("tag", "-a", "-m", "release", pin["tag"])
    pin["revision"] = git("rev-parse", "HEAD")
    blob = git("rev-parse", f"HEAD:{conformance.EXEMPLAR_PATH}")
    model.write_bytes(b"# substituted\n")
    git("replace", blob, git("hash-object", "-w", conformance.EXEMPLAR_PATH))
    monkeypatch.setenv("GNN_TAG_STORE", str(store))
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "unrelated"))
    return pin


def test_store_reads_only_tagged_bytes(conformance, monkeypatch, tmp_path, tagged_pin, capsys):
    calls = _install_fake_gnn(monkeypatch, True)
    downloads = _patch_exemplar_download(conformance, monkeypatch)
    monkeypatch.setattr(conformance, "ROOT", tmp_path)
    monkeypatch.setattr(conformance, "load_pin", lambda: tagged_pin)

    def parse(path: Path) -> types.SimpleNamespace:
        assert path.read_bytes() == b"# committed\r\n"
        return types.SimpleNamespace(parse_errors=[])

    monkeypatch.setattr(sys.modules["gnn.parsers.basic"], "parse_gnn_formal", parse)
    assert conformance.main() == 0
    assert calls == [{"is_content": True}]
    assert downloads == []
    receipt = json.loads(capsys.readouterr().out)
    assert (receipt["source"], receipt["models"]) == ("pinned-exemplar", 1)


def test_stale_tag_never_downloads(conformance, monkeypatch, tmp_path, tagged_pin, capsys):
    calls = _install_fake_gnn(monkeypatch, True)
    downloads = _patch_exemplar_download(conformance, monkeypatch)
    monkeypatch.setattr(conformance, "ROOT", tmp_path)
    monkeypatch.setattr(conformance, "load_pin", lambda: {**tagged_pin, "revision": "0" * 40})
    with pytest.raises(SystemExit, match="does not resolve"):
        conformance.main()
    assert calls == downloads == []
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("store", ["", "relative/path", None])
def test_invalid_store_never_downloads(conformance, monkeypatch, tmp_path, store):
    _install_fake_gnn(monkeypatch, True)
    downloads = _patch_exemplar_download(conformance, monkeypatch)
    monkeypatch.setattr(conformance, "ROOT", tmp_path)
    monkeypatch.setenv("GNN_TAG_STORE", str(tmp_path) if store is None else store)
    with pytest.raises(SystemExit, match="GNN_TAG_STORE"):
        conformance.main()
    assert downloads == []


@pytest.mark.parametrize(
    ("field", "value"), [("repository", "other/fork"), ("revision", "HEAD"), ("tag", "v1^{}")]
)
def test_offline_rejects_invalid_pin(conformance, monkeypatch, tmp_path, field, value):
    monkeypatch.setenv("GNN_TAG_STORE", str(tmp_path))
    path = tmp_path / "pin.json"
    path.write_text(json.dumps({**conformance.load_pin(), field: value}), encoding="utf-8")
    with pytest.raises(SystemExit, match="GNN_TAG_STORE"):
        conformance.load_pin(path)
