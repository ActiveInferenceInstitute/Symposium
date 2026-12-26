"""Coverage-threshold consistency and docs measurement provenance checks."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load_script(name: str):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"{name}_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def docs_check():
    return _load_script("check_docs")


def _write_fixture(root: Path, threshold: str = "90.01") -> None:
    (root / "pyproject.toml").write_text(
        f"[tool.coverage.report]\nfail_under = {threshold}\n", encoding="utf-8"
    )
    documents = {
        "README.md": (
            "<!-- The coverage regression gate is 80%. -->\n"
            f"The coverage regression gate is {threshold}%.\n"
        ),
        "AGENTS.md": (
            f"`pytest` enforces the {threshold}% coverage gate declared in `pyproject.toml`.\n"
            f"- Coverage regression gate: `fail_under = {threshold}` with `precision = 2`.\n"
        ),
        "docs/development/development.md": (
            f"The coverage guard is `fail_under = {threshold}` with `precision = 2`.\n"
        ),
        "tests/README.md": (
            "```bash\n"
            f"./gate.sh test         # full suite with the {threshold}% coverage gate\n"
            "```\n"
            f"enables a {threshold}%\nregression floor with two-decimal reporting precision.\n"
        ),
        "TODO.md": (
            "## Environment prerequisites — resolved 2026-11-12\n\n"
            "- [x] `./gate.sh test` (the full suite with the\n"
            "  80% coverage gate) passed in this checkout.\n"
        ),
    }
    for relative, text in documents.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def test_coverage_threshold_matches_pyproject(docs_check, monkeypatch, tmp_path):
    _write_fixture(tmp_path)
    monkeypatch.setattr(docs_check, "ROOT", tmp_path)

    assert docs_check.check_coverage_threshold() == []


def test_coverage_threshold_reports_divergent_docs(docs_check, monkeypatch, tmp_path):
    _write_fixture(tmp_path)
    (tmp_path / "README.md").write_text("The coverage regression gate is 80%.\n", encoding="utf-8")
    monkeypatch.setattr(docs_check, "ROOT", tmp_path)

    problems = docs_check.check_coverage_threshold()

    assert len(problems) == 1
    assert "README.md" in problems[0]
    assert "80%" in problems[0]
    assert "90.01" in problems[0]


def test_coverage_threshold_reports_missing_statement(docs_check, monkeypatch, tmp_path):
    _write_fixture(tmp_path)
    (tmp_path / "AGENTS.md").write_text("No threshold here.\n", encoding="utf-8")
    monkeypatch.setattr(docs_check, "ROOT", tmp_path)

    problems = docs_check.check_coverage_threshold()

    assert len(problems) == 2
    assert all("AGENTS.md: missing coverage threshold statement" in p for p in problems)


def test_coverage_threshold_ignores_commented_out_statement(docs_check, monkeypatch, tmp_path):
    _write_fixture(tmp_path)
    (tmp_path / "README.md").write_text(
        "<!--\nThe coverage regression gate is 90.01%.\n-->\n", encoding="utf-8"
    )
    monkeypatch.setattr(docs_check, "ROOT", tmp_path)

    problems = docs_check.check_coverage_threshold()

    assert len(problems) == 1
    assert problems[0].startswith("README.md: missing coverage threshold statement")


@pytest.mark.parametrize(
    "text, visible",
    [
        (r"\` <!-- The coverage regression gate is 90.01%. ` -->", False),
        ("`literal <!--\nmarker` The coverage regression gate is 90.01%.", True),
        ("`literal <!--\n```marker` The coverage regression gate is 90.01%.", True),
        ("`orphan\n\n<!-- The coverage regression gate is 90.01%. ` -->", False),
    ],
)
def test_threshold_visibility_with_inline_code(docs_check, monkeypatch, tmp_path, text, visible):
    _write_fixture(tmp_path)
    (tmp_path / "README.md").write_text(text, encoding="utf-8")
    monkeypatch.setattr(docs_check, "ROOT", tmp_path)

    problems = docs_check.check_coverage_threshold()

    if visible:
        assert problems == []
    else:
        assert len(problems) == 1
        assert problems[0].startswith("README.md: missing coverage threshold statement")


@pytest.mark.parametrize("prefix", ["", "A paragraph with unmatched ticks ```\n"])
def test_coverage_threshold_keeps_literal_comment_markers_in_fences(
    docs_check, monkeypatch, tmp_path, prefix
):
    _write_fixture(tmp_path)
    (tmp_path / "tests" / "README.md").write_text(
        "<!--\n```bash\n./gate.sh test # full suite with the 80% coverage gate\n```\n-->\n"
        f"{prefix}```bash\n"
        "printf '%s\\n' '<!--'\n"
        "./gate.sh test # full suite with the 90.01% coverage gate\n"
        "printf '%s\\n' '-->'\n"
        "```\n"
        "enables a 90.01% regression floor with two-decimal reporting precision.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(docs_check, "ROOT", tmp_path)

    assert docs_check.check_coverage_threshold() == []


def test_gate_measurements_preserve_docs_note_scope():
    gate_metrics = _load_script("gate_metrics")
    legacy_arm = {"arm": "docs", "status": "pass", "seconds": 0.27, "notes": ""}
    legacy = {
        "arms": [legacy_arm],
        "timestamp": "2026-11-12 13:13 UTC",
        "commit": "b43415b",
        "host": "macOS-27.0.1-arm64-arm-64bit",
        "python": "3.12.16",
        "uv": "0.13.7",
    }
    modern_notes = "relative links, docs index, gate-arm list, coverage threshold"
    modern = {**legacy, "arms": [{**legacy_arm, "notes": modern_notes}]}
    legacy_row = "| `docs` | pass | 0.27 | relative links, docs index, gate-arm list |"
    modern_row = f"| `docs` | pass | 0.27 | {modern_notes} |"

    legacy_current, _ = gate_metrics.render([legacy]).split("## History", 1)
    current, history = gate_metrics.render([legacy, modern]).split("## History", 1)

    assert legacy_row in legacy_current.splitlines()
    assert modern_row in current.splitlines()
    assert legacy_row in history.splitlines()
