import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent)); import _defaults  # noqa: E401  pins default settings
import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import yaml
import maintain as M

TOOL = '''name: "X"
url: https://x.example.com/
category: regexp
description: "A test tool for the maintainer helpers."
pricing: free        # free | freemium
status: active      # active | archived
added_at: '2018-03-01'
submitted_by: legacy
'''


class Maintain(unittest.TestCase):
    def make(self):
        p = Path(tempfile.mkdtemp()) / "x-example-com.yml"; p.write_text(TOOL); return p

    def test_archive(self):
        p = self.make(); M.archive(p, 'it "died": gone', today="2026-12-09")
        d = yaml.safe_load(p.read_text())
        self.assertEqual((d["status"], d["archived_at"], d["archived_reason"]), ("archived", "2026-12-09", 'it "died": gone'))
        with self.assertRaises(SystemExit): M.archive(p, "again")

    def test_accept_adds_and_merges(self):
        p = self.make(); M.accept(p, "reachable"); M.accept(p, "content"); M.accept(p, "reachable")
        self.assertEqual(yaml.safe_load(p.read_text())["accepted_warnings"], ["content", "reachable"])
        self.assertEqual(p.read_text().count("accepted_warnings"), 1)

    def test_accept_rejects_unknown_check_and_unknown_tool(self):
        with self.assertRaises(SystemExit): M.accept(self.make(), "nonsense")
        with self.assertRaises(SystemExit): M.tool_path("../etc/passwd")


class Scan(unittest.TestCase):
    def test_scan_finds_listed_tools_the_rules_would_refuse(self):
        tools = [{"id": "ok", "status": "active", "name": "JSON Viewer", "description": "View JSON files nicely", "url": "https://a.example.com"},
                 {"id": "coin", "status": "active", "name": "Coin Board", "description": "Live bitcoin prices", "url": "https://b.example.com"},
                 {"id": "box", "status": "active", "name": "Dev Toolbox", "description": "Many handy things", "url": "https://c.example.com"},
                 {"id": "post", "status": "active", "name": "Santa", "description": "Draw names from a hat", "url": "https://artigram.cafeboon.com/p/x"},
                 {"id": "old", "status": "archived", "name": "Casino", "description": "x" * 20, "url": "https://d.example.com"}]
        self.assertEqual(M.scan(tools, cfg=__import__("settings").DEFAULTS), [("coin", "off-topic"), ("box", "collection name"), ("post", "blocked host")])

    def test_scan_lists_shared_hosting_without_a_repo(self):
        tools = [{"id": "a", "status": "active", "name": "A", "description": "d" * 20, "url": "https://me.github.io/a"},
                 {"id": "b", "status": "active", "name": "B", "description": "d" * 20, "url": "https://me.github.io/b", "repo": "https://github.com/me/b"},
                 {"id": "c", "status": "active", "name": "C", "description": "d" * 20, "url": "https://c.example.com/"}]
        self.assertEqual(M.scan(tools, cfg=__import__("settings").DEFAULTS), [("a", "shared hosting without a repository link")])

    def test_the_real_list_has_nothing_the_content_rules_refuse(self):
        # Live data on purpose: a tool that breaks today's content rules must not slip in. Shared hosting without a
        # repository link is only required of NEW submissions, older entries are allowed to stay (grandfathered).
        hits = [(i, why) for i, why in M.scan() if why != "shared hosting without a repository link"]
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
