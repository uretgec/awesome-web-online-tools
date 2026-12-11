"""Lock in the properties that were broken once (README conflicts, unlabeled submissions, stale-closing real submissions)."""
import re, unittest
from pathlib import Path

import yaml

WF = Path(__file__).resolve().parent.parent / ".github" / "workflows"


def text(name):
    return (WF / name).read_text(encoding="utf-8")


class Workflows(unittest.TestCase):
    def test_all_workflows_parse(self):
        for f in WF.glob("*.yml"):
            yaml.safe_load(f.read_text(encoding="utf-8"))

    def test_bot_pull_requests_carry_data_only(self):
        t = text("approve-to-pr.yml")
        m = re.search(r"--paths ([^\n\\]+)", t)
        self.assertEqual(m.group(1).strip(), "data")
        self.assertIn("--check-data", t)

    def test_pull_request_validation_does_not_require_a_fresh_readme(self):
        t = text("validate.yml")
        self.assertIn("--check-data", t); self.assertNotIn("build.py --check\n", t)

    def test_submissions_are_detected_by_content_not_only_by_label(self):
        t = text("check-submission.yml")
        self.assertIn("### Tool name", t); self.assertIn("/recheck", t); self.assertIn("workflow_dispatch", t)
        self.assertIn("COLLABORATOR", t)            # /recheck is for maintainers only
        self.assertIn("legacy-queue", t)            # and clears the old-submission label

    def test_stale_closing_spares_real_submissions(self):
        t = text("legacy-stale.yml")
        self.assertIn("exempt-issue-labels: submission", t)

    def test_readme_is_regenerated_on_its_own_branch_after_merge(self):
        t = text("readme-sync.yml")
        self.assertIn("bot/readme-sync", t); self.assertIn("signed_commit.py", t)


if __name__ == "__main__":
    unittest.main()
