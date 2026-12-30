import json, re, sys, tempfile, unittest
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _defaults  # noqa: F401  (pins the default settings; must come before checklib)
import stats as T
from _fixtures import CATS

ROW = {"date": "2027-01-11", "health": {"pass": 8, "warn": 1, "fail": 1},
       "submissions": {"total": 20, "accepted": 10, "declined": 4, "waiting": 3, "question": 1, "open": 1, "closed": 1}}


def tool(n, day, by="sam", **extra):
    return dict({"id": f"t{n}", "name": f"T{n}", "url": f"https://t{n}.example{n}.com/", "status": "active", "category": "regexp", "pricing": "free",
                 "description": "x", "submitted_by": by, "added_at": day}, **extra)


TOOLS = [tool(1, "2018-03-01", "legacy"), tool(2, "2026-12-29"), tool(3, "2027-01-03"), tool(4, "2027-01-12", "eve", category="json-viewer"),
         tool(5, "2027-01-12", status="archived")]


def page(tools=TOOLS, history=(ROW,), cats=CATS, today="2027-01-14"):
    return T.render_page(cats, tools, list(history), today)


class Weeks(unittest.TestCase):
    def test_monday_weeks_with_empty_ones_kept_and_the_old_list_left_out(self):
        self.assertEqual(T.weeks(TOOLS, "2027-01-20"), [("2026-12-28", 2), ("2027-01-04", 0), ("2027-01-11", 1), ("2027-01-18", 0)])

    def test_only_the_last_year_is_drawn(self):
        w = T.weeks(TOOLS, "2029-01-20"); self.assertEqual(len(w), 52); self.assertEqual(w[-1][0], "2029-01-15")

    def test_no_submissions_yet(self):
        self.assertEqual(T.weeks(TOOLS[:1], "2027-01-20"), [])
        self.assertNotIn("per week", page(TOOLS[:1]))


class Page(unittest.TestCase):
    def test_headline_and_categories(self):
        p = page()
        self.assertIn("4 tools from 4 websites, with submissions from 2 people", p)
        self.assertLess(p.index("?category=regexp"), p.index("?category=json-viewer"))          # biggest first
        self.assertNotIn("?category=crontab", p); self.assertNotIn("{{", p)

    def test_outcomes_add_up_and_percentages_are_right(self):
        self.assertEqual(T.outcome_groups(ROW["submissions"]), [("Accepted", 10), ("Not accepted", 5), ("Waiting until the domain is old enough", 3), ("In review", 2)])
        self.assertIn("50%", page()); self.assertIn("20 submissions", page())

    def test_health_uses_the_last_week_that_had_a_result(self):
        p = page(history=[ROW, dict(ROW, date="2027-01-18", health=None)])
        self.assertIn("8 of 10 tools passed every check on January 11, 2027", p)

    def test_page_works_before_there_is_any_history(self):
        p = page(history=[]); self.assertIn("4 tools", p); self.assertNotIn("passed every check", p); self.assertNotIn("What happened", p)

    def test_no_names_no_scripts_nothing_from_outside(self):
        p = page()
        self.assertNotRegex(p, r"\b(sam|eve)\b"); self.assertNotIn("example2.com", p)
        self.assertNotIn("<script", p); self.assertNotIn("script-src", p); self.assertIn("default-src 'none'", p)
        self.assertNotIn("prefers-color-scheme", p); self.assertIsNone(re.search(r"<(?:img|iframe)|<link[^>]+stylesheet|@import|url\(", p))

    def test_category_names_are_escaped(self):
        p = page(cats=[dict(c, name="<b>x</b> & y") if c["id"] == "regexp" else c for c in CATS])
        self.assertNotIn("<b>x</b>", p); self.assertIn("&lt;b&gt;x&lt;/b&gt; &amp; y", p)

    def test_html_is_balanced(self):
        stack, void = [], {"meta", "link", "br", "input"}
        class P(HTMLParser):
            def handle_starttag(self, t, a): stack.append(t) if t not in void else None
            def handle_endtag(self, t): assert stack.pop() == t, t
        P().feed(page()); self.assertEqual(stack, [])


class History(unittest.TestCase):
    def test_missing_or_damaged_history_never_stops_the_site(self):
        d = Path(tempfile.mkdtemp()); (d / "bad.json").write_text("{oops"); (d / "ok.json").write_text(json.dumps([ROW]))
        self.assertEqual((T.load_history(None), T.load_history(d / "none.json"), T.load_history(d / "bad.json")), ([], [], []))
        self.assertEqual(T.load_history(d / "ok.json"), [ROW])


if __name__ == "__main__":
    unittest.main()
