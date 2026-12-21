"""Check the optional typing environment against installable project versions."""

import json
import tomllib
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]


def test_qualified_typing_versions_satisfy_project_requirements() -> None:
    """A diagnostic pin must still be allowed by the project's dependency range."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    bindings = json.loads((ROOT / "typings/bindings.json").read_text(encoding="utf-8"))
    versions = {canonicalize_name(k): v for k, v in bindings["versions"].items()}

    requirements = project["dependencies"] + project["optional-dependencies"]["dev"]
    for requirement in map(Requirement, requirements):
        version = versions.get(canonicalize_name(requirement.name))
        if version is not None:
            assert version in requirement.specifier, (
                f"Typing pin {requirement.name}=={version} conflicts with {requirement}. "
                "Review the API and requalify the binding."
            )
