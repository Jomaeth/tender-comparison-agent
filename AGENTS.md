# AGENTS.md

Entry point for Codex and other coding agents.

This repository is one agent skill: supplier tenders (PDF) → like-for-like comparison → recommendation draft → PDF report.

Read these three files in order, then follow `SKILL.md` exactly.

1. `AGENT.md` — role, permissions, how the model is constrained
2. `PROJECT.md` — context, inputs, outputs, configuration, how to open in Codex
3. `SKILL.md` — ordered procedure; each step tagged `[DET]` `[LLM]` `[HUM]` `[CFG]`

Short form of the hard limits:

- `input/` is read-only; write only under `outputs/`.
- Every number comes from the tools or is cited to a tender and an item or note number. Estimates are labelled.
- The award decision belongs to a person. Draft only; do not decide; do not contact bidders.
- Do not install packages or download anything.
- Reply in the user's language.
