"""Regression checks for the public Pages build."""

from pathlib import Path


def test_pages_installs_dev_dependencies_before_site_gate() -> None:
    """The site gate imports pytest and Ruff before it starts the renderer."""
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/pages.yml"
    lines = workflow.read_text(encoding="utf-8").splitlines()
    build = lines[lines.index("  build:") : lines.index("  deploy:")]
    commands = [
        line.strip()
        for line in build
        if line.lstrip().startswith(("run: uv sync ", "run: ./gate.sh site"))
    ]
    assert commands == [
        "run: uv sync --locked --extra dev --python 3.12",
        "run: ./gate.sh site",
    ]


def test_pages_requires_the_approved_main_revision_for_both_publication_steps() -> None:
    """Relevant main pushes must still verify, with no artifact upload or deployment."""
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/pages.yml"
    lines = workflow.read_text(encoding="utf-8").splitlines()
    dispatch = lines[lines.index("  workflow_dispatch:") : lines.index("permissions:")]
    assert "      approved_sha:" in dispatch
    assert "        required: true" in dispatch
    assert "        type: string" in dispatch
    assert not any(line.strip().startswith("default:") for line in dispatch)

    build = lines[lines.index("  build:") : lines.index("  deploy:")]
    deploy = lines[lines.index("  deploy:") :]
    main = "github.ref == 'refs/heads/main'"
    approved = (
        f"{main} && github.event_name == 'workflow_dispatch' && inputs.approved_sha == github.sha"
    )
    assert f"    if: {main}" in build
    (upload,) = (
        i for i, line in enumerate(build) if "uses: actions/upload-pages-artifact@" in line
    )
    assert build.index("        run: ./gate.sh site") < upload
    assert build[upload + 1] == f"        if: {approved}"
    assert f"    if: {approved}" in deploy
    assert "    needs: build" in deploy
    assert "      name: github-pages" in deploy
