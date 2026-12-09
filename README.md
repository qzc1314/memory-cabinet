# memory-cabinet

![It does not remember more — it makes forgetting survivable. A layered memory desk for long-running agents: pointers are machine-checked, and a rule changes by procedure, not by editing the file.](docs/assets/cover.png)

**What it is** — a layered memory desk (index → decision → detail → draft → raw) that an agent
writes to through scripts, plus checkers that fail as soon as a pointer stops resolving, a
status line leaks into a stable layer, or a date placeholder survives initialization.

**Who it is for** — anyone whose agent outlives a single context window and keeps re-learning
the same lessons; anyone who has watched a memory file grow until nobody reads it.

**Start in three minutes** — clone, copy `templates/.`, run `doctor.py`; the doctor doubles as
the setup checklist. → [Quick start](#quick-start)

When a context window compacts, the AI wakes up as a new emperor with no memory of the
previous reign. Most "AI memory" projects answer this by adding more markdown files for the
model to read. That usually creates two new failures: pointers that no longer resolve, and
rules that grow until nobody reads them.

This is a **constitution** instead of a folder: layers ordered by how fast they decay, a
pointer discipline that is machine-checked, and a legislative procedure for changing rules.

## What is actually different

Other memory projects answer **"where do things live, and how do I fetch them"**.
This one answers **"how may a rule change, who may change it, and how do you undo it"**.

| | A memory folder | memory-cabinet |
|---|---|---|
| Change a rule | Edit it; the old text is gone | Trigger → five steps → four reviews → ledger, revertable verbatim |
| Why it exists | Not recorded | Every rule carries "what it prevents" |
| Who may change it | Anyone | Tiered: the agent does it / the agent proposes / never |
| Rule bloat | Keep adding | A new rule must name what it replaces |
| A broken rule | Found months later | Checkers fail immediately |

→ Full procedure: [`docs/governance.md`](docs/governance.md)

**And the honest part**: the link checker, the layered folders and the card library are
*necessary but not scarce* — a hundred lines of Python covers the first one. They exist so
that the constitution can be **caught being violated**. Without an enforcement mechanism a
constitution is just prose.


[中文说明](README.zh-CN.md) · [Why it looks like this](docs/architecture.md)

[![build](https://github.com/qzc1314/memory-cabinet/actions/workflows/ci.yml/badge.svg)](https://github.com/qzc1314/memory-cabinet/actions/workflows/ci.yml)

---

## Three pillars

Every rule points back to one of three pillars. Rules that point to none are decoration.

| Pillar | Failure it prevents | Mechanism |
|---|---|---|
| **Automation** | The user does not know maintenance is needed, so nobody asks and the desk rots | L1/L2/L3 permissions, six triggers, one `doctor` command |
| **Traceability** | Six months later nobody remembers why a rule exists | Cards carry evidence, decisions carry "what it prevents", the log is append-only, **checkers report counts** |
| **Adaptation** | A generic skeleton never fits anyone, and users will not edit files themselves | Five first-run questions, a three-step gradient (cabinet → draft → constitution), an index that lists departments only |

The order matters: without automation the other two rely on discipline; without traceability
adaptation is guessing; without adaptation the first two just keep a template tidy.

→ [docs/three-pillars.md](docs/three-pillars.md)

## Five design laws

```
1  Layer by decay rate, not by topic
   index -> decision -> detail -> draft -> raw -> audit

2  State may live only in the fastest-decaying layer
   Writing progress into the index means a compacted model reads it as "now".

3  Every pointer must resolve, and the checker must report how many it checked
   A dangling pointer is worse than no pointer: it makes the model believe it read something.

4  Decisions and their reasons are separate, and decisions are amended by procedure
   L0 stays under 120 lines. Changing it requires the legislation appendix.

5  The agent owns the control plane, scripts own the data plane
   Cards, hypotheses and logs are appended by mem.py, never hand-edited.
```

## Quick start

```bash
git clone https://github.com/qzc1314/memory-cabinet
cp -r memory-cabinet/templates/. your-project/_desk/
python memory-cabinet/scripts/doctor.py --root your-project/_desk
```

Fill three files first: `_索引.md` (the map), `_决策.md` (your red lines), `_交接.md`
(what you are doing now, with a date). Then let `doctor.py` tell you which pointers are
still dangling — it doubles as the setup checklist.

Expected output once the desk is coherent:

```
[pointers] PASS  pointers checked: 42
[structure] PASS  structure checks: 6
----------------------------------------------------
DOCTOR: PASS
```

The count matters. A checker that says "all good" without a number may be checking nothing.

## What it actually catches

| Failure | Symptom | Caught by |
|---|---|---|
| False pass | Checker reports success after reading 4 files | `check_pointers` prints the count; zero is an error |
| State in the stable layer | The index still says "working on X" three months later | `check_structure` scans stable layers for status headings |
| Stale handoff | Everything built on a two-week-old status note | `check_structure` reads the date and warns past `--max-age` |

## Layout

```
_your-desk/
├─ _索引.md          index: pointers only, never content
├─ _字典.md          dictionary: look things up by name
├─ _交接.md          handoff: the only place allowed to hold state, <=80 lines
├─ _内阁.md          cabinet: frequent questions answered "just do this"
├─ _决策.md          L0 decisions, <=120 lines, read before every task
├─ _决策_附件.md      legislation: when and how decisions may change
├─ _卡片库.md         verified conclusions (written by mem.py)
├─ _假设.md          unverified guesses, tagged C-xxx
├─ _修改日志.md       the historian: what changed and why
└─ desk.json         filenames and limits
```

| Script | Purpose |
|---|---|
| `check_pointers.py` | Resolve every path reference; report dangling and total checked |
| `check_structure.py` | Line limits, state-in-stable-layer, handoff staleness |
| `doctor.py` | One command, one exit code |
| `mem.py` | Data plane: append cards, hypotheses and log entries with auto-numbering |

## Why these three metaphors

The structure is borrowed from three systems that have run for thousands of years: **the
body** (layers by recovery time), **a dynasty** (compaction as succession — cabinet, ministries,
historian, censors), and **code** (index as pointer, dictionary as symbol table, scripts as
functions). A dangling pointer is a wild pointer, which is why `check_pointers.py` exists.

Read [docs/architecture.md](docs/architecture.md) for what each metaphor contributes, and
which ones were rejected because they only sounded good.

## Differences from CLAUDE.md / memory bank

| | CLAUDE.md / memory bank | memory-cabinet |
|---|---|---|
| Nature | A few files the model is trusted to read | Files + one-way dependencies + integrity checks |
| Renamed file | Silently broken | Checker reports the dangling pointer |
| Stale state | Can be read as "now" | State is confined to the handoff layer |
| Rule change | Edit directly | Legislative procedure + amendment log |
| Portability | Unspecified | Explicit keep / rebuild lists |

## Limits

- No automatic capture. It does not watch the conversation; deciding what to write is still
  a human or agent judgement.
- Checks are structural, not semantic. It can tell you a pointer is dangling, not that a
  conclusion is wrong.
- It requires discipline. The scripts make laziness visible, not impossible.

## License

MIT. See [LICENSE](LICENSE).
