"""Regression checks for the public Pages build."""

import subprocess
from pathlib import Path
from textwrap import dedent

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/pages.yml"


def test_pages_installs_dev_dependencies_before_site_gate() -> None:
    """The site gate imports pytest and Ruff before it starts the renderer."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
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
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    dispatch = lines[lines.index("  workflow_dispatch:") : lines.index("permissions:")]
    assert "      approved_sha:" in dispatch
    assert "        required: true" in dispatch
    assert "        type: string" in dispatch
    assert not any(line.strip().startswith("default:") for line in dispatch)

    build = lines[lines.index("  build:") : lines.index("  deploy:")]
    deploy = lines[lines.index("  deploy:") :]
    main = "github.ref == 'refs/heads/main'"
    checks = [
        f"{main} && github.event_name == 'workflow_dispatch' &&",
        "inputs.approved_sha == github.sha && github.run_attempt == '1' &&",
    ]
    assert f"    if: {main}" in build
    assert "      approved: ${{ steps.approval.outcome }}" in build
    assert "      uploaded: ${{ steps.upload.outcome }}" in build
    approval = build.index("        id: approval")
    assert build[approval + 1] == "        if: github.event_name == 'workflow_dispatch'"
    assert "          CONFIRMED_SHA: ${{ inputs.approved_sha }}" in build
    assert "          APPROVED_RUN: ${{ vars.SYMPOSIUM_PAGES_APPROVED_RUN }}" in build
    (upload,) = (
        i for i, line in enumerate(build) if "uses: actions/upload-pages-artifact@" in line
    )
    assert approval < build.index("        run: ./gate.sh site") < upload
    assert [line.strip() for line in build[upload + 1 : upload + 6]] == [
        "id: upload",
        "if: >-",
        *checks,
        "steps.approval.outcome == 'success'",
    ]
    guard = deploy.index("    if: >-")
    assert [line.strip() for line in deploy[guard + 1 : guard + 4]] == [
        *checks,
        "needs.build.outputs.approved == 'success' && needs.build.outputs.uploaded == 'success'",
    ]
    assert "    needs: build" in deploy
    assert "      name: github-pages" in deploy


def test_pages_approval_binds_one_dispatch() -> None:
    """Exercise the actual shell check with one approved run and invalid variations."""
    source = WORKFLOW.read_text(encoding="utf-8")
    step = source.partition("        id: approval\n")[2].partition("\n      - ")[0]
    script = dedent(step.partition("        run: |\n")[2])
    assert script and "${{" not in script
    sha = "abcd" * 10
    env = {
        "APPROVED_RUN": f"{sha}:7",
        "CONFIRMED_SHA": sha,
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REPOSITORY": "ActiveInferenceInstitute/Symposium",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_RUN_NUMBER": "7",
        "GITHUB_SHA": sha,
    }
    command = ["bash", "--noprofile", "--norc", "-e", "-c", script]
    subprocess.run(command, env=env, check=True)
    missing = env.copy()
    del missing["APPROVED_RUN"]
    assert subprocess.run(command, env=missing, check=False, capture_output=True).returncode != 0
    for tip, number in [("abc", "7"), ("", "7"), (sha, "07"), (sha, "0")]:
        malformed = {
            "GITHUB_SHA": tip,
            "CONFIRMED_SHA": tip,
            "GITHUB_RUN_NUMBER": number,
            "APPROVED_RUN": f"{tip}:{number}",
        }
        assert subprocess.run(command, env={**env, **malformed}, check=False).returncode != 0

    invalid = {
        "APPROVED_RUN": ["", sha, f"{sha}:6", f"{sha}:8", "0" * 40 + ":7", f"{sha}:7\n", "*"],
        "CONFIRMED_SHA": ["", "0" * 40, sha.upper()],
        "GITHUB_EVENT_NAME": ["push"],
        "GITHUB_REPOSITORY": ["other/Symposium"],
        "GITHUB_REF": ["refs/heads/MAIN", "refs/heads/other", "refs/tags/main"],
        "GITHUB_RUN_ATTEMPT": ["2"],
        "GITHUB_RUN_NUMBER": ["8"],
        "GITHUB_SHA": ["0" * 40],
    }
    for key, values in invalid.items():
        for value in values:
            result = subprocess.run(command, env={**env, key: value}, check=False)
            assert result.returncode != 0, (key, value)
