import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _defaults  # noqa: F401  (pins the default settings; must come before checklib)
import stats as T


def issue(number, login="sam", url="https://a.example.com/x", state="OPEN", reason="", labels=(), created="2027-01-05"):
    return {"number": number, "author": {"login": login}, "state": state, "stateReason": reason, "createdAt": f"{created}T08:00:00Z",
            "labels": [{"name": n} for n in ("submission",) + tuple(labels)], "body": f"### Tool name\n\nX\n\n### URL\n\n{url}\n"}


def tool(id_, url, by="sam", status="active", **extra):
    return dict({"id": id_, "url": url, "status": status, "category": "regexp", "pricing": "free", "submitted_by": by}, **extra)


ISSUES = [issue(1, state="CLOSED", reason="COMPLETED", labels=["approved"]),
          issue(2, state="CLOSED", reason="NOT_PLANNED", labels=["declined: off-topic", "waiting: domain age"]),
          issue(3, labels=["waiting: domain age"]), issue(4, "eve", "https://b.example.org/", labels=["question"]),
          issue(5, "eve", "https://b.example.org/2", state="CLOSED", reason="NOT_PLANNED", labels=["over-limit"]),
          issue(6, "eve", "not a url"), issue(7, "eve", state="OPEN", reason="REOPENED", labels=["declined: off-topic"])]


class Outcome(unittest.TestCase):
    def test_every_issue_has_exactly_one_outcome(self):
        self.assertEqual([T.outcome(i) for i in ISSUES], [("accepted", ""), ("declined", "off-topic"), ("waiting", ""), ("question", ""),
                                                          ("declined", "over the limit per website"), ("open", ""), ("open", "")])
        self.assertEqual(T.outcome(issue(8, state="CLOSED", reason="NOT_PLANNED", labels=["declined"])), ("declined", "no specific reason"))
        self.assertEqual(T.outcome(issue(9, state="CLOSED", reason="NOT_PLANNED")), ("closed", ""))

    def test_counts_per_person_and_per_site(self):
        s = T.submissions(ISSUES)
        self.assertEqual(s["total"], 7); self.assertEqual(sum(s["outcomes"].values()), 7)
        self.assertEqual(dict(s["people"]["sam"]), {"accepted": 1, "declined": 1, "waiting": 1})
        self.assertEqual(sum(s["sites"]["example.com"].values()), 4)
        self.assertEqual(sum(s["sites"]["unknown"].values()), 1)                # a broken link does not stop the count
        self.assertEqual(s["reasons"], {"off-topic": 1, "over the limit per website": 1})


class ListNumbers(unittest.TestCase):
    def test_only_active_tools_and_real_submitters_count(self):
        n = T.listed([tool("a", "https://a.example.com/"), tool("b", "https://www.example.com/", "eve", client_side=True, repo="https://github.com/x/y"),
                      tool("c", "https://c.example.net/", "legacy", pricing="freemium"), tool("d", "https://d.test/", "zoe", status="archived")])
        self.assertEqual(n, {"tools": 3, "sites": 2, "submitters": 2, "free": 2, "in_browser": 1, "open_source": 1})


class Weekly(unittest.TestCase):
    def run_week(self, tmp, day, outage=False, issues=ISSUES):
        (tmp / "i.json").write_text(json.dumps(issues)); (tmp / "s.json").write_text(json.dumps({"outage": outage}))
        (tmp / "h.json").write_text(json.dumps({"tools": {"a": {"verdict": "pass"}, "b": {"verdict": "warn"}}}))
        argv = ["x", "--issues", f"{tmp}/i.json", "--health", f"{tmp}/h.json", "--status", f"{tmp}/s.json", "--history", f"{tmp}/hist.json", "--summary", f"{tmp}/o.md"]
        with mock.patch.object(T.B, "load", lambda: ([], [tool("a", "https://a.example.com/")], [], [])), \
             mock.patch.object(T.C, "now_iso", lambda: f"{day}T06:00:00+00:00"), mock.patch.object(sys, "argv", argv):
            T.main()
        return json.loads((tmp / "hist.json").read_text()), (tmp / "o.md").read_text()

    def test_history_grows_by_one_row_per_day(self):
        tmp = Path(tempfile.mkdtemp())
        h, _ = self.run_week(tmp, "2027-01-04"); self.assertEqual(len(h), 1)
        self.assertEqual((h[0]["date"], h[0]["tools"], h[0]["health"], h[0]["submissions"]["accepted"]), ("2027-01-04", 1, {"pass": 1, "warn": 1, "fail": 0}, 1))
        h, _ = self.run_week(tmp, "2027-01-04"); self.assertEqual(len(h), 1)      # a second run on the same day replaces the row
        h, text = self.run_week(tmp, "2027-01-11", issues=ISSUES + [issue(9)]); self.assertEqual([r["date"] for r in h], ["2027-01-04", "2027-01-11"])
        self.assertIn("8 (+1)", text)

    def test_a_week_without_network_does_not_record_a_false_health_result(self):
        h, _ = self.run_week(Path(tempfile.mkdtemp()), "2027-01-04", outage=True); self.assertIsNone(h[0]["health"])

    def test_history_holds_totals_only_and_summary_text_is_sanitized(self):
        tmp = Path(tempfile.mkdtemp())
        h, text = self.run_week(tmp, "2027-01-04", issues=ISSUES + [issue(10, "eve", "https://x|y`@all.test/")])
        self.assertNotIn("eve", json.dumps(h)); self.assertIn("| eve |", text); self.assertNotIn("@all", text)

    def test_a_damaged_history_is_not_overwritten(self):
        tmp = Path(tempfile.mkdtemp()); (tmp / "hist.json").write_text("{broken")
        with self.assertRaises(ValueError): self.run_week(tmp, "2027-01-04")
        self.assertEqual((tmp / "hist.json").read_text(), "{broken")


if __name__ == "__main__":
    unittest.main()
