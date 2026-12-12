# K8s software factory

An AI software factory that creates and changes **Helm charts and Zarf packages**, and proves them by installing and testing them on **two air-gapped Kubernetes test clusters** (single node and multi node). It runs inside the **Claude Code CLI**; every part is described in Markdown.

You talk to one agent, the orchestrator. Stage agents work on each feature in its own git worktree and talk to each other only through Markdown cards. A small read-only board shows the cards live.

## What is in this repo

| Folder | What it is |
| --- | --- |
| `factory/` | Copy its contents into the root of your infra repo: `FACTORY.md` (start here), `PROJECT.md`, 13 agents and 2 skills in `.claude/`, and the cluster helper `.factory/bin/on-cluster` |
| `board/` | The read-only kanban board (Python 3.10+, no packages needed) |

## The flow

Backlog → Planning (planner, test writer) → Coding → Testing (Helm, schema, Zarf lint, air-gap image check, package build, Pester, Kubescape) → Cluster test (both clusters in parallel) → Review (security, resources, topology, lead) → you approve → Release → you merge → Promote (both clusters) → Done.

A card that fails 3 times, or that an agent blocks, waits in "Needs you".

## Quick start

1. Copy `factory/` into your infra repo root and follow the setup in `FACTORY.md`: two kubeconfig files, `.claude/settings.json`, `.gitignore` lines, tools (helm, zarf, kubectl, pwsh with Pester, k6, kubescape with offline artifacts).
2. Make the helper executable in your repo: `git add --chmod=+x .factory/bin/on-cluster`.
3. Start the board: `py board/server.py --cards C:\code\my-infra\.factory\cards`
   (sample data first: `py board/demo_cards.py demo-cards` then `py board/server.py --cards demo-cards`).
4. In your infra repo root: `claude --agent factory-orchestrator`. It runs the surveyor to fill `PROJECT.md`, then you can start a pilot card.

## Status

Designed and packaged; the board and the cluster helper are tested. The agents have not run against a real cluster yet: the next step is one pilot card, run in the foreground.

## License

MIT, see [LICENSE](LICENSE).
