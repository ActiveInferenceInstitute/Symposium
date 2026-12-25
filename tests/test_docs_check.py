"""Coverage-threshold consistency check in scripts/check_docs.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_docs.py"


@pytest.fixture
def docs_check():
    spec = importlib.util.spec_from_file_location("check_docs_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_fixture(root: Path, threshold: str = "90.01") -> None:
    (root / "pyproject.toml").write_text(
        f"[tool.coverage.report]\nfail_under = {threshold}\n", encoding="utf-8"
    )
    documents = {
        "README.md": f"The coverage regression gate is {threshold}%.\n",
        "AGENTS.md": (
            f"`pytest` enforces the {threshold}% coverage gate declared in `pyproject.toml`.\n"
            f"- Coverage regression gate: `fail_under = {threshold}` with `precision = 2`.\n"
        ),
        "docs/development/development.md": (
            f"The coverage guard is `fail_under = {threshold}` with `precision = 2`.\n"
        ),
        "tests/README.md": (
            f"./gate.sh test         # full suite with the {threshold}% coverage gate\n"
            f"enables a {threshold}%\nregression floor with two-decimal reporting precision.\n"
        ),
        "TODO.md": (
            "- [x] `./gate.sh test` (the full suite with the\n"
            f"  {threshold}% coverage gate) passed in this checkout.\n"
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
