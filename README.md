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

## Install the agents and skills

The factory's agents and skills are plain files for Claude Code. Claude Code loads them automatically from a repo's `.claude/agents/` and `.claude/skills/` folders, so installing means copying them into your infra repo.

What gets installed:

| From `factory/` | To your infra repo | What it is |
| --- | --- | --- |
| `.claude/agents/factory-*.md` | `.claude/agents/` | The 13 agents (orchestrator, planner, coder, reviewers, ...) |
| `.claude/skills/factory-board/` | `.claude/skills/` | Card and report format, used by every agent |
| `.claude/skills/factory-tick/` | `.claude/skills/` | The orchestrator's procedure, also usable as `/factory-tick` |
| `.factory/bin/on-cluster` | `.factory/bin/` | The helper that is the only way agents reach a cluster |
| `FACTORY.md`, `PROJECT.md` | repo root | Setup, settings, gate commands; your project profile |

### First install

Windows (PowerShell):

```powershell
git clone https://github.com/moerwald/K8s-sw-factory.git
robocopy K8s-sw-factory\factory C:\code\my-infra /E
cd C:\code\my-infra
git add --chmod=+x .factory/bin/on-cluster
```

macOS or Linux:

```bash
git clone https://github.com/moerwald/K8s-sw-factory.git
cp -R K8s-sw-factory/factory/. ~/code/my-infra/
cd ~/code/my-infra
git add --chmod=+x .factory/bin/on-cluster
```

`robocopy /E` and `cp -R` add the files next to what is already there. They do not delete anything, and this repo ships no `.claude/settings.json`, so your own settings stay as they are.
Then finish the setup in `FACTORY.md`: the two kubeconfig files, the settings with the allowed commands, the `.gitignore` lines and the tools.

### Check that Claude Code sees them

Start Claude Code in your infra repo root and type `/agents`: the list shows the `factory-*` agents. Typing `/factory-tick` runs the tick skill. Start the factory with:

```powershell
claude --agent factory-orchestrator
```

### Update to a newer version

Pull this repo and copy again, but keep your own `PROJECT.md`, because it holds your answers:

```powershell
git -C K8s-sw-factory pull
robocopy K8s-sw-factory\factory C:\code\my-infra /E /XF PROJECT.md
```

```bash
git -C K8s-sw-factory pull
rsync -a --exclude PROJECT.md K8s-sw-factory/factory/ ~/code/my-infra/
```

Compare `FACTORY.md` with your `.claude/settings.json` afterwards: a new version may need new allowed commands.

### Install for all your repos (optional)

You can copy `.claude/agents/` and `.claude/skills/` into `~/.claude/` (your user folder) instead. Then the agents and skills are available in every repo. Each infra repo still needs its own `FACTORY.md`, `PROJECT.md` and `.factory/bin/on-cluster`, so the per-repo install above is the simpler choice.

## Status

Designed and packaged; the board and the cluster helper are tested. The agents have not run against a real cluster yet: the next step is one pilot card, run in the foreground.

## License

MIT, see [LICENSE](LICENSE).
