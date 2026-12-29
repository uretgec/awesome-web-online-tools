import copy, json, re, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as B
from _fixtures import CATS, TOOLS


class Site(unittest.TestCase):
    def setUp(self):
        self.cats, self.tools, errors, _ = B.load()
        self.assertEqual(errors, [])

    def page(self, tools):
        page, payload = B.render_site(self.cats, tools)
        m = re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S)
        return page, payload, json.loads(m.group(1).replace("<\\/", "</"))

    def test_page_is_complete_and_only_lists_active_tools(self):
        page, payload, data = self.page(self.tools)
        self.assertNotIn("{{", page)
        active = [t for t in self.tools if t["status"] == "active"]
        self.assertEqual(len(data["tools"]), len(active))
        self.assertFalse({t["id"] for t in self.tools if t["status"] != "active"} & {t["id"] for t in data["tools"]})

    def test_data_cannot_break_out_of_the_script_tag(self):
        tools = copy.deepcopy(self.tools)
        tools[0]["status"] = "active"
        tools[0]["description"] = "</script><script>alert(1)</script>"
        page, _, data = self.page(tools)
        self.assertNotIn("</script><script>alert(1)", page)
        self.assertIn("</script><script>alert(1)</script>", [t["description"] for t in data["tools"]])  # survives the round trip as text

    def test_csp_blocks_external_resources(self):
        page, _, _ = self.page(self.tools)
        self.assertIn("default-src 'none'", page)

    def test_every_category_in_use_is_exported(self):
        _, _, data = self.page(self.tools)
        used = {t["category"] for t in data["tools"]}
        self.assertEqual(used, {c["id"] for c in data["categories"]})


class Interface(unittest.TestCase):
    """Fixed data: what the page needs from the build, whatever is in the live list."""
    def render(self, **extra):
        return B.render_site(CATS, [dict(TOOLS[0], **extra)])

    def test_runs_in_browser_is_only_claimed_when_the_data_says_so(self):
        for value, want in ((True, True), (False, False), (None, False)):
            self.assertIs(self.render(client_side=value)[1]["tools"][0]["client_side"], want)
        self.assertIs(self.render()[1]["tools"][0]["client_side"], False)       # not answered is not a yes

    def test_page_is_light_only_and_loads_nothing_from_outside(self):
        page, _ = self.render()
        self.assertNotIn("prefers-color-scheme", page); self.assertIn("color-scheme:only light", page)
        self.assertIsNone(re.search(r"<(?:script|img|iframe)[^>]+src=|<link[^>]+stylesheet|@import|url\(", page))


class Disclaimer(unittest.TestCase):
    def test_readme_and_site_carry_the_disclaimer_and_a_way_to_report(self):
        cats, tools, _, _ = B.load()
        readme = B.render_readme(cats, tools)
        self.assertIn("## Disclaimer", readme); self.assertIn("at your own discretion and risk", readme)
        self.assertIn("as is", readme); self.assertIn("template=report-broken.yml", readme)
        page, _ = B.render_site(cats, tools)
        self.assertIn("at your own discretion and risk", page); self.assertIn("template=report-broken.yml", page)
        self.assertNotIn("{{", readme + page)


class CheckData(unittest.TestCase):
    def test_check_data_ignores_a_stale_readme(self):
        import subprocess, shutil, tempfile
        root = Path(__file__).resolve().parent.parent
        tmp = Path(tempfile.mkdtemp()) / "r"
        shutil.copytree(root, tmp, ignore=shutil.ignore_patterns(".git", "site", "__pycache__"))
        (tmp / "README.md").write_text("stale")
        run = lambda *a: subprocess.run([sys.executable, str(tmp / "scripts" / "build.py"), *a], capture_output=True, text=True, cwd=tmp)
        self.assertEqual(run("--check-data").returncode, 0)
        self.assertEqual(run("--check").returncode, 1)          # the strict check still notices
        (tmp / "data" / "tools" / "crontab-guru.yml").write_text("name: x\n")
        self.assertEqual(run("--check-data").returncode, 1)     # but broken data fails both


if __name__ == "__main__":
    unittest.main()
