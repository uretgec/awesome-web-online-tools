import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent)); import _defaults  # noqa: E401  pins default settings
import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import checklib as C
import check_all as A


def res(url="https://a.test/", final="https://a.test/", title="Alpha Tool", **kw):
    r = C.Result(url=url, final_url=final, title=title, status=200, checked_at="t")
    r.add("reachable", "pass", "HTTP 200", "availability")
    for check, level, kind in kw.get("extra", []):
        r.add(check, level, f"{check} {level}", kind)
    return r


class Compare(unittest.TestCase):
    def test_domain_takeover_signals(self):
        r = res(final="https://royalclub8.net/", title="Casino")
        C.compare_with_previous(r, {"final_url": "https://a.test/", "title": "JSON Parser Online"})
        self.assertEqual(len([f for f in r.findings if f.check == "changed"]), 2)

    def test_small_changes_are_ignored(self):
        r = res(final="https://www.a.test/", title="Name Generator in Washington")
        C.compare_with_previous(r, {"final_url": "https://a.test/", "title": "Name Generator in California"})
        self.assertFalse([f for f in r.findings if f.check == "changed"])

    def test_offline_titles_and_failures_are_ignored(self):
        r = res(title="RegExr: Temporarily Offline")
        C.compare_with_previous(r, {"final_url": "https://a.test/", "title": "RegExr: Learn, Build, & Test RegEx"})
        self.assertFalse([f for f in r.findings if f.check == "changed"])
        r = C.Result(url="u"); r.add("reachable", "fail", "timeout", "availability")
        C.compare_with_previous(r, {"final_url": "https://x.test/", "title": "T"}); self.assertEqual(len(r.findings), 1)


class Accept(unittest.TestCase):
    def test_accepted_warning_no_longer_counts_but_failures_do(self):
        r = res(extra=[("content", "warn", "security"), ("virustotal", "fail", "security")])
        A.accept(r, ["content", "virustotal"])
        self.assertEqual(r.verdict, "fail")
        self.assertEqual([f.level for f in r.findings if f.check == "content"], ["info"])
        self.assertEqual([f.level for f in r.findings if f.check == "virustotal"], ["fail"])


def entry(**kw):
    h = {"verdict": "pass", "status": 200, "final_url": "https://a.test/", "title": "T", "fail_streak": 0,
         "security_flag": False, "reported": "", "issues": []}
    h.update(kw); return h


class Classify(unittest.TestCase):
    def test_kinds(self):
        sec = entry(security_flag=True, verdict="fail", issues=[{"check": "content", "level": "fail", "message": "miner", "kind": "security"}])
        self.assertEqual(A.classify(sec, 2), "security")
        self.assertEqual(A.classify(entry(fail_streak=1, verdict="fail"), 2), "once")
        self.assertEqual(A.classify(entry(fail_streak=2, verdict="fail"), 2), "down")
        red = entry(verdict="warn", issues=[{"check": "changed", "level": "warn", "message": "x", "kind": "security"}])
        self.assertEqual(A.classify(red, 2), "redirects")
        rev = entry(verdict="warn", issues=[{"check": "virustotal", "level": "warn", "message": "x", "kind": "security"}])
        self.assertEqual(A.classify(rev, 2), "review")
        blocked = entry(verdict="warn", issues=[{"check": "reachable", "level": "warn", "message": "403", "kind": "availability"}])
        self.assertEqual(A.classify(blocked, 2), "warn")

    def test_report_text_is_sanitized(self):
        h = {"a": entry(fail_streak=2, verdict="fail", final_url="", issues=[{"check": "reachable", "level": "fail", "message": "@all [x](http://e)", "kind": "availability"}])}
        text, kinds = A.report(h, 2)
        self.assertEqual(kinds, {"a": "down"}); self.assertNotIn("@all", text); self.assertNotIn("[x]", text)


