# Symposium data

`public/2026/` is the approved **December 4, 2026** public snapshot for 3.4.1.
It corrects one presenter abstract from the **November 21, 2026** snapshot used
for 3.4.0. The final lineup has 55 contributions, 19 explicit UTC sessions and
131 consenting participant profiles. Each version builds its program, portraits,
dossiers, participant briefs, calendar, PDF/Word books and manifest from its own
snapshot. Neither date implies consent beyond the affirmative answers captured.

The participant analyses still use a separate admitted 55-record public 2026 cohort,
captured November 5; 15 have no substantive answers. Raw captures, consent records,
source row identifiers, private execution evidence and generated provider drafts
remain outside this public data tree. Absence from one snapshot does not by itself
establish a withdrawal or an identity change. See the
[3.4.1 release record](../docs/releases/release_3_4_1.md) and
[3.4.0 release record](../docs/releases/release_3_4_0.md).

The version 3.4.1 book is published separately on Zenodo at
[10.5281/zenodo.24838459](https://doi.org/10.5281/zenodo.24838459); its public
downloads match the checked-in `book.pdf` and `book.docx` byte for byte. The
[GitHub v3.4.1 release](https://github.com/ActiveInferenceInstitute/Symposium/releases/tag/v3.4.1)
carries the same six book-package files. Version 3.4.0 remains at
[10.5281/zenodo.24409077](https://doi.org/10.5281/zenodo.24409077), and the earlier
3.3.0 edition at [10.5281/zenodo.24161029](https://doi.org/10.5281/zenodo.24161029).

`inputs/aif_2024/` contains historical presenter exports and registrations.
`inputs/aif_2025/` contains historical participant registrations.
`inputs/aif_2026/` is the empty current-edition workspace, based on the 2025 survey
schema. Historical inputs are retained unchanged except that participants' contact
details have been removed; the email columns remain, with blank cells.

```bash
uv run symposium edition init --year 2026
uv run symposium edition validate --year 2026
# Before analysis, require actual eligible registrations and presenter exports:
uv run symposium edition validate --year 2026 --require-data
```

Populate current authorized registrations in
`inputs/aif_2026/Public_Participant_Information.csv`. Add one current topic CSV and
one works CSV per presenter under `inputs/aif_2026/presenters/<Presenter_Name>/`.
Do not copy historical registrations into the new year. See the
[2026 organizer guide](../docs/guides/2026_setup.md) for all 14 registration fields,
consent rules, presenter layout, validation behavior, and processing examples.

Other directories contain proposal catechisms, system prompts, templates, and
user-provided domain context. Keep API credentials in the ignored `.env` file and
organizer configuration in the ignored `config.json`. Reports go to
`outputs/<year>_symposium/`, which is ignored by Git. Review registration data before
committing anything to this public repository. Leave the email column blank in any
participant CSV here: `tests/test_participant_contact_privacy.py` fails if one holds an
email address, and reports only its location.
