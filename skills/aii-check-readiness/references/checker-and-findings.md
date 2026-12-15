# Measure readiness and classify findings

## Measure one repository

Run from the standards checkout after following its locked setup. Replace the owner/repo and path with the reviewed target identity. A report command describes the measured criteria. The gate command gives an independent verdict.

```sh
uv sync --frozen
uv run --frozen python scripts/check_readiness.py --repo OWNER/REPO --path PATH_TO_REPO --json
uv run --frozen python scripts/check_readiness.py --repo OWNER/REPO --path PATH_TO_REPO --check
```

Where GitHub criteria are allowed and relevant, add `--github` to admit the authenticated read of configured endpoints and document its effect. Record whether those criteria were measured. Pass an explicit `--today YYYY-MM-DD` when reproducing the status of dated waivers. [Checker commands and exit codes](https://github.com/ActiveInferenceInstitute/.github/blob/4c20bcb63022cff16614cc6568ce71f4a2b8f4a6/docs/reference/checker.md)

## Read the findings

| Outcome | What it records |
|---|---|
| `pass` | The declared criterion was measured and satisfied. |
| `fail` | The criterion was measured and its requirement failed. |
| `waived` | An applicable, valid recorded waiver converted a failure. |
| `not-applicable` | The catalogue excludes the criterion for this assessment. |
| `unavailable` | The checker lacks a required measurement. Report the reason and whether it blocks gate certification. |

The `--check` gate documents exit `0` for satisfied, waived or inapplicable blocking criteria, `1` for failure, `2` for usage or configuration error, and `3` for unavailable evaluation that blocks certification. Distinguish hosting availability from actual local command results. If the target's native local gates were requested, record their commands, exit outcomes and source revision separately from the readiness checker. [Criterion and gate reference](https://github.com/ActiveInferenceInstitute/.github/blob/4c20bcb63022cff16614cc6568ce71f4a2b8f4a6/docs/reference/checker.md)

## When a check was skipped on the host

Check the actual criterion and run transcript before treating an assertion in README as satisfied. For a Python test that skipped its Julia-backed case, the Python-only result and the unavailable Julia lane remain separate. Record the required Julia pin and the exact blocked command. A readiness report can still contain supported passes for other criteria.

## Record a recheck that could confirm the fix

Copy one finding's criterion ID, target tree revision, assessment scope and observed path into a proposed change record. For an absent tracked document, the recheck uses the same criterion and measures the new candidate tree. A document in an ignored or untracked path may still fail a tracked-path rule. Rerun the relevant measurement and preserve the before and after verdicts with their respective revisions.