class LooksDown(unittest.TestCase):
    def test_offline_page_counts_like_a_failure(self):
        r = res(); r.add("content", "warn", "page title suggests the site is offline", "availability")
        self.assertTrue(r.looks_down); self.assertFalse(r.availability_fail)
        A.accept(r, ["content"]); self.assertFalse(r.looks_down)
        self.assertFalse(res().looks_down)


class LookupFailed(unittest.TestCase):
    """The weekly run follows the same rule: a failed safety lookup is not a PASS, but it is no finding to report either."""
    def week(self, **env):
        def fake(url, session=None):
            r = C.Result(url=url, final_url=url, status=200, title="T", checked_at="t")
            r.add("reachable", "pass", "HTTP 200", "availability"); return r
        tmp = tempfile.mkdtemp()
        tools = {i: {"url": f"https://{i}.test/", "accepted": []} for i in ("a", "b")}
        argv = ["x", "--health", f"{tmp}/h.json", "--report", f"{tmp}/r.md", "--status", f"{tmp}/s.json"]
        with mock.patch.object(C, "check_basic", fake), mock.patch.object(A, "load_tools", lambda only=None: tools), \
             mock.patch.object(C, "gsb_lookup", side_effect=OSError("x")), mock.patch.object(C.VirusTotal, "report", side_effect=OSError("x")), \
             mock.patch.object(sys, "argv", argv), mock.patch.dict(os.environ):
            os.environ.pop("VT_API_KEY", None); os.environ.pop("GSB_API_KEY", None); os.environ.update(env)
            A.main()
        health = json.loads(Path(f"{tmp}/h.json").read_text())["tools"]
        self.assertEqual(json.loads(Path(f"{tmp}/s.json").read_text())["attention"], 0)
        return [health[i]["verdict"] for i in ("a", "b")]

    def test_safe_browsing_error_covers_every_tool(self):
        self.assertEqual(self.week(GSB_API_KEY="k"), ["warn", "warn"])

    def test_virustotal_error_marks_the_tool_it_failed_on(self):
        self.assertEqual(self.week(VT_API_KEY="k"), ["warn", "pass"])       # "b" was never sent, like any tool over the weekly quota


class Lifecycle(unittest.TestCase):
    """Four weekly runs: one failure, a repeat, the same problem again, then recovery."""
    def run_week(self, tmp, up):
        def fake(url, session=None):
            r = C.Result(url=url, final_url=url if up else "", status=200 if up else 0, title="T", checked_at="t")
            if up:
                r.add("reachable", "pass", "HTTP 200", "availability")
            else:
                r.add("reachable", "fail", "request timed out", "availability")
            return r
        C.check_basic, A.load_tools = fake, lambda only=None: {"a": {"url": "https://a.test/", "accepted": []}}
        sys.argv = ["x", "--health", f"{tmp}/h.json", "--report", f"{tmp}/r.md", "--status", f"{tmp}/s.json", "--no-gsb", "--no-vt"]
        os.environ.pop("VT_API_KEY", None); os.environ.pop("GSB_API_KEY", None)
        A.main()
        return json.loads(Path(f"{tmp}/s.json").read_text()), Path(f"{tmp}/r.md").exists()

    def test_lifecycle(self):
        orig = C.check_basic, A.load_tools
        try:
            tmp = tempfile.mkdtemp()
            s, rep = self.run_week(tmp, False); self.assertEqual((s["attention"], rep), (0, False))            # first failure: wait
            s, rep = self.run_week(tmp, False); self.assertEqual((s["new"], rep), (["a"], True))               # repeats: report, new
            s, rep = self.run_week(tmp, False); self.assertEqual((s["new"], rep), ([], True))                   # still broken: no new alert
            s, rep = self.run_week(tmp, True); self.assertEqual((s["attention"], rep), (0, False))              # recovered: all clear
        finally:
            C.check_basic, A.load_tools = orig


if __name__ == "__main__":
    unittest.main()
