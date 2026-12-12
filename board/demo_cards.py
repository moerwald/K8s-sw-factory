#!/usr/bin/env python3
"""Write sample card files, so you can see the board before the pilot.

    python demo_cards.py demo-cards              # sample cards into ./demo-cards
    python demo_cards.py demo-cards --mistake    # also one rule break, to see the red marking
    python server.py --cards demo-cards
"""
import argparse
import shutil
from datetime import datetime, timedelta
from pathlib import Path

NOW = datetime.now().replace(second=0, microsecond=0)
T = lambda minutes_ago: (NOW - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M")

CARDS = [
    # id, title, column, state, agent, packages, impact, final, reason, tries, gates, created(min ago)
    ("FEAT-001", "Health check endpoint for the api chart", "done", "done", "", ["api"], "small", True,
     "Probe settings only; pods restart.", 1, {"helm": True, "images": True, "pester": True, "cluster-single": True, "cluster-multi": True, "review": True}, 600),
    ("FEAT-002", "Grafana 11 for the monitoring package", "review", "approval", "", ["monitoring"], "medium", True,
     "New image versions; rolling update.", 1, {"helm": True, "images": True, "pester": True, "kubescape": True, "cluster-single": True, "cluster-multi": True, "review": True, "security": True, "resources": True, "topology": True}, 300),
    ("FEAT-003", "PodDisruptionBudget for the api chart", "cluster", "working", "cluster-single, cluster-multi", ["api-pdb"], "small", False,
     "New PDB object; one package.", 2, {"helm": True, "images": True, "pester": True, "kubescape": True}, 240),
    ("FEAT-004", "Backup operator with CRDs", "planning", "working", "test-writer", ["backup"], "high", False,
     "Adds CRDs and a ClusterRole; rollback not safe.", 1, {}, 60),
    ("FEAT-005", "Resource limits for the logging package", "coding", "working", "coder", ["logging"], "medium", False,
     "Resource changes for 3 containers.", 1, {}, 120),
    ("FEAT-006", "Ingress TLS for the portal", "needs", "blocked", "", ["portal"], "medium", False,
     "New Ingress settings.", 3, {"helm": True, "images": True, "pester": False, "kubescape": True}, 400),
    ("FEAT-007", "Labels team: platform on monitoring pods", "backlog", "waiting", "", ["monitoring"], "", False, "", 1, {}, 20),
]

REPORTS = {
    "FEAT-004": [("planner", "pass", 40, None, "Spec written to .factory/FEAT-004/spec.md. 6 acceptance criteria. Needs CRDs: impact high.",
                  {"impact": "high", "impact_reason": "Adds CRDs and a ClusterRole; rollback not safe.", "packages": ["backup"]})],
    "FEAT-003": [("gates", "fail", 200, {"helm": True, "images": False, "pester": True}, "images: not in zarf.yaml: registry.local/api/pdb-check:1.0.2", {}),
                 ("coder", "pass", 160, None, "Added the missing image to zarf.yaml. Static tests pass.", {}),
                 ("gates", "pass", 90, {"helm": True, "images": True, "pester": True, "kubescape": True}, "All static gates green.", {}),
                 ("cluster-single", "note", 30, None, "CLUSTER BEFORE (single): api-pdb not installed", {}),
                 ("cluster-multi", "note", 30, None, "CLUSTER BEFORE (multi): api-pdb not installed", {})],
    "FEAT-006": [("gates", "fail", 60, {"helm": True, "images": True, "pester": False, "kubescape": True},
                  "Pester: AC3 'ingress has a TLS secret': expected portal-tls, got none. 3 tries used.", {})],
}


def yaml_val(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, list):
        return "[" + ", ".join(v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {yaml_val(x)}" for k, x in v.items()) + "}"
    return str(v)


def write(root, mistake):
    root = Path(root)
    if root.exists():
        shutil.rmtree(root)
    for (cid, title, col, st, agent, pk, imp, final, reason, tries, gates, ago) in CARDS:
        d = root / cid / "reports"
        d.mkdir(parents=True)
        fm = {"id": cid, "title": title, "column": col, "state": st, "agent": agent,
              "branch": f"feature/{cid}", "worktree": f"C:/code/my-infra/.claude/worktrees/{cid}",
              "packages": pk, "impact": imp, "impact_final": final, "impact_reason": reason,
              "tries": tries, "blocked_from": "testing" if col == "needs" else "", "gates": gates,
              "created": T(ago), "started": T(min(ago, 25)), "updated": T(min(ago, 10))}
        body = (f"## Request\n\n{title}. (Sample card from demo_cards.py.)\n\n## Log\n\n"
                f"- {T(ago)} orchestrator: Card created. Branch feature/{cid}.\n"
                f"- {T(min(ago, 25))} orchestrator: Moved to {col}.\n")
        (root / cid / "card.md").write_text("---\n" + "".join(f"{k}: {yaml_val(v)}\n" for k, v in fm.items()) + "---\n\n" + body, encoding="utf-8")
        for role, outcome, mins, g, text, extra in REPORTS.get(cid, []):
            rf = {"card": cid, "role": role, "outcome": outcome, "time": T(mins)}
            if g:
                rf["gates"] = g
            rf.update(extra)
            name = (NOW - timedelta(minutes=mins)).strftime("%Y%m%d-%H%M") + f"-{role}.md"
            (d / name).write_text("---\n" + "".join(f"{k}: {yaml_val(v)}\n" for k, v in rf.items()) + "---\n\n" + text + "\n", encoding="utf-8")
    if mistake:  # a second card in the clusters at the same time
        p = root / "FEAT-005" / "card.md"
        p.write_text(p.read_text(encoding="utf-8").replace("column: coding", "column: cluster"), encoding="utf-8")
    print(f"Wrote {len(CARDS)} sample cards to {root.resolve()}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?", default="demo-cards")
    ap.add_argument("--mistake", action="store_true", help="add one rule break")
    a = ap.parse_args()
    write(a.folder, a.mistake)
