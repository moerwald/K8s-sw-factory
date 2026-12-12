# Software factory in Claude Code

The factory creates and changes **Helm charts and Zarf packages**, then proves them by installing and testing them on **two air-gapped Kubernetes test clusters** at once: a single-node and a multi-node cluster.
It runs inside the Claude Code CLI, and these Markdown files describe each part.
You talk to one agent, the orchestrator. The stages talk to each other only through Markdown cards in `.factory/cards/`: agents write report files, the orchestrator updates the cards, and a read-only board shows them.

## The parts

| Part | File | Job |
| --- | --- | --- |
| Orchestrator | `.claude/agents/factory-orchestrator.md` | The one agent you talk to. Makes cards, starts stage agents, reports status |
| Surveyor | `.claude/agents/factory-surveyor.md` | Reads the repo and cluster once and fills `PROJECT.md` |
| Planner | `.claude/agents/factory-planner.md` | Writes the spec: affected packages, values, images, versions, upgrade notes |
| Test writer | `.claude/agents/factory-test-writer.md` | Writes static Pester, cluster Pester and k6 tests from the spec, before any change |
| Coder | `.claude/agents/factory-coder.md` | Changes charts and zarf.yaml until the static tests pass. Never touches the cluster |
| Gates | `.claude/agents/factory-gates.md` | Static checks: Helm, schema, Zarf lint, air-gap images, package build, Pester, Kubescape |
| Cluster tester | `.claude/agents/factory-cluster-tester.md` | Runs twice in parallel, once per test cluster: installs the package, runs Pester, health check and k6, puts its cluster back |
| Security reviewer | `.claude/agents/factory-security-reviewer.md` | Pod security, RBAC, secrets, images and CVEs, exposure, Zarf actions |
| Resource reviewer | `.claude/agents/factory-resource-reviewer.md` | Requests and limits, totals per cluster profile, measured usage |
| Topology reviewer | `.claude/agents/factory-topology-reviewer.md` | Installs and runs on single-node and multi-node clusters |
| Lead reviewer | `.claude/agents/factory-reviewer.md` | Spec, tests, upgrade, versions, air-gap; combines all four verdicts into one result |
| Release | `.claude/agents/factory-release.md` | Rebases, builds and signs the final packages, stores them as candidates, pushes the branch |
| Promoter | `.claude/agents/factory-promoter.md` | After you merge: installs the merged version on both test clusters, smoke tests, archives it as the new base. Rolls back both on failure |
| Project profile | `PROJECT.md` | Your layout, packages, test clusters, target clusters and conventions. Every agent reads it |
| Cluster helper | `.factory/bin/on-cluster` | The only way agents reach a cluster: picks the right kubeconfig, checks the context, refuses dangerous commands |
| Card rules | `.claude/skills/factory-board/SKILL.md` | Format of `card.md` and report files, and who writes what |
| Tick | `.claude/skills/factory-tick/SKILL.md` | The orchestrator's procedure: apply reports, keep the rules, start stage agents |
| Cards | `.factory/cards/<id>/card.md` and `reports/` | The state of every feature. Only the orchestrator edits `card.md`; agents add reports |
| Board | `server.py` from the board folder | Read-only kanban view of the cards, with rule breaks in red |

## Models

Each agent's file sets its model with a `model:` line. The short names always use the newest version of that model.

| Model | Agents | Why |
| --- | --- | --- |
| `opus` | orchestrator, planner, lead reviewer, security reviewer | Judgment: splitting requests, specs, security, the last check before you approve |
| `sonnet` | coder, test writer, cluster tester, promoter, release, surveyor, resource reviewer, topology reviewer | Precise, frequent work at lower cost |
| `haiku` | gates | Runs commands and summarizes results |

On the last try (3 of 3), the orchestrator starts the coder with `opus` instead of `sonnet`.
To change a model, edit the `model:` line in the agent's file.

## The flow

```
You ──chat──> Orchestrator ──card──> Backlog
Planning:      planner (spec) → test writer (tests)
Coding:        coder (charts, zarf.yaml)                      no cluster
Testing:       gates (lint, schema, images, build, Pester, Kubescape)  no cluster, several cards at once
Cluster test:  2 cluster testers in parallel: single-node + multi-node cluster   ONE card at a time
Review:        security + resource + topology reviewers (in parallel) → lead reviewer → waits for your approval
Release:       release agent (build, sign, store candidate, push)
               → waits until you merge the branch and say "merged FEAT-001"
Promote:       promoter (build from main, both clusters, smoke test, archive)  shares the clusters: ONE at a time → Done

Fail in Testing, Cluster test or Review → back to Coding (3 tries) → then Needs you
```

