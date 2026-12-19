#!/usr/bin/env python3
"""Maintainer helpers. They only edit one tool file and rebuild README/site; nothing touches the network.

  python scripts/maintain.py archive <id> "reason"   # drop a tool from the list (kept in data/ with the reason)
  python scripts/maintain.py accept <id> <check>     # a warning you reviewed and accept, for example: reachable
  python scripts/maintain.py scan                    # list listed tools whose name/description/link hit the blocked words
"""
import argparse, json, re, subprocess, sys
from datetime import date
from urllib.parse import urlparse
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


def scan(tools=None, cfg=None):
    """Active tools that today's rules would refuse (collection names, off-topic words). Read-only."""
    import settings as ST
    cfg = cfg or ST.load()
    topic = ST.words_re(cfg["blocked_topic_words"]); block = ST.words_re(cfg["suite_block_words"])
    hits = []
    for t in tools if tools is not None else B.load()[1]:
        if t["status"] != "active":
            continue
        text = f"{t['name']} {t['description']} {t['url']}"
        why = [w for w, rx, only in (("off-topic", topic, text), ("collection name", block, t["name"])) if rx and rx.search(only)]
        host = (urlparse(t["url"]).hostname or "").lower().removeprefix("www.")
        if any(host == b.lower() or host.endswith("." + b.lower()) for b in cfg["blocked_hosts"]):
            why.append("blocked host")
        import checklib as _C
        if cfg.get("shared_host_requires_repo") and _C.registrable(host) in _C.SHARED_HOSTS and not t.get("repo"):
            why.append("shared hosting without a repository link")
        if why:
            hits.append((t["id"], ", ".join(why)))
    return hits


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan")
    a = sub.add_parser("archive"); a.add_argument("id"); a.add_argument("reason")
    c = sub.add_parser("accept"); c.add_argument("id"); c.add_argument("check")
    args = ap.parse_args()
    if args.cmd == "scan":
        hits = scan()
        print("\n".join(f"{i}: {why}" for i, why in hits) or "nothing found")
        return
    p = tool_path(args.id)
    archive(p, args.reason) if args.cmd == "archive" else accept(p, args.check)
    subprocess.run([sys.executable, str(Path(__file__).with_name("build.py"))], check=True)
    print(f"updated {p.name}; review with git diff, then commit")


if __name__ == "__main__":
    main()
