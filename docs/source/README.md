# docs/source — frozen inputs

This folder is the frozen source pack for the Saarthi documentation system. It follows
`project-docs-template/` (Path A: source material already exists).

Saarthi is an **existing product**, not a greenfield build. The source pack is therefore the
repository itself: the product documents, the backend/frontend code, the OpenAPI surface and the
SQLModel schema. To avoid copying ~200 KB of legacy docs into a second location (which would drift
within one sprint), the canonical files stay at their original paths and are **referenced** from
[`MANIFEST.md`](./MANIFEST.md). They are frozen for citation purposes as of commit `64cec13`
(2026-10-22). One mechanical exception: the tracker links inside `plan.md` were updated from
`tracker.md` to `TRACKER.md` after the tracker rename; no task content changed (`TRACKER.md` §4).

## Rules

1. **Never edit the files listed in the manifest as part of documentation work.** If a source is
   wrong or contradicts another, record it in an analysis file as a finding (`the sources say X
   and Y`) — do not silently patch it here.
2. The **code is the final authority** where a document and the implementation disagree. The
   analysis names the contradiction and the plan decides which one wins.
3. New source material (client spec, screenshots, exports) goes in this folder with a row in
   `MANIFEST.md`. Convert unreadable formats to `.md` next to the original; keep both.
4. `docs/source/` is read-only for feature sessions. Changes to the product are recorded in
   `TRACKER.md` §4 (deviations), not by rewriting history here.

## Citation keys used by the analysis

See [`MANIFEST.md`](./MANIFEST.md) for the full table. The short forms are:

`FEAT` · `BRAIN` · `PIPE` · `AUDIT` · `PERF` · `TRACKER-PERF` · `TODO` · `AGENTS` · `README` ·
`QUICKSTART` · `CODE <path>:<line>` · `ROUTES` · `SCHEMA` · `SEED` · `TEST <path>` · `ROLEMAP` ·
`NAV`.
