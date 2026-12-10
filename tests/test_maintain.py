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


if __name__ == "__main__":
    unittest.main()
