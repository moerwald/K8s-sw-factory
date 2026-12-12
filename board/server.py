#!/usr/bin/env python3
"""Factory board: a read-only kanban view of Markdown card files.

Cards live in a folder (default: .factory/cards in your repo):
    .factory/cards/FEAT-004/card.md          the card (only the orchestrator edits it)
    .factory/cards/FEAT-004/reports/*.md     one report per agent run
    .factory/cards/PAUSED                    if this file exists, the factory is paused

The board never writes anything. It shows the cards live and marks rule breaks in red.
Needs Python 3.10+ and nothing else.  Run:  python server.py --cards C:\\code\\my-infra\\.factory\\cards
"""
import argparse
import json
import os
import re
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
MAX_TRIES = 3
STALE_HOURS = 3

STAGES = [
    {"k": "backlog", "n": "Backlog", "who": "Orchestrator queue"},
    {"k": "planning", "n": "Planning", "who": "Planner, test writer", "wip": 2},
    {"k": "coding", "n": "Coding", "who": "Coder", "wip": 3},
    {"k": "testing", "n": "Testing", "who": "Static gates", "wip": 2},
    {"k": "cluster", "n": "Cluster test", "who": "Both test clusters in parallel", "wip": 1},
    {"k": "review", "n": "Review", "who": "4 reviewers, then you", "wip": 3},
    {"k": "release", "n": "Release", "who": "Build, sign, push", "wip": 1},
    {"k": "promote", "n": "Promote", "who": "After your merge: both clusters", "wip": 1},
    {"k": "done", "n": "Done", "who": "Merged and promoted"},
    {"k": "needs", "n": "Needs you", "who": "Waiting for a person"},
]
BY_KEY = {s["k"]: s for s in STAGES}
STATES = ("waiting", "working", "approval", "blocked", "done", "cancelled")
CLUSTER_STAGES = ("cluster", "promote")
PASSED_GATES_STAGES = ("cluster", "review", "release", "promote")  # a false gate here means a rule was broken
OPEN = lambda c: c.get("column") not in ("backlog", "done")


# ---------------- a small parser for simple YAML frontmatter ----------------
class CardError(Exception):
    pass


def _split_top(s):
    """Split on commas that are not inside brackets, braces or quotes."""
    out, depth, cur, q = [], 0, "", None
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return out


def _strip_comment(v):
    q = None
    for i, ch in enumerate(v):
        if q:
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch == "#" and (i == 0 or v[i - 1] in " \t"):
            return v[:i].rstrip()
    return v


def parse_value(v):
    v = _strip_comment(v).strip()
    if v == "":
        return ""
    if v[0] == "[":
        if v[-1] != "]":
            raise CardError(f"list not closed: {v}")
        inner = v[1:-1].strip()
        return [parse_value(x) for x in _split_top(inner)] if inner else []
    if v[0] == "{":
        if v[-1] != "}":
            raise CardError(f"map not closed: {v}")
        out = {}
        for part in _split_top(v[1:-1]):
            if ":" not in part:
                raise CardError(f"map entry without ':' in {v}")
            k, val = part.split(":", 1)
            out[k.strip().strip("\"'")] = parse_value(val)
        return out
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    low = v.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "~", "none"):
        return None
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v


