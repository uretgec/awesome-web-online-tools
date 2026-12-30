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

    def test_generated_only_pull_requests_skip_validation(self):
        w = yaml.safe_load(text("validate.yml"))
        paths = (w.get("on") or w.get(True))["pull_request"]["paths"]       # PyYAML reads the key "on" as True
        self.assertNotIn("README.md", paths)
        self.assertFalse([p for p in paths if "ISSUE_TEMPLATE" in p])
        self.assertIn("data/**", paths); self.assertIn("tests/**", paths)

    def test_pr_guard_never_touches_code_from_the_pull_request(self):
        t = text("pr-guard.yml")
        self.assertIn("pull_request_target", t)
        self.assertNotIn("actions/checkout", t)      # never checks out or runs code from the pull request
        self.assertIn("COLLABORATOR", t)             # maintainers are not guarded
        self.assertIn("add-tool.yml", t)             # points to the form

    def test_every_submission_gets_its_own_branch_and_is_closed_after_merge(self):
        a = text("approve-to-pr.yml")
        self.assertIn('branch="add-tool/$ISSUE_NUMBER-$id"', a)
        m = text("submission-merged.yml")
        self.assertIn("merged == true", m); self.assertIn("state_reason: 'completed'", m)
        self.assertIn("user.type == 'Bot'", m)
        branch = re.search(r"/(\^add-tool\\/\(\\d\+\)[^/]+)/", m)
        self.assertTrue(branch)

    def test_weekly_check_reminds_about_waiting_submissions(self):
        t = text("health-check.yml")
        self.assertIn('--label "waiting: domain age"', t); self.assertIn("--waiting waiting.json", t); self.assertIn("ready_new", t)
        self.assertIn("'waiting: domain age'", text("check-submission.yml"))     # the label both sides rely on

    def test_weekly_check_lists_questions(self):
        t = text("health-check.yml")
        self.assertIn("--label question", t); self.assertIn("--questions questions.json", t); self.assertIn("questions_new", t)

    def test_weekly_history_is_kept_and_never_blocks_the_health_check(self):
        steps = {s.get("name"): s for s in yaml.safe_load(text("health-check.yml"))["jobs"]["check"]["steps"]}
        self.assertIs(steps["Count submissions"]["continue-on-error"], True)
        self.assertIn("history.json", steps["Load previous results"]["run"])
        self.assertIn('"$code" != 2', steps["Load previous results"]["run"])       # a network error must not look like "no history yet"
        self.assertIn("git add health.json history.json", steps["Save results for the next run"]["run"])

    def test_site_is_published_again_with_the_weekly_numbers(self):
        w = yaml.safe_load(text("pages.yml")); on = w.get("on") or w.get(True)
        self.assertEqual(on["workflow_run"]["workflows"], [yaml.safe_load(text("health-check.yml"))["name"]])
        self.assertIn("scripts/stats.py", on["push"]["paths"]); self.assertIn("--history history.json", text("pages.yml"))

    def test_readme_is_regenerated_on_its_own_branch_after_merge(self):
        t = text("readme-sync.yml")
        self.assertIn("bot/readme-sync", t); self.assertIn("signed_commit.py", t)


if __name__ == "__main__":
    unittest.main()
