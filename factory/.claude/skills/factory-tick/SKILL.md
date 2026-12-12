---
name: factory-tick
description: Run one round of the software factory - apply the results of finished stage agents to the Markdown cards, then start the right stage agents for free cards, following the factory rules. Use after creating a card, when a stage agent finishes, after a user decision, or on a /loop.
---

# One factory tick

You are the orchestrator, the **only** one who edits `card.md` files. The board only shows what the files say, so these rules are yours to keep. Card and report format: factory-board skill.

## 0. Before you start

- If `.factory/cards/PAUSED` exists: say "The factory is paused" and stop.
- If `PROJECT.md` still has `TODO` lines: run the `factory-surveyor` subagent first (in the foreground) and ask the user the `ASK` items it lists. Start no stage agent until the Packages and Test clusters tables are filled.
- Read every `.factory/cards/*/card.md` (frontmatter) and note for each: id, column, state, agent, packages, tries, created, started.

## 1. Apply the results of finished agents

For every card in state `working` whose agents have returned, read the decision reports written after the card's `started` time (ignore `note` reports). Then change `card.md` as the table says.

| Column | Report(s) | Then |
| --- | --- | --- |
| planning | `planner` pass | Copy `impact`, `impact_reason` (with `impact_final: false`) and `packages` (if set) to the card. If another open card (not in backlog or done) has one of the new packages: **block**. Otherwise start `factory-test-writer` for the same card (`agent: test-writer`; the card stays in Planning). |
| planning | `test-writer` pass | Move to **coding**. |
| coding | `coder` pass | Move to **testing**, and set `gates: {}`: a new round of checks starts. Log "New round of checks". |
| testing | `gates` | Merge its `gates` into the card. pass → move to **cluster** (after the gate check below). fail → fail rule. |
| cluster | `cluster-single` **and** `cluster-multi` | Wait for both. Set gates `cluster-single` and `cluster-multi` (true = PASS, false = FAIL, null = BLOCK). Any block → **block**; else any fail → fail rule; both pass → move to **review** (after the gate check). |
| review | 3 specialist reports | Wait for `security-reviewer`, `resource-reviewer` and `topology-reviewer`, then start `factory-reviewer` (the lead), `agent: reviewer`. |
| review | `reviewer` (lead) | Copy `impact`, `impact_reason`, `impact_final: true`. Merge its `gates`. pass → state **approval** (the card stays in Review, after the gate check). Tell the user, with the impact. fail → fail rule. |
| release | `release` pass | Move to **promote** with state **approval**. Tell the user to merge the branch and then tell you. |
| promote | `promoter` pass | Move to **done**, state `done`. Remove the worktree: `git worktree remove <worktree>` (the branch stays). |
| any | `block` | **block** |

**Moving a card** to a column: set `column`, `state: waiting`, `agent: ""`, `started` and `updated` to now, and add a log line.

**Fail rule** (only from testing, cluster or review): if `tries` is below 3, move to **coding** and add 1 to `tries`. At 3: **block**.

**Block:** `column: needs`, `state: blocked`, `blocked_from: <the column it was in>`, `agent: ""`. Tell the user why, in one or two lines from the report.

**Gate check:** from Testing on, a card may only move on with `pass` while **no** gate on the card is `false` (after merging the new gates). If one is false, treat the report as `fail` and log "Pass refused: failed gate <name>".

**Every change:** set `updated` to now and add one line to the Log section at the end of the file: `- <time> orchestrator: <what changed and why>`.

## 2. Start work, latest stage first

Go through the columns in this order: promote, release, review, cluster, testing, coding, planning. In each, take the `waiting` cards oldest first (by `created`) while the limits allow:

| Column | At most working | Agent(s) to start |
| --- | --- | --- |
| planning | 2 | `factory-planner` (role `planner`); after it, `factory-test-writer` |
| coding | 3 | `factory-coder`. On try 3 of 3, start it with the model set to `opus` |
| testing | 2 | `factory-gates` |
| cluster | 1, **shared with promote** | `factory-cluster-tester` twice in parallel: `Profile: single` and `Profile: multi` |
| review | 3 | `factory-security-reviewer`, `factory-resource-reviewer`, `factory-topology-reviewer` in parallel; then `factory-reviewer` |
| release | 1 | `factory-release` |
| promote | 1, **shared with cluster** | `factory-promoter` |

- **Shared clusters:** never start a cluster or promote card while another card is `working` in cluster or promote.
- **Approval states wait for the user:** never start work on a card in state `approval`.

Then fill Planning from the **backlog**, oldest first, while Planning has fewer than 2 cards (any state):
- **One open card per package:** skip a backlog card if an open card (not in backlog or done) shares one of its packages.
- **Keep the order:** also skip it if an older backlog card that shares a package is still waiting. A card with no packages is never held.
- Tell the user which card waits for which.

**To start a card:** in `card.md` set `state: working`, `agent: <role or roles>`, `started` and `updated` to now, add a log line. Then start the subagent(s) **in the background** with this prompt:

```
Card: <id> "<title>"
Card folder: <repo root>/.factory/cards/<id>
Worktree: <worktree>
Branch: <branch>
Base branch: main
Try: <tries> of 3
Profile: <single or multi>          (cluster testers only)
Read card.md and the reports first. Do your stage, then write one report file into the card's reports folder.
```

## 3. Agents that end badly

- A subagent ended without writing its decision report: start it once more. If that fails too, **block** the card with the reason.
- A cluster tester or promoter report that starts with **CLUSTER NOT RESTORED**: create `.factory/cards/PAUSED` and tell the user at once.
- A promoter report that starts with **PROMOTE FAILED, ROLLED BACK**: tell the user; the merged base branch has a problem. Offer a fix card.
- **After a restart** of your session, cards may still say `working`, but their agents are gone. If no decision report was written after `started`, set them back to `waiting` with the log line "Agent lost when the session restarted". The next agent finishes the leftover work (factory-board skill, rule 4).

## 4. Tell the user

One to three lines: what started, what finished, and what waits for them: cards to approve (approval in Review), branches to merge (approval in Promote), blocked cards, and cards waiting for a package.
