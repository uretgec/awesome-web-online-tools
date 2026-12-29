import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _defaults  # noqa: F401  (pins the default settings; must come before checklib)
import yaml
import build as B
import checklib as C
import settings as ST
import submission as S
from test_submission import body, CATS, TOOLS
import formspec as F


def run(**kw):
    fields, checked = S.parse(body(**kw))
    return S.interpret(fields, checked, CATS, TOOLS, "octocat", today="2026-12-12")


def write(text):
    p = Path(tempfile.mkdtemp()) / "settings.yml"; p.write_text(text); return p


class Settings(unittest.TestCase):
    def test_repository_file_is_valid_and_complete(self):
        self.assertEqual(ST.validate(), [])
        raw = yaml.safe_load(ST.PATH.read_text(encoding="utf-8"))      # the file itself: load() would fill in missing keys
        self.assertEqual(set(raw), set(ST.DEFAULTS))

    def test_missing_file_and_missing_keys_use_defaults(self):
        self.assertEqual(ST.load(Path("/nonexistent/settings.yml")), ST.DEFAULTS)
        self.assertEqual(ST.load(write("young_domain_days: 30\n"))["cert_warn_days"], 14)

    def test_typos_and_bad_values_are_caught(self):
        self.assertTrue(ST.validate(write("young_domian_days: 30\n")))
        self.assertTrue(ST.validate(write("young_domain_days: 0\n")))
        self.assertTrue(ST.validate(write("young_domain_days: soon\n")))
        self.assertTrue(ST.validate(write("block_suites: yes please\n")))
        self.assertEqual(ST.validate(write("block_suites: false\nmax_per_host: 5\n")), [])
        self.assertTrue(ST.validate(write("suite_block_words: toolbox\n")))          # must be a list
        self.assertTrue(ST.validate(write("blocked_hosts: bit.ly\n")))
        self.assertTrue(ST.validate(write("suite_hint_words: [hub, '']\n")))        # no empty words
        self.assertEqual(ST.validate(write("suite_hint_words: [hub, studio]\n")), [])

    def test_build_reports_bad_settings(self):
        orig = ST.PATH
        try:
            ST.PATH = write("nonsense: 1\n")
            _, _, errors, _ = B.load()
        finally:
            ST.PATH = orig
        self.assertTrue(any("unknown setting" in e for e in errors))


