import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build as B
import triage as T

DIFF = '''diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -10,3 +10,5 @@
 ### Json Viewer
+- [BestJSON](https://bestjson.example.com) - Fast JSON viewer in the browser
+### Network Tools
+- [DevSubnet](https://devsubnet.example.com/) : Subnet calculator
diff --git a/.github/workflows/x.yml b/.github/workflows/x.yml
+++ b/.github/workflows/x.yml
+- [not a tool](https://evil.test) - nothing
'''
import sys as _s, pathlib as _p; _s.path.insert(0, str(_p.Path(__file__).resolve().parent))
from _fixtures import CATS, TOOLS   # fixed data: the live data/ folder may change at any time


def item(**kw):
    base = {"kind": "pr", "ours": False, "other_files": [], "candidates": [], "title": "Add X"}
    base.update(kw); return base


def cand(url="https://new.example.com", name="N", desc="d", flags=None, verdict="pass", why=""):
    return {"name": name, "url": url, "desc": desc, "flags": flags or [], "verdict": verdict, "why": why}


class Triage(unittest.TestCase):
    def test_parse_diff(self):
        d = T.parse_diff(DIFF)
        self.assertEqual(d["files"], [".github/workflows/x.yml", "README.md"])
        self.assertEqual([l["name"] for l in d["links"]], ["BestJSON", "DevSubnet", "not a tool"])
        self.assertEqual(d["links"][0]["desc"], "Fast JSON viewer in the browser")
        self.assertEqual(d["headings"], ["Network Tools"])

    def test_flags(self):
        self.assertIn("already listed", T.flags_for("Add", {"name": "T", "url": "https://tinypng.com/", "desc": ""}, TOOLS))
        self.assertTrue(any(f.startswith("was archived") for f in T.flags_for("Add", {"name": "x", "url": "https://xip.io/", "desc": ""}, TOOLS)))
        self.assertIn("http only", T.flags_for("Add", {"name": "x", "url": "http://new.example.com", "desc": ""}, TOOLS))
        self.assertIn("adult or gambling wording", T.flags_for("Suggest aigeneratornsfw.com", {"name": "a", "url": "https://a.example.com", "desc": ""}, TOOLS))

    def test_decisions(self):
        self.assertEqual(T.decide(item(ours=True))[0], "ours: leave")
        self.assertEqual(T.decide(item(other_files=[".github/workflows/x.yml"], candidates=[cand()]))[0], "review")
        self.assertEqual(T.decide(item())[0], "close: not a tool entry")
        self.assertEqual(T.decide(item(candidates=[cand(flags=["adult or gambling wording"])]))[0], "close: policy")
        self.assertEqual(T.decide(item(candidates=[cand(flags=["already listed"])]))[0], "close: duplicate")
        self.assertEqual(T.decide(item(candidates=[cand(flags=["was archived: dead"])]))[0], "review")
        self.assertEqual(T.decide(item(candidates=[cand(verdict="fail", why="HTTP 404")]))[0], "close: unreachable or unsafe")
        self.assertEqual(T.decide(item(candidates=[cand(verdict="warn")]))[0], "review")
        self.assertEqual(T.decide(item(candidates=[cand()]))[0], "import")

    def test_issue_urls_skip_own_repo(self):
        urls = T.urls_in_text("see https://github.com/uretgec/awesome-web-online-tools/pull/1 and https://tool.example.com/x.")
        self.assertEqual(urls, ["https://tool.example.com/x"])

    def test_category_guess_prefers_longest_name(self):
        self.assertEqual(T.guess_category("Add KaijuConverter to Image Optimizer", CATS), "Image Optimizer")
        self.assertEqual(T.guess_category("Add something odd", CATS), "")


if __name__ == "__main__":
    unittest.main()
