#!/usr/bin/env python3
"""Commit the working-tree changes under --paths to an existing branch through GitHub's GraphQL API.

A plain `git commit` made in a workflow has no signing key, so repositories that require verified signatures reject it.
Commits created with the createCommitOnBranch mutation are signed by GitHub itself (author: the token owner,
github-actions[bot] for GITHUB_TOKEN), so they show as Verified.

  python scripts/signed_commit.py --repo owner/name --branch add-tool/x --message "Add tool: x" --paths data README.md

Needs the `gh` CLI with GH_TOKEN set, and the branch must already exist on GitHub at the commit you started from.
Only regular files (mode 100644) are supported, which is all this repository contains.
"""
import argparse, base64, json, subprocess, sys
from pathlib import Path

QUERY = "mutation($input: CreateCommitOnBranchInput!) { createCommitOnBranch(input: $input) { commit { oid url } } }"


def changes(paths, cwd="."):
    """Returns (added_or_modified, deleted) path lists from `git status`, limited to --paths."""
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "-z", "--"] + list(paths),
                         cwd=cwd, capture_output=True, text=True, check=True).stdout
    parts, upserts, deletes, i = out.split("\0"), [], [], 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 4:
            continue
        status, path = entry[:2], entry[3:]
        if status[0] in "RC":          # renames list the old path as the next token
            deletes.append(parts[i]) if status[0] == "R" else None
            i += 1
        if "D" in status:
            deletes.append(path)
        else:
            upserts.append(path)
    return sorted(set(upserts)), sorted(set(deletes) - set(upserts))


def build_payload(repo, branch, head_oid, message, files, deletions):
    """files: list of (path, bytes)."""
    return {"query": QUERY, "variables": {"input": {
        "branch": {"repositoryNameWithOwner": repo, "branchName": branch},
        "message": {"headline": message},
        "expectedHeadOid": head_oid,
        "fileChanges": {
            "additions": [{"path": p, "contents": base64.b64encode(b).decode()} for p, b in files],
            "deletions": [{"path": p} for p in deletions],
        }}}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--branch", required=True)
    ap.add_argument("--message", required=True)
    ap.add_argument("--paths", nargs="+", required=True)
    a = ap.parse_args()
    upserts, deletes = changes(a.paths)
    if not upserts and not deletes:
        sys.exit("nothing to commit")
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    payload = build_payload(a.repo, a.branch, head, a.message.splitlines()[0][:200],
                            [(p, Path(p).read_bytes()) for p in upserts], deletes)
    r = subprocess.run(["gh", "api", "graphql", "--input", "-"], input=json.dumps(payload), capture_output=True, text=True)
    try:
        data = json.loads(r.stdout)
    except ValueError:
        data = {}
    if r.returncode != 0 or data.get("errors") or not data.get("data", {}).get("createCommitOnBranch"):
        sys.exit(f"commit failed: {data.get('errors') or r.stderr.strip() or r.stdout.strip()}")
    c = data["data"]["createCommitOnBranch"]["commit"]
    print(f"created signed commit {c['oid']} ({len(upserts)} changed, {len(deletes)} deleted)")


if __name__ == "__main__":
    main()
