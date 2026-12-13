"""Verify study prompts against the real approved program without copying profiles."""

import hashlib
import json
from pathlib import Path

from symposium.organizing.publication import verify_public_tree

ROOT = Path(__file__).resolve().parents[1]


def test_education_pointer_and_source_schema_match():
    pointer = json.loads((ROOT / "education-contract.json").read_text())
    assert pointer == {
        "contract": "education-contract/v1",
        "schema_sha256": "3084b75c8421fa518119d73838957f2156dede6680c42ed56e5e963b60a867c8",
        "bundles": ["specs/education/program-methods.json"],
    }
    assert (
        hashlib.sha256((ROOT / "specs/education/schema.json").read_bytes()).hexdigest()
        == pointer["schema_sha256"]
    )


def test_study_prompts_cover_exact_public_sessions_and_no_implied_requirements():
    program = verify_public_tree(ROOT / "data/public/2026")
    bundle = json.loads((ROOT / "specs/education/program-methods.json").read_text())
    assert set(bundle) == {"schema", "provenance", "units", "prerequisite_edges", "glossary"}
    assert bundle["schema"] == "education-contract/v1"
    assert bundle["provenance"] == {"repository": "ActiveInferenceInstitute/Symposium"}
    assert bundle["prerequisite_edges"] == [] and bundle["glossary"] == []
    assert len(bundle["units"]) == len(program["sessions"]) > 0
    statements = set()
    for session, unit in zip(program["sessions"], bundle["units"], strict=True):
        assert set(unit) == {"unit_id", "title", "source_path", "objectives", "prerequisites"}
        assert unit["unit_id"] == session["id"]
        assert unit["title"] == session["title"]
        assert unit["source_path"] == "data/public/2026/program.json"
        assert unit["prerequisites"] == []
        (objective,) = unit["objectives"]
        assert set(objective) == {"objective_id", "statement"}
        assert objective["objective_id"] == "study-task"
        statement = objective["statement"]
        assert len(statement.split()) >= 8 and statement != unit["title"]
        assert statement not in statements
        statements.add(statement)
