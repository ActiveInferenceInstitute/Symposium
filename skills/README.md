# Active Inference Skills for Symposium

Use this portable bundle to choose a procedure and record what its result supports.

| Skill | Observable output | Role |
| --- | --- | --- |
| [Check Institute repository readiness](aii-check-readiness/SKILL.md) | Readiness report by criterion and tier | Task skill |

## Choose a workflow

- Use the [Symposium guides](https://github.com/ActiveInferenceInstitute/Symposium/blob/2350a3735b77b0d1de35408a613ed45ee989aea3/docs/guides/README.md) to find the documented registration, review and Organizer workflows. This catalogue route is a guide reference.
- Use [Check Institute repository readiness](aii-check-readiness/SKILL.md) to review the public repository against Institute criteria. For event-program readiness, run `uv run symposium organize readiness --public-dir data/public/2026` from a locked Symposium checkout and record the edition, revision and approved public input path.

The source links identify reviewed procedures. Check the runtime, input and revision listed by the route before using a retained check as evidence. Record a new observation separately.

## Install or refresh

Use the [pinned Active Inference Skills source](https://github.com/ActiveInferenceInstitute/aii-active-inference-skills/tree/472c77a40b751349e09583bae328e5879249ee55) with Python 3.14 or 3.15. Set the source and destination to your checkouts. Review the dry run before installing in a project.

```sh
skills_source=/path/to/aii-active-inference-skills
project=/path/to/agent-project
test "$(git -C "$skills_source" rev-parse HEAD)" = "472c77a40b751349e09583bae328e5879249ee55" && \
PYTHONPATH="$skills_source/src" python3.14 -m aii_skills export \
  --target codex --out "$project" --repository ActiveInferenceInstitute/Symposium --dry-run
```

For Claude Code use `--target claude`. For Markdown that can be read without agent discovery use `--target portable`. An existing managed installation can be upgraded after inspecting conflicts. A fresh export to an empty staging directory gives an independent copy for comparison.

The [selection receipt](repository-selection.json) records the host baseline, source revision, closure and route evidence. The [install manifest](.aii-skills-install.json) maps files to SHA-256 hashes. Each skill directory carries its license. See the [bundle notice](NOTICE) for attribution.
