"""Gate arms only require the environment they actually use."""

from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]


def test_site_arm_does_not_require_the_dev_tools():
    text = (PROJECT / "gate.sh").read_text(encoding="utf-8")
    assert 'site) require_package; "arm_site" ;;' in text
    assert "import pytest, ruff, symposium" in text
