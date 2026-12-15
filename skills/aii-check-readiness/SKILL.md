---
name: aii-check-readiness
description: "Measure documentation, agent, repository metadata, and local gate readiness for a public Institute repository using the organization standard."
---


# Check Institute repository readiness

Use the Institute's organization-wide criterion catalogue and checker from a pinned `.github` checkout. For a current audit, inspect the target repo's actual tracked files and `.aii/readiness.json` declarations. Identify the public target, revision, checkout state, relevant assessment date, and catalogue revision. Check local commands only for reviewed public source in a suitable isolated environment. [Readiness standard](https://github.com/ActiveInferenceInstitute/.github/blob/4c20bcb63022cff16614cc6568ce71f4a2b8f4a6/docs/reference/standard.md)

## Procedure

1. Resolve the target and criteria catalogue commits. Read the applicable tier, waivers, tracked files, and declared native gates.
2. Use the standards checker for a scoped report and its independent gate verdict. Record the assessment date and whether GitHub criteria were measured.
3. Report each finding with the criterion, measurement, and pass, fail, waived, not-applicable, or unavailable status. Record native gate outcomes separately.

## Keep the public report scoped

The published ledger is a dated snapshot. Follow its generation and boundary rules if an authorized operator prepares an updated public projection. A single-repository audit can cite the public ledger and exact local findings without copying raw fleet data. For each actionable criterion, record the path and a concise next change the repository owner can test. [Public ledger](https://github.com/ActiveInferenceInstitute/.github/blob/4c20bcb63022cff16614cc6568ce71f4a2b8f4a6/standards/public-ledger.json) · [Ledger publication and scope](https://github.com/ActiveInferenceInstitute/.github/blob/4c20bcb63022cff16614cc6568ce71f4a2b8f4a6/docs/reference/ledger.md)

## Read the audit and the target gate separately

The retained FEP Formal audit reproduced identical reports. In that checkout the target gate exited `3`, with three blocking criteria. Record the successful report comparison under audit reproducibility and the failed gate under readiness. A local report can leave a hosted criterion unavailable even when local tests pass.

For a follow-up, keep the assessment profile, criteria revision, target commit, criterion ID, measurement surface and verdict together. Anchor a proposed fix to the failed criterion and repeat its measurement in the candidate checkout. Leave an unmeasured criterion unavailable until its own check runs.

## First check

Select one tracked-documentation criterion and report its measured path and verdict with the target revision. Then inspect a criterion that requires a hosted result. When the run was local-only, mark that measurement unavailable and retain the actual gate exit. A reported waiver needs its own applicable criterion, scope, and validity before it can change the verdict.

## Choose a reference

- [Measure readiness and classify findings](references/checker-and-findings.md). Open for local checker commands, reporting modes, and exit codes.

## Inputs

- Public repository identity and checkout path
- Pinned readiness catalogue and evaluation date
- Optional public GitHub access for API criteria

## Expected outputs

- Readiness report by criterion and tier
- Gate verdict with failures, waivers, and unavailable checks

## Sources

- <https://github.com/ActiveInferenceInstitute/.github/blob/4c20bcb63022cff16614cc6568ce71f4a2b8f4a6/docs/reference/standard.md>
- <https://github.com/ActiveInferenceInstitute/.github/blob/4c20bcb63022cff16614cc6568ce71f4a2b8f4a6/docs/reference/checker.md>
- <https://github.com/ActiveInferenceInstitute/.github/blob/4c20bcb63022cff16614cc6568ce71f4a2b8f4a6/docs/reference/ledger.md>
- <https://github.com/ActiveInferenceInstitute/.github/blob/4c20bcb63022cff16614cc6568ce71f4a2b8f4a6/standards/public-ledger.json>
