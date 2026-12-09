import base64, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import signed_commit as S


def git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


class SignedCommit(unittest.TestCase):
    def test_changes_lists_adds_edits_deletes_only_in_paths(self):
        d = Path(tempfile.mkdtemp())
        git(d, "init", "-q"); git(d, "config", "user.email", "a@b.c"); git(d, "config", "user.name", "t")
        (d / "data").mkdir(); (d / "data" / "old.yml").write_text("x"); (d / "README.md").write_text("a")
        git(d, "add", "."); git(d, "commit", "-qm", "init")
        (d / "data" / "new.yml").write_text("n"); (d / "README.md").write_text("b"); (d / "data" / "old.yml").unlink()
        (d / "body.md").write_text("untracked and outside the paths")
        up, de = S.changes(["data", "README.md"], cwd=d)
        self.assertEqual((up, de), (["README.md", "data/new.yml"], ["data/old.yml"]))

    def test_payload_shape(self):
        p = S.build_payload("o/r", "add-tool/x", "abc123", "Add tool: x", [("a.txt", b"hi")], ["b.txt"])
        i = p["variables"]["input"]
        self.assertEqual(i["branch"], {"repositoryNameWithOwner": "o/r", "branchName": "add-tool/x"})
        self.assertEqual(i["expectedHeadOid"], "abc123")
        self.assertEqual(base64.b64decode(i["fileChanges"]["additions"][0]["contents"]), b"hi")
        self.assertEqual(i["fileChanges"]["deletions"], [{"path": "b.txt"}])
        self.assertIn("createCommitOnBranch", p["query"])


if __name__ == "__main__":
    unittest.main()
