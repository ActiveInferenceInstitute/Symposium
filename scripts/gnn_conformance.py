"""Verify the pinned GNN importer and the repository's GNN sketches.

Reads ``.github/gnn-pin.json`` (schema ``gnn-importer-pin/v1``) and checks the
installed parser against that pin, so the pin file is the only place the revision
is written. When the repository has no ``*.gnn.md`` sketch it checks the pinned
upstream exemplar instead; that is a parser/pin baseline, not a claim that this
repository contains a model.

Run through ``./gate.sh gnn``, which creates the isolated parser environment.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIN_PATH = ROOT / ".github" / "gnn-pin.json"
EXEMPLAR_PATH = "input/gnn_files/basics/static_perception.md"
REQUIRED_FIELDS = ("schema", "repository", "revision", "tag")
DOWNLOAD_TIMEOUT_SECONDS = 60


def _pin_fields(pairs: list[tuple[str, str]]) -> dict[str, str]:
    """Refuse ambiguous JSON before deriving a package reference or a Git object name."""
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise SystemExit("duplicate field in GNN pin")
    return fields


def load_pin(path: Path = PIN_PATH) -> dict[str, str]:
    """Load and validate the pin file, refusing any other schema."""
    try:
        pin = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_pin_fields)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"could not read GNN pin: {path}") from exc
    if not isinstance(pin, dict):
        raise SystemExit(f"{path} must contain a JSON object")
    missing = [
        field for field in REQUIRED_FIELDS if not isinstance(pin.get(field), str) or not pin[field]
    ]
    if missing:
        raise SystemExit(f"{path} is missing fields: {', '.join(missing)}")
    if pin["schema"] != "gnn-importer-pin/v1":
        raise SystemExit(f"{path} has unsupported schema {pin['schema']!r}")
    if "GNN_TAG_STORE" in os.environ and (
        pin["repository"] != "ActiveInferenceInstitute/Generalized_Notation_Notation"
        or not re.fullmatch(r"[0-9a-f]{40}", pin["revision"])
        or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(?:[-.][A-Za-z0-9]+)*", pin["tag"])
        or pin.get("commit", pin["revision"]) != pin["revision"]
        or pin.get("release", pin["tag"]) != pin["tag"]
    ):
        raise SystemExit("GNN_TAG_STORE: invalid repository, revision or tag")
    return pin


def check_parsed(path: Path) -> None:
    """Require a clean parse and clean syntax for one sketch."""
    from gnn.parsers.basic import parse_gnn_formal, validate_gnn_syntax

    parsed = parse_gnn_formal(path)
    if parsed is None or getattr(parsed, "parse_errors", None):
        raise SystemExit(f"{path} did not parse cleanly")
    valid, errors = validate_gnn_syntax(path.read_text(encoding="utf-8"), is_content=True)
    if not valid:
        raise SystemExit(f"{path} syntax errors: {errors!r}")


def type_check(models: list[Path], output_dir: Path) -> None:
    """Run the pinned type checker over the sketches copied into ``models``."""
    from gnn.type_checker import GNNTypeChecker

    model_dir = output_dir / "models"
    model_dir.mkdir()
    for index, sketch in enumerate(models):
        shutil.copy2(sketch, model_dir / f"{index:03d}_{sketch.name}")
    # validate_gnn_files returns True (every file valid), 2 (invalid files or no
    # files found) or False (hard failure); a bare ``not`` would let 2 through.
    outcome = GNNTypeChecker().validate_gnn_files(model_dir, output_dir)
    if outcome is not True:
        raise SystemExit(
            f"GNN type checker did not accept {len(models)} sketch(es) (returned {outcome!r})"
        )


def _store_exemplar(pin: dict[str, str], store: str) -> bytes:
    """Read the pinned regular blob without inspecting checkout contents or fetching."""
    root = Path(store)
    if not root.is_absolute() or not root.is_dir():
        raise SystemExit("GNN_TAG_STORE must be an absolute path to a local Git store")
    # Specify the Git directory explicitly so a bad path cannot find a parent repository.
    git_dir = root / ".git" if (root / ".git").exists() else root

    def git(*args: str) -> bytes:
        # Do not inherit alternate object stores, replacement refs or Git config selectors.
        try:
            return subprocess.run(
                [
                    "git",
                    "--no-optional-locks",
                    "--no-lazy-fetch",
                    "--no-replace-objects",
                    f"--git-dir={git_dir}",
                    *args,
                ],
                env={
                    "PATH": os.environ.get("PATH", os.defpath),
                    "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_ALLOW_PROTOCOL": "",
                    "GIT_TERMINAL_PROMPT": "0",
                },
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=True,
                timeout=15,
            ).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            raise SystemExit(f"GNN_TAG_STORE: git {args[0]} failed for {pin['tag']}") from exc

    # Require the exact tag ref before peeling either an annotated or a lightweight tag.
    target = git("show-ref", "--verify", "--hash", f"refs/tags/{pin['tag']}").decode().strip()
    commit = git("rev-parse", "--verify", "--end-of-options", f"{target}^{{commit}}")
    revision = pin["revision"]
    if commit != f"{revision}\n".encode():
        raise SystemExit(f"GNN_TAG_STORE: {pin['tag']} does not resolve to {revision}")

    data = git("cat-file", "blob", f"{revision}:{EXEMPLAR_PATH}")
    # Bind the raw bytes (including line endings) to the regular file in the pinned tree.
    header = f"blob {len(data)}\0".encode()
    oid = hashlib.sha1(header + data, usedforsecurity=False).hexdigest()
    entry = git("ls-tree", "--full-tree", revision, "--", EXEMPLAR_PATH)
    if entry != f"100644 blob {oid}\t{EXEMPLAR_PATH}\n".encode():
        raise SystemExit("GNN_TAG_STORE: exemplar does not match the pinned file")
    return data


def download_exemplar(
    url: str, destination: Path, timeout: float = DOWNLOAD_TIMEOUT_SECONDS
) -> None:
    """Download the pinned exemplar with a bounded timeout and a clear failure."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            length = response.headers.get("Content-Length")
            with destination.open("wb") as handle:
                shutil.copyfileobj(response, handle)
                received = handle.tell()
            if length is not None and received != int(length):
                raise OSError(f"received {received} bytes, expected {length}")
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise SystemExit(
            f"could not download pinned exemplar {url} within {timeout:g}s: {exc}"
        ) from exc


