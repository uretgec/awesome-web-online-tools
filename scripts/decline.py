#!/usr/bin/env python3
"""Message for a declined submission. A maintainer adds a label such as `declined: collection` to the issue;
the workflow posts this message and closes the issue. Only the author's login is taken from the issue, and it is validated.

  python scripts/decline.py --label "declined: collection" --author octocat --repo owner/name --out comment.md
"""
import argparse
import re
import sys
from pathlib import Path

LOGIN_RE = re.compile(r"^[A-Za-z0-9-]{1,39}$")
FORM = "https://github.com/{repo}/issues/new?template=add-tool.yml"

# label -> (colour, short reason shown to the submitter)
LABELS = {
    "declined": ("B60205", "it is not the right fit for the list right now"),
    "declined: collection": ("B60205", "this site is a collection of many tools. The list holds the specific tools people like and use, "
                                       "one entry per tool, so a whole collection cannot be added. If there is one tool on it you use "
                                       "regularly, please submit that tool's own page in its category"),
    "declined: unsafe": ("B60205", "our automatic safety checks flagged this site"),
    "declined: policy": ("B60205", "it does not fit the content policy of the list (the core of the tool must be free to use, work over "
                                   "HTTPS, and have no adult, gambling or other illegal content)"),
    "declined: off-topic": ("B60205", "it is outside the scope of the list, which focuses on web tools for developers and designers. "
                            "Marketing, business and social media tools, and crypto, blockchain, trading, gambling and adult sites are not accepted"),
    "declined: no reply": ("B60205", "we asked a question here and did not get an answer. If you are still interested, reply here "
                                     "and we will take another look"),
    "declined: duplicate": ("B60205", "a very similar tool is already in the list, or this website already has the maximum number of entries"),
}


def render(label, author, repo):
    if label not in LABELS:
        sys.exit(f"unknown decline label: {label!r}")
    who = f" @{author}" if LOGIN_RE.match(author or "") else ""
    return (f"Hi{who}, thank you for the suggestion!\n\n"
            f"After reviewing it we can't add this to the list: {LABELS[label][1]}.\n\n"
            f"You are always welcome to submit another tool through the **[Add a tool form]({FORM.format(repo=repo)})**. "
            f"Closing this issue.\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--author", default="")
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    Path(a.out).write_text(render(a.label, a.author, a.repo), encoding="utf-8")


if __name__ == "__main__":
    main()
