# Changelog

## Unreleased

- **Both READMEs open with what / who / how long.** The first screen used to be an essay;
  a visitor now learns in three sentences what the desk is, whether it is for them, and how
  many commands it takes to see it work. No code changes.
- **A cover card sits under the title** (`docs/assets/cover.png`, 1280×640). It is the same
  image used as the repository's social preview, so the link card and the repository show
  the same thing. The card deliberately carries no version number — a version stamp in a
  README goes stale, and this project is about not letting that happen.

## 1.0.1 — 2026-12-09

Found by dogfooding the cabinet on its own project, one hour after the first release.

- **A surviving date placeholder now fails the audit.** A fresh desk kept
  `- 【YYYY-MM-DD】 · 建立本桌面` from the template, and every checker still reported
  green. `audit.py` scans the data files for surviving date placeholders; the rules
  documents (`_操作手册.md`, `_决策_附件.md`) are exempt because they carry the format,
  not a record.
- **Initialisation drops from four date fills to one.** Only the handoff carries a date
  placeholder now — it is the one file whose entire purpose is freshness. The index and
  the decisions point at the change log instead of duplicating a date.
- **The cabinet no longer carries a creation date.** It contradicted the date policy in
  the same manual: the cabinet is "just do this", so it has no freshness to record.

## 1.0.0 — 2026-12-09

First public release, extracted from a working desk that had been running a
long-running creative project for three weeks.

- **Layered desk.** Six layers ordered by decay rate, with a one-way dependency
  rule (stable layers may never reference volatile ones) and a single permitted
  home for live state.
- **Pointer discipline.** `check_pointers.py` resolves every path reference in
  the desk and reports both dangling entries and the total number checked; a
  count of zero is treated as a broken scan, not a clean desk.
- **Structural laws.** `check_structure.py` enforces the line budgets, forbids
  status sections in stable layers, and flags a handoff that has gone stale.
- **Legislative procedure.** Decisions live in a short L0 file; changing them
  requires a separate appendix that defines triggers, a five-step amendment,
  four reviews and an audit ledger.
- **Data plane.** `mem.py` appends cards, hypotheses and log entries with
  automatic numbering, so the agent never hand-maintains growing files.
- **One entry point.** `doctor.py` runs every check and returns a single exit
  code.
- Templates, a minimal example that passes the checks, and CI that also proves
  the pointer checker fails on a deliberately dangling reference.