- Every feature is one card, one branch `feature/FEAT-001` and one git worktree, so features are built in parallel.
- **Who keeps the rules:** the orchestrator, from its tick procedure. It is the only one who edits `card.md`, so two agents never write the same file. The board checks every card and shows rule breaks in red, so a mistake is visible at once.
- **Gates:** the orchestrator never moves a card on while a gate on it is `false`. Each new round (Coding to Testing) starts with clean gate results.
- **Impact:** every card is rated small, medium or high. The planner estimates it, and the lead reviewer sets the final level from the real change. High impact cards get a warning before you approve and before promote. The rules are in `PROJECT.md`.
- **One open card per package.** Each card names the Zarf packages it changes. The orchestrator keeps a card in Backlog while another open card works on the same package, and starts it when that card is Done or cancelled. This prevents clashing version bumps and rebase conflicts.
- Only the cluster testers and the promoter change the clusters, and only one card at a time is in Cluster test or Promote. Each cluster tester always puts its cluster back. The promoter moves both clusters forward to the merged version, or rolls both back.
- Cluster tests are upgrade tests on both clusters at once: from the version running there (the base branch, kept current by Promote) to the card's version.

## Set it up (once)

1. **Copy the files** into the root of your repo: `FACTORY.md`, `PROJECT.md`, `.claude/agents/` and `.claude/skills/`.
2. **Ignore the working folders.** Add these lines to `.gitignore`:
   ```
   .claude/worktrees/
   .factory/build/
   .factory/base*/
   .factory/cards/
   ```
3. **Give each test cluster its own kubeconfig file**, with only that cluster in it, for example `C:/factory/single.kubeconfig` and `C:/factory/multi.kubeconfig`. Zarf must already be initialized on both (`zarf init` with the init package, done once by you), and both should run the same package versions.
   Make the helper executable in git: `git add --chmod=+x .factory/bin/on-cluster`.
4. **Point the factory at the two clusters and allow the commands.** Add to `.claude/settings.json` in the repo:
   ```json
   {
     "env": {
       "KUBECONFIG": "C:/factory/no-cluster.kubeconfig",
       "FACTORY_KUBECONFIG_SINGLE": "C:/factory/single.kubeconfig",
       "FACTORY_CONTEXT_SINGLE": "factory-single",
       "FACTORY_KUBECONFIG_MULTI": "C:/factory/multi.kubeconfig",
       "FACTORY_CONTEXT_MULTI": "factory-multi"
     },
     "permissions": {
       "allow": [
         "Bash(git add *)", "Bash(git commit *)", "Bash(git rebase *)", "Bash(git push *)", "Bash(git worktree *)",
         "Bash(git fetch *)", "Bash(git show *)", "Bash(cp *)", "Bash(mkdir *)", "Bash(sha256sum *)",
         "Bash(helm lint *)", "Bash(helm template *)",
         "Bash(zarf dev *)", "Bash(zarf package create *)", "Bash(zarf package inspect *)",
         "Bash(bash .factory/bin/on-cluster *)", "Edit(/.factory/cards/**)",
         "Bash(pwsh *)", "Bash(k6 *)", "Bash(kubescape *)", "Bash(kubeconform *)", "Bash(sleep *)", "Bash(kill *)"
       ],
       "deny": [
         "Bash(kubectl *)", "Bash(helm install *)", "Bash(helm upgrade *)", "Bash(helm uninstall *)", "Bash(helm rollback *)",
         "Bash(zarf init *)", "Bash(zarf destroy *)", "Bash(zarf package deploy *)", "Bash(zarf package remove *)"
       ]
     }
   }
   ```
   Use your own file paths and context names, and write them in PROJECT.md too.
   - `KUBECONFIG` points to a file that does not exist, on purpose: a plain `kubectl`, `helm` or `zarf` call reaches no cluster at all.
   - Every cluster command goes through the helper: `bash .factory/bin/on-cluster <single|multi> <tool> ...`. It sets the right kubeconfig, checks the context name, and allows only what the factory needs: read-only `kubectl` and `helm`, `zarf package deploy/remove/list/inspect`, Pester, k6 and health checks through a port-forward.
   - The deny rules stop agents from going around the helper.
   - `Edit(/.factory/cards/**)` lets background agents write their report files (it covers the Write tool too).
   - Why a helper: Zarf has no `--kubeconfig` flag, and Claude Code's allow rules don't match commands that start with `KUBECONFIG=...`. The helper also gives a real check that does not depend on how a command is written.
   - Limit: inside `pwsh` (the Pester cluster tests) the helper cannot see what runs. That is why tests must be read-only; the test writer and reviewers check this.

   Agents run in the background and cannot ask you. If one reports that a command was denied, add a rule for it, or start that card once while you watch.