class Thresholds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import requests, test_checks as T
        cls.srv = T.serve(); cls.url = f"http://localhost:{cls.srv.server_port}/ok"; cls.s = requests.Session()

    def domain_findings(self, age, limit):
        old_age, old_cfg = C.domain_age_days, dict(C.SETTINGS)
        try:
            C.domain_age_days = lambda host, session: age
            C.SETTINGS["young_domain_days"] = limit
            r = C.check_basic(self.url, self.s)
            return [f for f in r.findings if f.check == "domain"]
        finally:
            C.domain_age_days = old_age; C.SETTINGS.clear(); C.SETTINGS.update(old_cfg)

    def test_young_domain_uses_the_setting(self):
        self.assertEqual(self.domain_findings(50, 90)[0].level, "warn")     # younger than the limit: warning stays
        self.assertEqual(self.domain_findings(50, 30)[0].level, "pass")     # limit lowered: no warning
        self.assertEqual(self.domain_findings(400, 90)[0].level, "pass")

    def test_young_domain_message_explains_the_wait_and_gives_a_date(self):
        f = self.domain_findings(20, 60)[0]
        self.assertEqual(f.level, "warn")
        self.assertIn("20 days ago", f.message); self.assertIn("older than 60 days", f.message); self.assertIn("eligible from", f.message)
        import re, datetime as dt
        date = re.search(r"eligible from (\d{4}-\d{2}-\d{2})", f.message).group(1)
        self.assertEqual(date, (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=40)).date().isoformat())

    def test_moving_to_a_young_domain_after_review_is_a_failure(self):
        old_age, old_cfg = C.domain_age_days, dict(C.SETTINGS)
        try:
            C.domain_age_days = lambda host, session: 20
            C.SETTINGS["young_domain_days"] = 60
            moved = C.check_basic(self.url.replace("/ok", "/redir"), self.s)     # localhost -> 127.0.0.1: a different domain
            row = [f for f in moved.findings if f.check == "domain"][0]
            self.assertEqual((row.level, row.kind), ("fail", "security")); self.assertIn("moved to another domain", row.message)
            self.assertTrue(moved.security_flag)
            same = C.check_basic(self.url, self.s)                                  # no move: still only a warning
            self.assertEqual([f.level for f in same.findings if f.check == "domain"], ["warn"])
            C.domain_age_days = lambda host, session: 400
            old_moved = C.check_basic(self.url.replace("/ok", "/redir"), self.s)     # moved to an old domain: no failure
            self.assertEqual([f.level for f in old_moved.findings if f.check == "domain"], ["pass"])
        finally:
            C.domain_age_days = old_age; C.SETTINGS.clear(); C.SETTINGS.update(old_cfg)

    def test_the_domain_row_is_always_there(self):
        old_age = C.domain_age_days
        try:
            for outcome in (None, "boom"):
                def fake(host, session, o=outcome):
                    if o == "boom":
                        raise RuntimeError("registry down")
                    return o
                C.domain_age_days = fake
                r = C.check_basic(self.url, self.s)
                rows = [f for f in r.findings if f.check == "domain"]
                self.assertEqual(len(rows), 1); self.assertEqual(rows[0].level, "warn"); self.assertIn("by hand", rows[0].message)
        finally:
            C.domain_age_days = old_age

    def test_the_comment_explains_what_a_warning_row_means(self):
        r = C.Result(url="https://a.test/"); r.add("scope", "warn", "x", "policy")
        self.assertIn("not a rejection", C.markdown(r))

    def test_vt_threshold(self):
        old = dict(C.SETTINGS)
        try:
            rep = {"stats": {"malicious": 2, "harmless": 50}, "results": {"X": {"category": "malicious"}, "Y": {"category": "malicious"}}}
            r = C.Result(url="u"); C.apply_vt(r, rep, "https://x.test/"); self.assertEqual(r.verdict, "warn")
            C.SETTINGS["vt_malicious_fail"] = 2
            r = C.Result(url="u"); C.apply_vt(r, rep, "https://x.test/"); self.assertEqual(r.verdict, "fail")
        finally:
            C.SETTINGS.clear(); C.SETTINGS.update(old)