def requirement(pin: dict[str, str]) -> str:
    """PEP 508 direct reference for the pinned revision (used for the install)."""
    return f"generalized-notation-notation @ git+https://github.com/{pin['repository']}.git@{pin['revision']}"


def main() -> int:
    if "--spec" in sys.argv[1:]:
        print(requirement(load_pin()))
        return 0

    import gnn

    pin = load_pin()
    expected_version = pin["tag"].removeprefix("v")
    if gnn.__version__ != expected_version:
        raise SystemExit(f"installed GNN {gnn.__version__!r} does not match pin tag {pin['tag']!r}")

    sketches = sorted(ROOT.rglob("*.gnn.md"))
    with tempfile.TemporaryDirectory(prefix="gnn-conformance-") as tmp:
        output_dir = Path(tmp)
        if sketches:
            for sketch in sketches:
                check_parsed(sketch)
            type_check(sketches, output_dir)
            source, checked = "repository", len(sketches)
        else:
            exemplar = output_dir / Path(EXEMPLAR_PATH).name
            store = os.environ.get("GNN_TAG_STORE")
            if store is None:
                exemplar_url = (
                    f"https://raw.githubusercontent.com/{pin['repository']}/"
                    f"{pin['revision']}/{EXEMPLAR_PATH}"
                )
                download_exemplar(exemplar_url, exemplar)
            else:
                exemplar.write_bytes(_store_exemplar(pin, store))
            check_parsed(exemplar)
            type_check([exemplar], output_dir)
            source, checked = "pinned-exemplar", 1

    result = (
        "repository-content-passed" if source == "repository" else "pinned-exemplar-baseline-passed"
    )

    print(
        json.dumps(
            {
                "gnn-version": gnn.__version__,
                "pin-revision": pin["revision"],
                "models": checked,
                "source": source,
                "result": result,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
