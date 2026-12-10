#!/usr/bin/env python3
"""Maintainer helpers. They only edit one tool file and rebuild README/site; nothing touches the network.

  python scripts/maintain.py archive <id> "reason"   # drop a tool from the list (kept in data/ with the reason)
  python scripts/maintain.py accept <id> <check>     # a warning you reviewed and accept, for example: reachable
"""
import argparse, json, re, subprocess, sys
from datetime import date
from pathlib import Path

import yaml
import build as B


def tool_path(tool_id, root=B.DATA / "tools"):
    p = Path(root) / f"{tool_id}.yml"
    if not B.SLUG_RE.match(tool_id) or not p.exists():
        sys.exit(f"no such tool: {tool_id}")
    return p


def archive(path, reason, today=None):
    text = path.read_text(encoding="utf-8")
    if re.search(r"^status: archived", text, re.M):
        sys.exit("already archived")
    new, n = re.subn(r"^status: active.*$", "status: archived    # active | archived", text, flags=re.M)
    if n != 1:
        sys.exit("could not find the 'status: active' line")
    new = new.rstrip("\n") + f"\narchived_at: '{today or date.today().isoformat()}'\narchived_reason: {json.dumps(reason, ensure_ascii=False)}\n"
    path.write_text(new, encoding="utf-8")


def accept(path, check):
    if check not in B.ACCEPTABLE:
        sys.exit(f"check must be one of: {', '.join(sorted(B.ACCEPTABLE))}")
    text = path.read_text(encoding="utf-8")
    current = (yaml.safe_load(text) or {}).get("accepted_warnings") or []
    merged = sorted(set(current) | {check})
    line = f"accepted_warnings: [{', '.join(merged)}]"
    if re.search(r"^accepted_warnings:.*$", text, re.M):
        new = re.sub(r"^accepted_warnings:.*$", line, text, flags=re.M)
    else:
        new = text.rstrip("\n") + "\n" + line + "\n"
    path.write_text(new, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("archive"); a.add_argument("id"); a.add_argument("reason")
    c = sub.add_parser("accept"); c.add_argument("id"); c.add_argument("check")
    args = ap.parse_args()
    p = tool_path(args.id)
    archive(p, args.reason) if args.cmd == "archive" else accept(p, args.check)
    subprocess.run([sys.executable, str(Path(__file__).with_name("build.py"))], check=True)
    print(f"updated {p.name}; review with git diff, then commit")


if __name__ == "__main__":
    main()
