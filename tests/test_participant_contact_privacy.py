"""Keep participants' email addresses out of the public checkout.

Failures report the file and line only, never the matched address.
"""

import csv
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EMAIL = re.compile(r"[\w.%+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")
# Organizational contacts and public mailing-list archive links are not participant data.
PUBLIC_ADDRESS = re.compile(r"@(?:[\w-]+\.)*activeinference\.\w+$|@lists?\.", re.IGNORECASE)


def participant_inputs(root: Path) -> list[Path]:
    """Return every participant CSV below the research-input tree."""
    return sorted(
        path
        for path in (root / "data" / "inputs").rglob("*.csv")
        if "participant" in path.name.casefold()
    )


def email_lines(path: Path) -> list[int]:
    """Return line numbers that contain a non-organizational email address."""
    lines = path.read_text(encoding="utf-8-sig").split("\n")
    return [
        number
        for number, line in enumerate(lines, start=1)
        if any(not PUBLIC_ADDRESS.search(match.group()) for match in EMAIL.finditer(line))
    ]


def filled_email_rows(path: Path) -> list[int]:
    """Return CSV record numbers whose email column is not blank."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        columns = [i for i, name in enumerate(next(reader, [])) if "email" in name.casefold()]
        return [
            number
            for number, row in enumerate(reader, start=2)
            if any(i < len(row) and row[i].strip() for i in columns)
        ]


def test_participant_inputs_hold_no_email_addresses() -> None:
    paths = participant_inputs(ROOT)
    assert len(paths) >= 3, "expected the 2024, 2025 and 2026 participant CSVs"
    found = [f"{p.relative_to(ROOT)}: line {n}" for p in paths for n in email_lines(p)]
    found += [f"{p.relative_to(ROOT)}: record {n}" for p in paths for n in filled_email_rows(p)]
    if found:
        pytest.fail("Remove contact details from:\n" + "\n".join(found), pytrace=False)


def test_tracked_participant_reports_hold_no_email_addresses() -> None:
    reports = (ROOT / "outputs" / "2025_symposium" / "people").rglob("*")
    found = [
        f"{p.relative_to(ROOT)}: line {n}"
        for p in sorted(reports)
        if p.suffix in {".json", ".md"}
        for n in email_lines(p)
    ]
    if found:
        pytest.fail("Remove contact details from:\n" + "\n".join(found), pytrace=False)


def test_checks_detect_reintroduced_contact_details(tmp_path: Path) -> None:
    folder = tmp_path / "data" / "inputs" / "aif_2099"
    folder.mkdir(parents=True)
    path = folder / "participants_2099.csv"
    path.write_text(
        "Name,Email,Comments\n"
        "A,,none\n"
        "B,person@example.org,none\n"
        "C,person at example,none\n"
        "D,,write to person@example.org\n"
        "E,,write to contact@activeinference.institute\n",
        encoding="utf-8",
    )

    assert participant_inputs(tmp_path) == [path]
    assert email_lines(path) == [3, 5]
    assert filled_email_rows(path) == [3, 4]
