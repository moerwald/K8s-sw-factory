"""Tests for the card reader and the rule checks. Run:  python -m unittest -v test_board"""
import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

import demo_cards
from server import Cards, CardError, parse_md, parse_value, serve


class Parser(unittest.TestCase):
    def test_values(self):
        self.assertEqual(parse_value("[api, monitoring]"), ["api", "monitoring"])
        self.assertEqual(parse_value("[]"), [])
        self.assertEqual(parse_value("{helm: true, k6: null, images: false}"), {"helm": True, "k6": None, "images": False})
        self.assertEqual(parse_value("3"), 3)
        self.assertEqual(parse_value('"a: b # c"'), "a: b # c")
        self.assertEqual(parse_value("coding   # a comment"), "coding")
        self.assertEqual(parse_value("Adds CRDs; rollback not safe."), "Adds CRDs; rollback not safe.")

    def test_file(self):
        fm, body = parse_md("---\nid: FEAT-001\ngates: {}\n---\n\n## Request\n\nHi\n")
        self.assertEqual(fm, {"id": "FEAT-001", "gates": {}})
        self.assertTrue(body.startswith("## Request"))
        with self.assertRaises(CardError):
            parse_md("no frontmatter")
        with self.assertRaises(CardError):
            parse_md("---\nid: x\n")
        with self.assertRaises(CardError):
            parse_md("---\ngates: {helm: true\n---\n")


class Board(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "cards"

    def tearDown(self):
        self.tmp.cleanup()

    def test_demo_cards_have_no_rule_breaks(self):
        demo_cards.write(self.root, mistake=False)
        s = Cards(self.root).state()
        self.assertEqual(len(s["cards"]), 7)
        self.assertEqual(s["violations"], [])
        c = Cards(self.root).card("FEAT-003")
        self.assertEqual(len(c["reports"]), 5)
        self.assertEqual(c["reports"][0]["meta"]["gates"], {"helm": True, "images": False, "pester": True})

    def test_rule_breaks_are_found(self):
        demo_cards.write(self.root, mistake=True)  # FEAT-005 also in Cluster test
        texts = [v["text"] for v in Cards(self.root).state()["violations"]]
        self.assertTrue(any("used by more than one card" in t for t in texts))
        # failed gate in Review
        p = self.root / "FEAT-002" / "card.md"
        p.write_text(p.read_text().replace("security: true", "security: false"))
        # two open cards on one package
        q = self.root / "FEAT-005" / "card.md"
        q.write_text(q.read_text().replace("packages: [logging]", "packages: [monitoring]"))
        # broken card file
        (self.root / "FEAT-009").mkdir()
        (self.root / "FEAT-009" / "card.md").write_text("column: coding\n")
        v = Cards(self.root).state()["violations"]
        texts = " | ".join(x["text"] for x in v)
        self.assertIn("failed gates: security", texts)
        self.assertIn("shares package monitoring", texts)
        self.assertIn("cannot be read", texts)

    def test_paused_and_missing_folder(self):
        s = Cards(self.root).state()
        self.assertEqual((s["exists"], s["cards"]), (False, []))
        demo_cards.write(self.root, mistake=False)
        (self.root / "PAUSED").write_text("")
        self.assertTrue(Cards(self.root).state()["paused"])

    def test_http_is_read_only(self):
        demo_cards.write(self.root, mistake=False)
        srv = serve(Cards(self.root), "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        with urllib.request.urlopen(base + "/api/board") as r:
            self.assertEqual(len(json.load(r)["cards"]), 7)
        with urllib.request.urlopen(base + "/api/cards/FEAT-004") as r:
            self.assertIn("## Request", json.load(r)["body"])
        req = urllib.request.Request(base + "/api/board", data=b"{}", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req)
        self.assertEqual(e.exception.code, 501)  # no POST at all
        srv.shutdown()


if __name__ == "__main__":
    unittest.main()
