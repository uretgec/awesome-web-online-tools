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


def waiting(number, day, title="[Add tool] Nice Tool", author="github-actions", marker="<!-- tool-check -->"):
    return {"number": number, "title": title, "comments": [
        {"author": {"login": "someone"}, "body": "is it eligible from 2020-01-01 already?"},
        {"author": {"login": author}, "body": f"{marker}\n| domain registered only 3 days ago: eligible from {day} |"}]}


class ReadyForAnotherLook(unittest.TestCase):
    def test_only_submissions_whose_date_has_come_oldest_first(self):
        found = A.ready([waiting(3, "2027-01-20"), waiting(2, "2027-01-18"), waiting(4, "2027-01-21")], "2027-01-20")
        self.assertEqual([(r["number"], r["since"], r["name"]) for r in found], [(2, "2027-01-18", "Nice Tool"), (3, "2027-01-20", "Nice Tool")])

    def test_only_the_check_comment_of_the_bot_counts(self):
        self.assertEqual(A.ready([waiting(1, "2020-01-01", author="someone"), waiting(2, "2020-01-01", marker=""),
                                  {"number": 3, "title": "x", "comments": []}], "2027-01-20"), [])

    def test_titles_are_sanitized(self):
        text = A.ready_section(A.ready([waiting(1, "2020-01-01", title="[Add tool] @all `x` [y](http://e)")], "2027-01-20"))
        self.assertNotIn("@all", text); self.assertNotIn("[y]", text); self.assertIn("#1 ", text); self.assertIn("/recheck", text)

    def week(self, tmp, items, up=True):
        def fake(url, session=None):
            r = C.Result(url=url, final_url=url, status=200, title="T", checked_at="t")
            r.add("reachable", "pass" if up else "fail", "x", "availability"); return r
        argv = ["x", "--health", f"{tmp}/h.json", "--report", f"{tmp}/r.md", "--status", f"{tmp}/s.json", "--waiting", f"{tmp}/w.json", "--no-gsb", "--no-vt"]
        Path(f"{tmp}/w.json").unlink(missing_ok=True)
        if items is not None:
            Path(f"{tmp}/w.json").write_text(json.dumps(items))
        tools = {f"t{i}": {"url": f"https://t{i}.test/", "accepted": []} for i in range(10)}
        with mock.patch.object(C, "check_basic", fake), mock.patch.object(A, "load_tools", lambda only=None: tools), mock.patch.object(sys, "argv", argv):
            A.main()
        report = Path(f"{tmp}/r.md")
        return json.loads(Path(f"{tmp}/s.json").read_text())["ready_new"], report.read_text() if report.exists() else ""

    def test_weekly_run_reports_each_submission_as_new_only_once(self):
        tmp, a, b = tempfile.mkdtemp(), waiting(1, "2020-01-01"), waiting(2, "2020-01-02")
        new, text = self.week(tmp, [a]); self.assertEqual(new, [1]); self.assertIn("Ready for another look", text)   # even with healthy tools
        new, text = self.week(tmp, [a, b]); self.assertEqual(new, [2]); self.assertIn("#1 ", text); self.assertIn("#2 ", text)
        new, text = self.week(tmp, [a, b], up=False); self.assertEqual((new, text), ([], ""))      # runner offline: nothing changes
        new, text = self.week(tmp, None); self.assertEqual((new, text), ([], ""))                  # list could not be read
        self.assertEqual(self.week(tmp, [a, b])[0], [])                                          # and nobody is announced twice
        self.assertEqual(self.week(tmp, []), ([], ""))                                           # all handled


def asked(number, *comments, title="[Add tool] Nice Tool"):
    """comments: (who, day[, text]) with who = owner, submitter, bot or other."""
    who = {"owner": ("boss", "OWNER"), "submitter": ("sam", "NONE"), "bot": ("github-actions", "NONE"), "other": ("eve", "NONE")}
    return {"number": number, "title": title, "author": {"login": "sam"}, "createdAt": "2027-01-01T08:00:00Z", "comments": [
        {"author": {"login": who[c[0]][0]}, "authorAssociation": who[c[0]][1], "createdAt": f"{c[1]}T10:00:00Z", "body": c[2] if len(c) > 2 else "text"}
        for c in comments]}


class Questions(unittest.TestCase):
    TODAY = "2027-01-30"

    def sort(self, *items):
        replied, silent = A.questions(items, self.TODAY, 14)
        return [r["number"] for r in replied], [r["number"] for r in silent]

    def test_the_last_word_decides(self):
        self.assertEqual(self.sort(asked(1, ("owner", "2027-01-10")), asked(2, ("owner", "2027-01-10"), ("submitter", "2027-01-11"))), ([2], [1]))
        self.assertEqual(self.sort(asked(1, ("submitter", "2027-01-05"), ("owner", "2027-01-06"))), ([], [1]))      # asked again

    def test_no_reply_is_listed_only_after_the_wait_oldest_first(self):
        self.assertEqual(self.sort(asked(1, ("owner", "2027-01-17"))), ([], []))
        self.assertEqual(self.sort(asked(1, ("owner", "2027-01-16")), asked(2, ("owner", "2027-01-12"))), ([], [2, 1]))

    def test_bots_other_people_and_commands_do_not_count(self):
        self.assertEqual(self.sort(asked(1, ("owner", "2027-01-10"), ("bot", "2027-01-29"), ("other", "2027-01-29"))), ([], [1]))
        self.assertEqual(self.sort(asked(1, ("owner", "2027-01-10"), ("submitter", "2027-01-11"), ("owner", "2027-01-12", "/recheck"))), ([1], []))

    def test_a_label_without_any_comment_is_not_forgotten(self):
        self.assertEqual(self.sort(asked(1)), ([], [1]))

    def test_section_is_sanitized_and_warns_about_edited_issues(self):
        text = A.questions_section(*A.questions([asked(1, ("submitter", "2027-01-11"), title="@all [x](http://e)"), asked(2)], self.TODAY, 14), 14)
        self.assertNotIn("@all", text); self.assertNotIn("[x]", text); self.assertIn("#1 ", text); self.assertIn("#2 ", text)
        self.assertIn("edited", text); self.assertIn("declined: no reply", text)

    def test_weekly_run_announces_a_question_once_and_again_after_a_reply(self):
        tmp = tempfile.mkdtemp()
        def fake(url, session=None):
            r = C.Result(url=url, final_url=url, status=200, title="T", checked_at="t"); r.add("reachable", "pass", "x", "availability"); return r
        def week(*items):
            Path(f"{tmp}/q.json").write_text(json.dumps(items))
            argv = ["x", "--health", f"{tmp}/h.json", "--report", f"{tmp}/r.md", "--status", f"{tmp}/s.json", "--questions", f"{tmp}/q.json", "--no-gsb", "--no-vt"]
            with mock.patch.object(C, "check_basic", fake), mock.patch.object(A, "load_tools", lambda only=None: {"a": {"url": "https://a.test/", "accepted": []}}), \
                 mock.patch.object(C, "now_iso", lambda: "2027-01-30T06:00:00+00:00"), mock.patch.object(sys, "argv", argv):
                A.main()
            return json.loads(Path(f"{tmp}/s.json").read_text())["questions_new"], Path(f"{tmp}/r.md").exists()
        silent = asked(1, ("owner", "2027-01-10"))
        self.assertEqual(week(silent), ([1], True)); self.assertEqual(week(silent), ([], True))
        self.assertEqual(week(asked(1, ("owner", "2027-01-10"), ("submitter", "2027-01-29"))), ([1], True))
        self.assertEqual(week(), ([], False))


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
