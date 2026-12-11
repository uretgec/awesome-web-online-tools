import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import legacy as L


def item(action, **kw):
    base = {"kind": "pr", "number": 7, "author": "someone", "title": "Add X", "action": action, "reason": "HTTP 404",
            "candidates": [{"url": "https://x.example.com", "security": False}], "ours": False, "labels": []}
    base.update(kw); return base


class Legacy(unittest.TestCase):
    def test_plan_templates_and_close_flags(self):
        cases = {"close: policy": ("policy", True), "close: duplicate": ("duplicate", True), "close: not a tool entry": ("notool", True),
                 "close: unreachable or unsafe": ("unreachable", True), "import": ("invite", False), "review": ("invite", False)}
        for act, (t, close) in cases.items():
            p = L.plan([item(act)], "o/r", "owner")[0]
            self.assertEqual((p["template"], p["close"]), (t, close), act)

    def test_unsafe_when_flagged(self):
        it = item("close: unreachable or unsafe", candidates=[{"url": "https://bad.example.com", "security": True}])
        self.assertEqual(L.plan([it], "o/r", "owner")[0]["template"], "unsafe")

    def test_skips_ours_owner_and_already_invited(self):
        items = [item("import", ours=True), item("import", author="Owner"), item("import", labels=["legacy-queue"])]
        self.assertEqual(L.plan(items, "o/r", "owner"), [])

    def test_real_submissions_are_never_legacy(self):
        items = [item("import", kind="issue", form_shaped=True), item("import", kind="issue", labels=["submission"])]
        self.assertEqual(L.plan(items, "o/r", "owner"), [])

    def test_text_is_built_from_safe_values(self):
        it = item("close: unreachable or unsafe", author="a b; rm -rf", reason="@everyone [x](http://evil) `cmd` | <b>",
                  candidates=[{"url": "https://x.example.com/`a`", "security": False}])
        t = L.plan([it], "o/r", "owner")[0]["text"]
        self.assertNotIn("@everyone", t); self.assertNotIn("[x](", t); self.assertNotIn("<b>", t); self.assertNotIn("@a b", t)
        self.assertIn("https://github.com/o/r/issues/new?template=add-tool.yml", t)

    def test_invite_mentions_form_and_grace_period(self):
        t = L.plan([item("import")], "o/r", "owner")[0]["text"]
        self.assertIn("@someone", t); self.assertIn("three weeks", t); self.assertIn("pull request", t)

    def test_table_lists_every_item(self):
        p = L.plan([item("import"), item("close: policy", number=8)], "o/r", "owner")
        t = L.table(p); self.assertIn("PR #7", t); self.assertIn("PR #8", t); self.assertIn("comment and close", t)


if __name__ == "__main__":
    unittest.main()