def parse_md(text):
    """Return (frontmatter dict, body) of a Markdown file with --- frontmatter."""
    text = text.replace("\r\n", "\n").lstrip("\ufeff")
    if not text.startswith("---\n"):
        raise CardError("file does not start with a --- frontmatter block")
    end = text.find("\n---", 4)
    if end < 0:
        raise CardError("frontmatter block is not closed with ---")
    fm = {}
    for n, line in enumerate(text[4:end].split("\n"), start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise CardError(f"line {n}: expected 'key: value'")
        k, v = line.split(":", 1)
        fm[k.strip()] = parse_value(v)
    body = text[end + 4:].lstrip("-").lstrip("\n")
    return fm, body


def parse_time(v):
    if isinstance(v, str):
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(v.strip()[:19], fmt)
            except ValueError:
                pass
    return None


# ---------------- reading the cards folder ----------------
class Cards:
    def __init__(self, root):
        self.root = Path(root)
        self.cond = threading.Condition()
        self.version = 0
        self._sig = None

    def _signature(self):
        sig = []
        if self.root.is_dir():
            for p in sorted(self.root.rglob("*")):
                try:
                    st = p.stat()
                    sig.append((str(p), st.st_mtime_ns, st.st_size))
                except OSError:
                    pass
        return tuple(sig)

    def watch(self):
        while True:
            s = self._signature()
            if s != self._sig:
                self._sig = s
                with self.cond:
                    self.version += 1
                    self.cond.notify_all()
            time.sleep(1.5)

    def _reports(self, folder):
        out = []
        rdir = folder / "reports"
        if rdir.is_dir():
            for p in sorted(rdir.glob("*.md")):
                try:
                    fm, body = parse_md(p.read_text(encoding="utf-8"))
                    out.append({"file": p.name, "meta": fm, "body": body})
                except (CardError, OSError, UnicodeDecodeError) as e:
                    out.append({"file": p.name, "meta": {}, "body": "", "error": str(e)})
        return out

    def load(self, with_bodies=False):
        cards = []
        if not self.root.is_dir():
            return cards
        for folder in sorted(self.root.iterdir()):
            f = folder / "card.md"
            if not (folder.is_dir() and f.is_file()):
                continue
            c = {"id": folder.name, "folder": str(folder)}
            try:
                fm, body = parse_md(f.read_text(encoding="utf-8"))
                c.update(fm)
                c["id"] = str(fm.get("id") or folder.name)
                if with_bodies:
                    c["body"] = body
            except (CardError, OSError, UnicodeDecodeError) as e:
                c["error"] = str(e)
            reps = self._reports(folder)
            c["report_count"] = len(reps)
            if reps:
                c["last_report"] = reps[-1]["file"]
            if with_bodies:
                c["reports"] = reps
            for key, default in (("packages", []), ("gates", {}), ("tries", 1)):
                if not isinstance(c.get(key), type(default)):
                    c[key] = default if c.get(key) in (None, "") else c[key]
            cards.append(c)
        return cards

    # ---------------- rule checks ----------------
    def check(self, cards):
        v = []
        add = lambda cid, text: v.append({"card": cid, "text": text})
        for c in cards:
            if c.get("error"):
                add(c["id"], f"card.md cannot be read: {c['error']}")
                continue
            col, st = c.get("column"), c.get("state")
            if col not in BY_KEY:
                add(c["id"], f"unknown column '{col}'")
            if st not in STATES:
                add(c["id"], f"unknown state '{st}'")
            if st == "approval" and col not in ("review", "promote"):
                add(c["id"], f"state 'approval' is only allowed in Review or Promote, not in {col}")
            if isinstance(c.get("tries"), int) and c["tries"] > MAX_TRIES:
                add(c["id"], f"try {c['tries']} of {MAX_TRIES}: should be in Needs you")
            gates = c.get("gates") if isinstance(c.get("gates"), dict) else {}
            failed = [k for k, val in gates.items() if val is False]
            if failed and (col in PASSED_GATES_STAGES or (col == "done" and st == "done")):
                add(c["id"], f"in {BY_KEY.get(col, {}).get('n', col)} with failed gates: {', '.join(failed)}")
            if st == "working":
                last = parse_time(c.get("updated")) or parse_time(c.get("started"))
                if last and (datetime.now() - last).total_seconds() > STALE_HOURS * 3600:
                    add(c["id"], f"working for more than {STALE_HOURS} hours without an update: agent lost?")
        for s in STAGES:
            if s.get("wip"):
                n = sum(1 for c in cards if c.get("column") == s["k"] and c.get("state") == "working")
                if n > s["wip"]:
                    add("", f"{s['n']}: {n} cards working, limit is {s['wip']}")
        busy = [c["id"] for c in cards if c.get("column") in CLUSTER_STAGES and c.get("state") == "working"]
        if len(busy) > 1:
            add("", f"the test clusters are used by more than one card: {', '.join(busy)}")
        open_cards = [c for c in cards if not c.get("error") and OPEN(c) and isinstance(c.get("packages"), list)]
        for i, a in enumerate(open_cards):
            for b in open_cards[i + 1:]:
                both = sorted(set(a["packages"]) & set(b["packages"]))
                if both:
                    add(a["id"], f"shares package {', '.join(both)} with open card {b['id']}")
        return v

    def state(self):
        cards = self.load()
        return {"stages": STAGES, "cards": cards, "violations": self.check(cards),
                "paused": (self.root / "PAUSED").exists(), "root": str(self.root),
                "exists": self.root.is_dir(), "version": self.version}

    def card(self, cid):
        for c in self.load(with_bodies=True):
            if c["id"] == cid:
                return c
        return None


# ---------------- HTTP (read only) ----------------
def make_handler(cards):
    page = HERE / "web" / "index.html"

    class H(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send(self, code, body, ctype="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                return self._send(200, page.read_bytes(), "text/html; charset=utf-8")
            if path == "/api/board":
                return self._send(200, cards.state())
            m = re.fullmatch(r"/api/cards/([A-Za-z0-9_.-]+)", path)
            if m:
                c = cards.card(m.group(1))
                return self._send(200, c) if c else self._send(404, {"error": "No such card."})
            if path == "/api/stream":
                return self._stream()
            self._send(404, {"error": "Not found."})

        def _stream(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            last = -1
            try:
                while True:
                    with cards.cond:
                        cards.cond.wait_for(lambda: cards.version != last, timeout=15)
                        v = cards.version
                    self.wfile.write(f"event: change\ndata: {v}\n\n".encode() if v != last else b": ping\n\n")
                    self.wfile.flush()
                    last = v
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass

    return H


def serve(cards, host, port):
    srv = ThreadingHTTPServer((host, port), make_handler(cards))
    srv.daemon_threads = True
    threading.Thread(target=cards.watch, daemon=True).start()
    return srv


def main():
    ap = argparse.ArgumentParser(description="Read-only kanban view of the factory's Markdown cards")
    ap.add_argument("--cards", default=os.environ.get("FACTORY_CARDS", ".factory/cards"),
                    help="folder with the card folders (default: .factory/cards)")
    ap.add_argument("--host", default=os.environ.get("FACTORY_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("FACTORY_PORT", 8080)))
    a = ap.parse_args()
    cards = Cards(a.cards)
    srv = serve(cards, a.host, a.port)
    print(f"Factory board: http://localhost:{a.port}")
    print(f"Reading cards from {Path(a.cards).resolve()}" + ("" if Path(a.cards).is_dir() else "  (folder does not exist yet)"))
    print("The board only reads. Stop with Ctrl+C.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
