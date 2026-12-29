import re, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import decline as D

WF = Path(__file__).resolve().parent.parent / ".github" / "workflows"


class Decline(unittest.TestCase):
    def test_every_label_has_a_message_with_the_form_link(self):
        for label in D.LABELS:
            t = D.render(label, "octocat", "o/r")
            self.assertIn("@octocat", t); self.assertIn("https://github.com/o/r/issues/new?template=add-tool.yml", t)
            self.assertIn("Closing this issue", t)

    def test_collection_message_explains_what_to_do(self):
        t = D.render("declined: collection", "octocat", "o/r")
        self.assertIn("collection of many tools", t); self.assertIn("one tool on it you use", t)

    def test_no_reply_message_leaves_the_door_open(self):
        t = D.render("declined: no reply", "octocat", "o/r")
        self.assertIn("did not get an answer", t); self.assertIn("reply here", t)

    def test_unknown_label_and_bad_login(self):
        with self.assertRaises(SystemExit): D.render("declined: nonsense", "x", "o/r")
        t = D.render("declined", "a b; rm -rf /", "o/r")
        self.assertNotIn("@a b", t); self.assertTrue(t.startswith("Hi, thank you"))

    def test_workflow_is_maintainer_only_and_labels_are_created_automatically(self):
        wf = (WF / "decline.yml").read_text()
        self.assertIn("admin|maintain|write", wf); self.assertIn("not planned", wf)
        self.assertIn("startsWith(github.event.label.name, 'declined')", wf)
        check = (WF / "check-submission.yml").read_text()
        for label in D.LABELS:
            self.assertIn(f"'{label}'", check, label)   # every decline label is created by the check workflow


if __name__ == "__main__":
    unittest.main()