class Suites(unittest.TestCase):
    def test_collections_are_refused_with_a_helpful_message(self):
        for d in ("UtilShed: 100+ free online developer tools", "All-in-one toolbox for developers online", "A collection of handy developer tools"):
            errs = run(description=d)["errors"]
            self.assertTrue(any("collection of tools" in e for e in errs), d)

    def test_single_tools_pass_and_hints_only_warn(self):
        self.assertEqual(run()["errors"], [])
        i = run(description="Handy developer tools for quick checks on the go")
        self.assertEqual(i["errors"], []); self.assertTrue(any("Possible collection" in w for w in i["warnings"]))

    def test_the_issue_116_case_is_refused(self):
        i = run(name="Free Developer & AI Utility Hub",
                description="Check Shopify catalog and redirect CSVs, batch request files, model evaluation scores and game translations in your browser.")
        self.assertTrue(any("collection of tools" in e for e in i["errors"]))

    def test_hints_only_warn(self):
        i = run(name="Peak Utility Pad")                       # "utility" alone is only a hint
        self.assertEqual(i["errors"], []); self.assertTrue(any("Possible collection" in w for w in i["warnings"]))
        i = run(description="Resize, crop, rotate, flip and convert pictures right in your browser quickly")   # five functions listed
        self.assertEqual(i["errors"], []); self.assertTrue(any("Possible collection" in w for w in i["warnings"]))
        i = run(name="Docker Hub Mirror Checker")             # "hub" is a hint, a real single tool name may contain it
        self.assertEqual(i["errors"], [])

    def test_bucket_categories_are_refused(self):
        for bad in ("Developer Toolbox", "Misc", "Other things", "Online Utilities", "General Tools"):
            self.assertTrue(any("catch-all" in e for e in run(category=F.OTHER, new_category=bad)["errors"]), bad)
        self.assertEqual(run(category=F.OTHER, new_category="Color Picker")["errors"], [])

    def test_ai_site_hosts_count_as_shared(self):
        self.assertIn(C.registrable("developer-release-checks.peakedart9.chatgpt.site"), C.SHARED_HOSTS)

    def test_the_check_comment_reads_review_not_pass_when_there_is_a_hint(self):
        import check_tool, os
        old_run, old_env = check_tool.run, os.environ.get("ISSUE_AUTHOR")
        def fake(url, use_gsb=True, use_vt=True, session=None):
            r = C.Result(url=url, final_url=url, status=200, title="Peak Utility Hub Studio")
            r.add("reachable", "pass", "HTTP 200", "availability"); return r
        try:
            check_tool.run = fake
            d = Path(tempfile.mkdtemp()); (d / "b.md").write_text(body(name="Peak Utility Pad"))
            class A: body_file = str(d / "b.md"); out = str(d / "c.md")
            S.cmd_check(A)
            text = (d / "c.md").read_text()
        finally:
            check_tool.run = old_run
        self.assertIn("REVIEW", text); self.assertIn("scope", text)

    def test_posts_on_other_peoples_platforms_are_refused(self):
        for u in ("https://artigram.cafeboon.com/p/xzpme7a", "https://bit.ly/abc123", "https://claude.site/artifacts/x", "https://www.youtube.com/watch?v=1",
                  "https://sub.medium.com/post", "https://gist.github.com/u/abc"):
            self.assertTrue(any("hosts other people's" in e for e in run(url=u)["errors"]), u)
        for u in ("https://kit.chcbz.net/tools/json-pointer/", "https://dns.google/", "https://someone.github.io/tool", "https://notmedium.com/x", "https://x.com.example.org/t"):
            self.assertFalse(any("hosts other people's" in e for e in run(url=u)["errors"]), u)

    def test_the_rules_are_told_before_submitting(self):
        intro = F.form(["Regexp"])["body"][0]["attributes"]["value"]
        guide = (Path(__file__).resolve().parent.parent / "CONTRIBUTING.md").read_text(encoding="utf-8")
        for place in (intro, guide):
            for rule in ("developers and designers", "marketing", "social media", "crypto", "gambling", "in English", "fork", "github.io"):
                self.assertIn(rule, place.replace("Marketing", "marketing").replace("Crypto", "crypto"), rule)
        self.assertIn("developers and designers", S.TOPIC_MESSAGE)

    def test_off_topic_sites_are_refused(self):
        for kw in (dict(name="Crypto Dashboard Pro"), dict(description="Track bitcoin prices and your portfolio live in one place"),
                   dict(url="https://nft-maker.example.com/app"), dict(name="Casino Royale Tools"),
                   dict(description="Compare ethereum gas fees and swap tokens across chains"), dict(name="Web3 Faucet Finder")):
            self.assertTrue(any("outside its scope" in e for e in run(**kw)["errors"]), kw)

    def test_cryptography_and_token_tools_are_fine(self):
        for kw in (dict(name="AES Encrypt Decrypt", description="Encrypt and decrypt text with AES in your browser, nothing is uploaded"),
                   dict(name="JWT Token Decoder", description="Decode and inspect JSON web tokens without sending them anywhere"),
                   dict(name="Hash Generator", description="Compute MD5, SHA-1 and SHA-256 hashes for text and files locally")):
            self.assertFalse(any("outside its scope" in e for e in run(**kw)["errors"]), kw)

    def test_page_title_topic_only_warns(self):
        import check_tool, os
        old = check_tool.run
        def fake(url, use_gsb=True, use_vt=True, session=None):
            r = C.Result(url=url, final_url=url, status=200, title="Best Crypto Trading Board")
            r.add("reachable", "pass", "HTTP 200", "availability"); return r
        try:
            check_tool.run = fake
            d = Path(tempfile.mkdtemp()); (d / "b.md").write_text(body())
            class A: body_file = str(d / "b.md"); out = str(d / "c.md")
            S.cmd_check(A)
            text = (d / "c.md").read_text()
        finally:
            check_tool.run = old
        self.assertIn("REVIEW", text); self.assertIn("outside the scope", text)

    def test_topics_can_be_switched_off(self):
        old = dict(C.SETTINGS)
        try:
            C.SETTINGS["block_topics"] = False
            self.assertEqual(run(name="Crypto Dashboard Pro")["errors"], [])
        finally:
            C.SETTINGS.clear(); C.SETTINGS.update(old)

    def test_blocking_can_be_switched_off(self):
        old = dict(C.SETTINGS)
        try:
            C.SETTINGS["block_suites"] = False
            self.assertEqual(run(description="UtilShed: 100+ free online developer tools")["errors"], [])
        finally:
            C.SETTINGS.clear(); C.SETTINGS.update(old)

    def test_per_host_limit(self):
        old = dict(C.SETTINGS)
        try:
            C.SETTINGS["max_per_host"] = 1
            # rdtoc-style: one site that already has an entry in the list
            existing = next(t for t in TOOLS if t["status"] == "active")
            host = existing["url"].split("/")[2]
            i = run(url=f"https://{host}/another-tool")
            self.assertTrue(any("already has" in e for e in i["errors"]))
            C.SETTINGS["max_per_host"] = 50
            self.assertFalse(any("already has" in e for e in run(url=f"https://{host}/another-tool")["errors"]))
        finally:
            C.SETTINGS.clear(); C.SETTINGS.update(old)

    def test_shared_platforms_count_per_tenant(self):
        old = dict(C.SETTINGS)
        try:
            C.SETTINGS["max_per_host"] = 2
            tenant = [{"id": f"t{i}", "status": "active", "url": f"https://shop.pages.dev/tool-{i}", "name": "n", "description": "d"} for i in range(2)]
            fields, checked = S.parse(body(url="https://shop.pages.dev/tool-3"))
            i = S.interpret(fields, checked, CATS, TOOLS + tenant, "octocat", today="2026-12-15")
            self.assertTrue(any("already has" in e for e in i["errors"]))                      # same tenant: refused
            fields, checked = S.parse(body(url="https://other.pages.dev/tool-1"))
            i = S.interpret(fields, checked, CATS, TOOLS + tenant, "octocat", today="2026-12-15")
            self.assertFalse(any("already has" in e for e in i["errors"]))                     # another tenant: fine
        finally:
            C.SETTINGS.clear(); C.SETTINGS.update(old)

    def test_shared_hosting_needs_a_repository_link(self):
        for u in ("https://clipport-production.up.railway.app/tools/image-compressor/", "https://someone.github.io/tool/",
                  "https://my-app.vercel.app/", "https://shop.pages.dev/x"):
            self.assertTrue(any("must link their source code" in e for e in run(url=u)["errors"]), u)
            self.assertFalse(any("must link their source code" in e for e in run(url=u, repo="https://github.com/o/r")["errors"]), u)
        self.assertFalse(any("must link their source code" in e for e in run(url="https://tools.example.com/x")["errors"]))   # own domain: not required
        old = dict(C.SETTINGS)
        try:
            C.SETTINGS["shared_host_requires_repo"] = False
            self.assertFalse(any("must link their source code" in e for e in run(url="https://someone.github.io/tool/")["errors"]))
        finally:
            C.SETTINGS.clear(); C.SETTINGS.update(old)

    def test_shared_hosts_are_exempt(self):
        old = dict(C.SETTINGS)
        try:
            C.SETTINGS["max_per_host"] = 1
            self.assertFalse(any("already has" in e for e in run(url="https://someone.github.io/tool")["errors"]))
        finally:
            C.SETTINGS.clear(); C.SETTINGS.update(old)

    def test_form_tells_people_up_front(self):
        f = F.form([c["name"] for c in CATS])
        text = str(f)
        self.assertIn("not a homepage with many tools", text); self.assertIn("collections of tools", text)


if __name__ == "__main__":
    unittest.main()
