#!/usr/bin/env python3
"""One-time cleanup of the old pull requests and issues. DRY RUN unless --apply is given.

  python scripts/legacy.py --repo owner/name --owner owner --out plan.md            # shows what would happen
  python scripts/legacy.py --repo owner/name --owner owner --out plan.md --apply    # does it

What it does (nothing is ever merged):
- clear-cut cases (adult or gambling content, already listed, unreachable, flagged as unsafe, not a tool entry):
  a short explanation is posted and the item is closed;
- everything else gets a friendly invitation to submit the tool through the "Add a tool" form and the label `legacy-queue`;
  the stale workflow closes those after about three weeks without activity.
Everything written into comments is built from fixed templates plus sanitized values.
"""
import argparse, re, subprocess, tempfile, time
from pathlib import Path

import checklib as C
import triage as T

LABEL = "legacy-queue"
LOGIN_RE = re.compile(r"^[A-Za-z0-9-]{1,39}$")
FORM = "https://github.com/{repo}/issues/new?template=add-tool.yml"

HELLO = "Hi{who}, thanks for suggesting {what}!\n\n"
FORM_LINE = "Every tool now goes through the **[Add a tool form]({form})**: it runs automatic safety checks (site reachable, HTTPS, security reputation) and asks a few quick questions (is it free to use, and how are you related to it). A maintainer then reviews it."
TEXT = {
    "invite": HELLO + "The list is now generated from data files, so changes to `README.md` like this one can no longer be merged. " + FORM_LINE +
              "\n\nPlease submit {links} there. This {kind} will be closed automatically after about three weeks without activity, so nothing is lost if you resubmit. Thank you!",
    "policy": HELLO + "Unfortunately this does not fit the content policy of the list (no adult, gambling or other illegal content), so we can't add it. Closing.",
    "duplicate": HELLO + "It is already in the list, so there is nothing to add. Closing.",
    "unreachable": HELLO + "Our automated check could not use the site ({reason}). We can only list tools that work over HTTPS. If it is fixed, please submit {links} through the **[Add a tool form]({form})**. Closing for now.",
    "unsafe": HELLO + "Our automated safety check flagged this site, so we can't list it. If you believe this is a mistake, please submit it again through the **[Add a tool form]({form})** and a maintainer will take a look. Closing for now.",
    "notool": HELLO + "This does not add a specific tool, and `README.md` is generated from data files now. " + FORM_LINE + "\n\nIf you have a tool to suggest, please use the form. Closing.",
}


def clean(s, n=120):
    return C.md_cell(s, n).replace("*", "").strip()


def render(template, item, repo):
    login = item["author"] if LOGIN_RE.match(item["author"]) else ""
    urls = [c["url"] for c in item["candidates"]][:3]
    links = ", ".join(f"`{clean(u, 80)}`" for u in urls) or "the tool"
    what = "these tools" if len(item["candidates"]) > 1 else "this tool"
    return TEXT[template].format(who=f" @{login}" if login else "", what=what, links=links,
                                 kind="pull request" if item["kind"] == "pr" else "issue",
                                 form=FORM.format(repo=repo), reason=clean(item.get("reason", ""), 100))


def plan(items, repo, owner):
    out = []
    for it in items:
        # Submissions made with the form are NOT legacy, even if they are missing the label: the check workflow owns them.
        if it.get("ours") or it.get("form_shaped") or "submission" in it.get("labels", []) \
                or it["author"].lower() == owner.lower() or LABEL in it.get("labels", []):
            continue
        act = it["action"]
        if act == "close: policy":
            t, close = "policy", True
        elif act == "close: duplicate":
            t, close = "duplicate", True
        elif act == "close: not a tool entry":
            t, close = "notool", True
        elif act == "close: unreachable or unsafe":
            unsafe = any(c.get("security") for c in it["candidates"])
            t, close = ("unsafe" if unsafe else "unreachable"), True
        else:  # import / review: invite to resubmit and keep open for a while
            t, close = "invite", False
        out.append({"kind": it["kind"], "number": it["number"], "author": it["author"], "template": t, "close": close,
                    "text": render(t, it, repo), "title": it["title"]})
    return out


def table(p):
    rows = ["# Cleanup plan", "", "| # | Author | Title | Template | Result |", "|---|---|---|---|---|"]
    for x in p:
        rows.append(f"| {'PR' if x['kind'] == 'pr' else 'issue'} #{x['number']} | {clean(x['author'], 30)} | {clean(x['title'], 60)} | {x['template']} | "
                    f"{'comment and close' if x['close'] else 'comment and label ' + LABEL} |")
    return "\n".join(rows) + "\n"


def gh(*args):
    subprocess.run(["gh", *args], check=True, capture_output=True, text=True)


def apply(p):
    gh("label", "create", LABEL, "--color", "BFD4F2", "--description", "Old submission waiting to be resubmitted through the form", "--force")
    for x in p:
        noun = "pr" if x["kind"] == "pr" else "issue"
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(x["text"])
        try:
            gh(noun, "comment", str(x["number"]), "--body-file", f.name)
            if x["close"]:
                gh(noun, "close", str(x["number"])) if noun == "pr" else gh("issue", "close", str(x["number"]), "--reason", "not planned")
            else:
                gh(noun, "edit", str(x["number"]), "--add-label", LABEL)
            print(f"done: {noun} #{x['number']} ({x['template']})")
        except subprocess.CalledProcessError as e:
            print(f"failed: {noun} #{x['number']}: {e.stderr.strip()[:200]}")
        time.sleep(3)  # stay well below GitHub's secondary rate limits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--owner", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--vt-limit", type=int, default=40)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    items, _ = T.collect(a.vt_limit)
    p = plan(items, a.repo, a.owner)
    Path(a.out).write_text(table(p), encoding="utf-8")
    print(f"{len(p)} items planned ({sum(1 for x in p if x['close'])} to close)")
    if a.apply:
        apply(p)
    else:
        print("dry run: nothing was changed")


if __name__ == "__main__":
    main()
