import copy, json, re, sys, unittest
import xml.etree.ElementTree as ET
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


class Recent(unittest.TestCase):
    def tools(self, n):
        return [dict(TOOLS[0], id=f"t{i:02}", name=f"Tool <{i}> & co", url=f"https://t{i}.example.com/?a=1&b=2",
                     category="regexp", added_at=f"2026-01-{i:02}") for i in range(1, n + 1)]

    def test_newest_first_limited_and_without_archived_tools(self):
        tools = self.tools(28); tools[27]["status"] = "archived"
        self.assertEqual([t["id"] for t in B.recent(tools, 3)], ["t27", "t26", "t25"])
        payload = B.render_site(CATS, tools)[1]
        self.assertEqual(payload["recent"][0], "t27"); self.assertLessEqual(len(payload["recent"]), B.RECENT)
        self.assertEqual({t["id"]: t["added"] for t in payload["tools"]}["t27"], "2026-01-27")

    def test_feed_is_valid_escaped_rss(self):
        root = ET.fromstring(B.render_feed(CATS, self.tools(2)).encode("utf-8"))
        items = root.findall("channel/item")
        self.assertEqual((root.tag, root.get("version"), len(items)), ("rss", "2.0", 2))
        self.assertEqual(items[0].findtext("title"), "Tool <2> & co")
        self.assertEqual(items[0].findtext("link"), "https://t2.example.com/?a=1&b=2")
        self.assertEqual(items[0].findtext("category"), "Regexp")
        self.assertEqual(items[0].findtext("pubDate"), "Fri, 02 Jan 2026 00:00:00 GMT")
        self.assertEqual((items[0].findtext("guid"), items[0].find("guid").get("isPermaLink")), ("awesome-web-online-tools:t02", "false"))

    def test_page_links_to_the_statistics(self):
        self.assertIn('href="stats.html"', B.render_site(CATS, self.tools(1))[0])

    def test_page_and_readme_point_to_the_feed(self):
        self.assertIn('type="application/rss+xml"', B.render_site(CATS, self.tools(1))[0])
        self.assertIn("feed.xml", B.render_readme(CATS, self.tools(1)))


class TextFields(unittest.TestCase):
    def test_a_login_read_as_a_number_is_reported(self):
        import tempfile
        from unittest import mock
        tmp = Path(tempfile.mkdtemp()); (tmp / "tools").mkdir()
        (tmp / "categories.yml").write_text('- {id: regexp, name: "Regexp", group: tools}\n')
        tool = "name: X tool\nurl: https://x.example.com/\ncategory: regexp\ndescription: A test tool.\npricing: free\nstatus: active\nadded_at: '2026-01-01'\nsubmitted_by: "
        with mock.patch.object(B, "DATA", tmp):
            (tmp / "tools" / "x.yml").write_text(tool + "5322071\n")
            self.assertTrue(any("submitted_by" in e and "quotes" in e for e in B.load()[2]))
            (tmp / "tools" / "x.yml").write_text(tool + '"5322071"\n')
            self.assertEqual(B.load()[2], [])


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
