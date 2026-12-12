---
name: factory-board
description: Format and rules for the software factory's Markdown cards and agent reports in .factory/cards. Use whenever a factory agent reads a card or writes its report, and whenever the orchestrator updates a card.
---

# Cards and reports

The cards are the only channel between factory stages. They are Markdown files in the repo's cards folder (`.factory/cards/`, from the repo root; git ignores it). A read-only board shows them live at http://localhost:8080.

```
.factory/cards/
  PAUSED                         ← if this file exists, the factory is paused
  FEAT-004/
    card.md                      ← the card. ONLY the orchestrator edits it
    reports/
      20261212-0930-planner.md   ← one report file per agent run
      20261212-1102-gates.md
```

## Who writes what

- **Stage agents never edit `card.md`.** They read it, do their work, and write **one new report file** at the end. Two agents working at the same time therefore never touch the same file.
- **The orchestrator is the only one who edits `card.md`.** It reads the reports, applies the rules and moves the card.
- Nobody changes or deletes a report after it is written.

## card.md

```markdown
---
id: FEAT-004
title: Audit log export as CSV
column: coding            # backlog, planning, coding, testing, cluster, review, release, promote, done, needs
state: working            # waiting, working, approval, blocked, done, cancelled
agent: coder              # who works on it now; empty when nobody
branch: feature/FEAT-004
worktree: C:/code/my-infra/.claude/worktrees/FEAT-004
packages: [api]
impact: medium            # small, medium, high, or empty
impact_final: false       # false = planner's estimate, true = lead reviewer's rating
impact_reason: New image version; rolling update.
tries: 1                  # 1 to 3
blocked_from: ""          # the column a blocked card came from
gates: {helm: true, images: false}
created: 2026-12-12T09:30
started: 2026-12-12T10:15  # when the card entered its current column
updated: 2026-12-12T10:15
---

## Request

The user's words, acceptance criteria and limits.

## Log

- 2026-12-12T09:30 orchestrator: Card created. Branch feature/FEAT-004.
- 2026-12-12T10:15 orchestrator: Moved to Coding. Agent: coder.
```

## A report file

Name: `<card folder>/reports/<YYYYMMDD-HHMM>-<role>.md`, using the local time when you write it (`date +%Y%m%d-%H%M`). If the name exists, add `-2`.

```markdown
---
card: FEAT-004
role: gates               # your role, see the list below
outcome: fail             # pass, fail, block, ask or note
time: 2026-12-12T11:02
gates: {helm: true, schema: true, images: false, pester: true, kubescape: null}
---

images: not in zarf.yaml (package api): registry.local/api/migrate:2.4.1.
pester: AC1 'every container has a memory limit': container migrate has none.
```

**Roles:** `planner`, `test-writer`, `coder`, `gates`, `cluster-single`, `cluster-multi`, `security-reviewer`, `resource-reviewer`, `topology-reviewer`, `reviewer`, `release`, `promoter`.

**Outcomes:**

| Outcome | Means |
| --- | --- |
| `pass` | My stage is done and everything I checked passed |
| `fail` | The card's change failed my checks (only gates, cluster testers and reviewers) |
| `block` | I cannot go on without a person; the body says why |
| `ask` | Specialist reviewers only: a person must decide something |
| `note` | No decision, only information, for example `CLUSTER BEFORE (single): api 1.4.2` before a cluster is changed |

**Optional fields**, only for the roles that set them:
- `gates: {name: true|false|null}`: `null` = not run.
- `impact: small|medium|high` and `impact_reason: ...`: planner (estimate) and lead reviewer (final).
- `packages: [api, monitoring]`: planner, when the spec touches other packages than the card names.

**Format rules**, so the board can read the file:
- The file starts with `---`, then one `key: value` per line, then `---`.
- Lists in square brackets on one line: `[api, monitoring]`. Maps in curly brackets on one line: `{helm: true, k6: null}`.
- Put text that contains `#` or `:` in double quotes.

**The body** is what the next stage reads: what you did, what failed (with the exact lines that matter), and what to do. At most about 1500 characters. No full logs.

## Rules for every stage agent

1. **Read the card first:** `card.md` (request, log) and the reports, newest last. Notes from the orchestrator, gates and reviewers tell you what to fix.
2. **Write exactly one report** with a decision (`pass`, `fail`, `block`, or `ask` for specialists), then stop. `note` reports are extra and do not count.
3. **Never edit `card.md`**, never move a card, and never delete a report.
4. **Leftovers from a crashed run:** before you work, run `git status --short` in the worktree.
   - Planner, test writer, coder: uncommitted changes are probably the half-done work of an earlier run of your own stage. Read them, keep what is right, and say so in your report.
   - All other stages: report `fail` (gates) or `block` (everyone else) with "Uncommitted changes left in the worktree".

## The worktree

- Every card has its own git worktree on its own branch (`worktree` and `branch` in `card.md`). Do all work there: `cd` into it first.
- Never edit the main checkout (except your report file in `.factory/cards/`), never switch branches, never merge into the base branch.
- Commit your work on the card's branch with a message that starts with the card id: `FEAT-004: add CSV export`.
- The spec lives in the worktree at `.factory/<card id>/spec.md`.
- `.factory/build/` and `.factory/base*/` are working folders that git ignores. Never commit package files.
- Read `PROJECT.md` in the repo root for the layout, the packages and the conventions.
- **Two test clusters:** `single` and `multi`. Any command that reaches a cluster goes through `bash .factory/bin/on-cluster <single|multi> <tool> ...`. Never call `kubectl`, `helm` or `zarf` against a cluster directly.