5. **Install the tools** on the build machine: `helm`, `zarf`, `kubectl`, `pwsh` with Pester 5 and a YAML module, `k6`, `kubescape` (with its artifacts downloaded for offline use: `kubescape download artifacts --output <folder>` on a machine with internet, then copy the folder over), and optionally `kubeconform` with local schemas.
6. **Fill `PROJECT.md`:** start the orchestrator (below). It runs the surveyor and then asks you the open `ASK` items.

## Start the factory

Terminal 1, the board (from the board folder), pointed at the cards folder:

```powershell
py server.py --cards C:\code\my-infra\.factory\cards
```

Open http://localhost:8080 to watch the cards. The board only reads; it can also run on its own later, because the cards are just files.
If the orchestrator session stops, the cards keep their state. After a restart it sets cards whose agents are gone back to `waiting`, and the next agent finishes the leftover work. The cluster testers and promoter write the cluster's versions in a note report before they change it, so a new run can always restore it. Pause = the file `.factory/cards/PAUSED`.

Terminal 2, the orchestrator (in the repo root):

```powershell
claude --agent factory-orchestrator
```

Then just talk: "Add a PodDisruptionBudget to the api chart", "Move the monitoring package to the new Grafana version", "status", "what needs me?", "approve FEAT-003", "FEAT-003 is merged".
To keep it moving while you are away, run `/loop 10m /factory-tick` in the orchestrator session.

## Gate commands

Used by the gates agent (Testing) and the coder. `<chart>`, `<values>`, `<package>` and `<ns>` come from PROJECT.md. Change them to match your repo.

| Gate | Command |
| --- | --- |
| helm | `helm lint <chart> -f <values>` and `helm template <release> <chart> -f <values> -n <ns>` |
| schema | `helm template ... \| kubeconform -strict -summary -schema-location <local schema folder> -` |
| zarf | `zarf dev lint <package>` |
| images | `zarf dev find-images <package>`, then compare with the `images` in zarf.yaml |
| build | `zarf package create <package> --confirm -o .factory/build/` |
| pester | `pwsh -NoProfile -Command "$c = New-PesterConfiguration; $c.Run.Path = './tests/static'; $c.Run.Exit = $true; $c.Output.Verbosity = 'Detailed'; Invoke-Pester -Configuration $c"` |
| kubescape | render each changed chart for the test values and both profiles into `.factory/build/render/`, then `kubescape scan .factory/build/render/ --severity-threshold high --use-artifacts-from <artifacts folder>` (exit code 1 = a failed control at or above the threshold) |

The cluster tester's commands are in its own file: deploy, wait, cluster Pester tests, health check, k6 through a port-forward, and restore, all through the helper.

## Release settings

| Setting | Value |
| --- | --- |
| Base branch | `main` |
| Package archive folder | from PROJECT.md: `candidates/` for released versions, the main folder for promoted versions |
| Signing key | none (set a path to sign packages with `--signing-key`) |
| Push the branch | yes, if the repo has a remote `origin` |
| Open a pull request | no (set to `gh pr create` or `glab mr create` if you want one) |

The release agent never merges into `main`. You merge the branch or the pull request, then tell the orchestrator "FEAT-003 is merged".
The promoter checks that the package versions are really on `main` (squash merges work too), builds from `main`, installs, smoke tests and archives.
If the smoke tests fail, it rolls back and the card goes to Needs you with **PROMOTE FAILED, ROLLED BACK**: `main` then has a problem, and the orchestrator offers a fix card.

## Cards and reports (short)

Full format: the factory-board skill.

| File | Written by | Holds |
| --- | --- | --- |
| `.factory/cards/<id>/card.md` | orchestrator only | Column, state, agent, packages, impact, tries, gates, request, log |
| `.factory/cards/<id>/reports/<time>-<role>.md` | each agent, once per run | Outcome (`pass`, `fail`, `block`, `ask`, `note`), gates, impact, notes for the next stage |
| `.factory/cards/PAUSED` | orchestrator | If it exists, no new work starts |

Your decisions (approve, merged, send back, cancel, pause) go through the orchestrator, which changes the card and logs your decision.
