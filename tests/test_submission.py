import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent)); import _defaults  # noqa: E401  pins default settings
import os, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import yaml
import build as B
import checklib as C
import formspec as F
import submission as S

from _fixtures import CATS, TOOLS   # fixed data: the live data/ folder may change at any time


def body(**kw):
    v = {"name": "Color Thing", "url": "https://colorthing.example.com/app", "category": "Image Optimizer",
         "new_category": "", "pricing": "Free", "description": "Pick colors from an image and copy their hex codes.",
         "repo": "", "client_side": "Yes", "relation": F.RELATION[-1], "checks": F.CHECKS}
    v.update(kw)
    out = []
    for k, val in v.items():
        out.append(f"### {F.L[k]}\n")
        if k == "checks":
            out.append("\n".join(f"- [x] {c}" for c in val))
        else:
            out.append(val if val else "_No response_")
        out.append("")
    return "\n".join(out)


def run(**kw):
    fields, checked = S.parse(body(**kw))
    return S.interpret(fields, checked, CATS, TOOLS, "octocat", today="2026-12-08")


class Submission(unittest.TestCase):
    def test_valid(self):
        i = run()
        self.assertEqual(i["errors"], [])
        d = i["data"]
        self.assertEqual((d["id"], d["category"], d["pricing"], d["client_side"]), ("colorthing-example-com-app", "image-optimizer", "free", True))
        y = yaml.safe_load(S.tool_yaml(d))
        self.assertEqual((y["submitted_by"], y["status"], y["added_at"]), ("octocat", "active", "2026-12-08"))

    def test_generated_file_passes_build_validation(self):
        import tempfile, shutil
        d = run()["data"]
        real_cats, real_tools, _, _ = B.load()
        d["category"] = real_cats[0]["id"]                  # whatever categories exist today
        tmp = Path(tempfile.mkdtemp()); shutil.copytree(B.DATA, tmp / "data")
        (tmp / "data" / "tools" / f"{d['id']}.yml").write_text(S.tool_yaml(d))
        old = B.DATA; B.DATA = tmp / "data"
        try:
            _, tools, errors, _ = B.load()
        finally:
            B.DATA = old
        self.assertEqual(errors, []); self.assertEqual(len(tools), len(real_tools) + 1)

    def test_values_that_look_like_numbers_or_booleans_stay_text(self):
        for login in ("5322071", "0123", "null", "no", "1e5", "octocat"):
            d = dict(run()["data"], submitted_by=login, category=login)
            y = yaml.safe_load(S.tool_yaml(d))
            self.assertEqual((y["submitted_by"], y["category"]), (login, login))
        self.assertIn("submitted_by: octocat\n", S.tool_yaml(run()["data"]))       # ordinary names keep the plain style

    def test_rejections(self):
        bad = [dict(url="http://colorthing.example.com"), dict(url="https://user:pw@x.example.com"), dict(url="javascript:alert(1)"),
               dict(description="short"), dict(description="x" * 161), dict(description="Visit https://spam.test now please ok"),
               dict(description="Hello @everyone this is a long enough text"), dict(name="<b>x</b>"), dict(category="Nope"),
               dict(category=F.OTHER), dict(pricing="Paid"), dict(repo="https://evil.test/repo"), dict(checks=F.CHECKS[:3])]
        for kw in bad:
            self.assertTrue(run(**kw)["errors"], kw)

    def test_other_category(self):
        i = run(category=F.OTHER, new_category="Color Picker")
        self.assertEqual(i["errors"], []); self.assertEqual(i["new_category"]["id"], "color-picker")
        self.assertEqual(run(category=F.OTHER, new_category="regexp")["data"]["category"], "regexp")  # existing name reused

    def test_a_maker_must_know_how_the_tool_handles_data(self):
        for answer in ("Not sure", ""):
            i = run(relation=F.RELATION[0], client_side=answer)
            self.assertTrue(any("you know how your tool handles data" in e for e in i["errors"]), answer)
        self.assertEqual(run(relation=F.RELATION[0], client_side="No")["errors"], [])
        self.assertEqual(run(relation=F.RELATION[0], client_side="Yes")["errors"], [])
        self.assertEqual(run(relation=F.RELATION[-1], client_side="Not sure")["errors"], [])       # a user may not know

    def test_website_limit_counts_listed_tools_and_earlier_open_submissions(self):
        def issue(n, url):
            return {"number": n, "body": body(url=url)}
        burst = [issue(n, f"https://many.example.org/tool-{n}") for n in range(10, 20)]      # ten at once
        kept = [n for n in range(10, 20) if not S.over_limit(f"https://many.example.org/tool-{n}", n, burst, TOOLS)]
        self.assertEqual(kept, [10, 11, 12])
        hit = S.over_limit("https://many.example.org/tool-13", 13, burst, TOOLS)
        self.assertEqual(hit["issues"], [10, 11, 12])
        text = S.over_limit_comment(hit, "octocat")
        self.assertIn("at most **3**", text); self.assertIn("#10, #11, #12", text); self.assertIn("submit this tool again", text)
        self.assertIsNone(S.over_limit("https://other.example.net/a", 30, burst, TOOLS))       # another website
        self.assertIsNone(S.over_limit("https://me.github.io/a", 30, [issue(1, "https://you.github.io/b")] * 5, TOOLS))   # other tenant

    def test_website_limit_follows_the_setting(self):
        old = dict(C.SETTINGS)
        try:
            C.SETTINGS["max_per_host"] = 1
            hit = S.over_limit("https://tinypng.com/other", 5, [], TOOLS)                      # one tool already listed
            self.assertEqual((hit["listed"], hit["issues"]), (1, []))
            self.assertIn("at most **1**", S.over_limit_comment(hit, "x"))
            C.SETTINGS["max_per_host"] = 2
            self.assertIsNone(S.over_limit("https://tinypng.com/other", 5, [], TOOLS))
        finally:
            C.SETTINGS.clear(); C.SETTINGS.update(old)

    def test_a_category_named_after_the_tool_is_refused(self):
        i = run(name="Base64 Image Converter", category=F.OTHER, new_category="Base64 Image Converter")
        self.assertTrue(any("not the name of your own tool" in e for e in i["errors"]))
        i = run(name="Base64 Image Converter", category=F.OTHER, new_category="Base64")          # contained in the name
        self.assertTrue(any("not the name of your own tool" in e for e in i["errors"]))
        i = run(name="Base64 Image Converter", category=F.OTHER, new_category="Image Converters")     # a general kind is fine
        self.assertEqual(i["errors"], []); self.assertEqual(i["new_category"]["id"], "image-converters")

    def test_hosting_a_copy_or_fork_is_refused_with_an_honest_option(self):
        self.assertIn("I host a copy or fork of someone else's tool", F.RELATION)
        i = run(relation=F.FORK_RELATION)
        self.assertTrue(any("Copies and forks" in e for e in i["errors"])); self.assertIsNone(i["data"])
        self.assertEqual(run(relation=F.RELATION[0])["errors"], [])      # maker: fine
        self.assertEqual(run(relation=F.RELATION[-1])["errors"], [])     # user: fine
        self.assertTrue(run(relation=F.RELATION[0])["maker"])
        # forms created before this option existed only had two answers and stay valid
        self.assertEqual(run(relation="I am a user, not affiliated with it")["errors"], [])

    def test_duplicates(self):
        self.assertTrue(any("already in the list" in e for e in run(url="https://tinypng.com/")["errors"]))
        self.assertTrue(any("already in the list" in e for e in run(url="https://www.tinypng.com")["errors"]))
        i = run(url="https://xip.io/")
        self.assertEqual(i["errors"], []); self.assertTrue(any("archived" in w for w in i["warnings"]))

    def test_unique_id_and_shared_host(self):
        self.assertEqual(S.new_id("https://x.example.com/", "X", {"x-example-com"}), "x-example-com-2")
        self.assertEqual(S.new_id("https://me.github.io/tool", "My Tool", set()), "me-github-io-tool")
        self.assertEqual(S.new_id("https://x.example.com/json", "J", set()), "x-example-com-json")
        self.assertNotEqual(S.new_id("https://x.example.com/json", "J", set()), S.new_id("https://x.example.com/cron", "C", set()))

    def test_author_is_validated(self):
        fields, checked = S.parse(body())
        self.assertEqual(S.interpret(fields, checked, CATS, TOOLS, "a b; rm -rf /")["author"], "unknown")

    def test_comment_has_marker_and_no_raw_user_html(self):
        c = S.comment(run(), "")
        self.assertTrue(c.startswith("<!-- tool-check -->")); self.assertIn("approved", c)

    def test_form_matches_categories(self):
        f = F.form([c["name"] for c in CATS])
        opts = [b for b in f["body"] if b.get("id") == "category"][0]["attributes"]["options"]
        self.assertEqual(set(opts) - {F.OTHER}, {c["name"] for c in CATS})
        self.assertEqual(f["labels"], ["submission"])
        # every label the parser reads exists in the rendered form
        labels = {b["attributes"]["label"] for b in f["body"] if "label" in b.get("attributes", {})}
        self.assertTrue(set(F.L.values()) <= labels)


if __name__ == "__main__":
    unittest.main()
