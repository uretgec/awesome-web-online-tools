#!/usr/bin/env python3
"""One-time triage of the open pull requests and issues (read-only: it never comments, closes or merges).

  python scripts/triage.py --out triage.md --json triage.json

Needs the `gh` CLI with GH_TOKEN. Everything from pull requests and issues is untrusted text: it is only parsed with
regular expressions and printed as sanitized markdown. For every link a pull request adds, the same safety checks as
for new submissions run (reachable, HTTPS, Safe Browsing / VirusTotal when the keys are set).
"""
import argparse, json, os, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import requests
import build as B
import checklib as C

LINK_RE = re.compile(r"\[([^\]]{1,80})\]\((https?://[^)\s]+)\)(?:\s*[-–:]\s*(.{0,200}))?")
URL_RE = re.compile(r"https?://[^\s)>\]\"']+")
ADULT_RE = re.compile(r"nsfw|adult|porn|xxx|\bsex|nude|escort|casino|\bbet(?:ting)?\b|gambl|onlyfans|hentai", re.I)
OWN_REPO = "github.com/uretgec/awesome-web-online-tools"


def run_gh(args):
    out = subprocess.run(["gh"] + args, capture_output=True, text=True, check=True).stdout
    return json.loads(out) if out.lstrip().startswith(("[", "{")) else out


def parse_diff(diff):
    """Returns files touched, links added, headings added (new categories)."""
    files = set(re.findall(r"^diff --git a/(\S+) b/", diff, re.M))
    links, headings = [], []
    for line in diff.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        text = line[1:]
        m = LINK_RE.search(text)
        if m:
            links.append({"name": m.group(1).strip(), "url": m.group(2).strip(), "desc": (m.group(3) or "").strip()})
        h = re.match(r"#{2,4}\s+(.{2,60})$", text)
        if h:
            headings.append(h.group(1).strip())
    return {"files": sorted(files), "links": links, "headings": headings}


def urls_in_text(text):
    return [u.rstrip(".,;") for u in URL_RE.findall(text or "") if OWN_REPO not in u][:3]


def guess_category(title, cats):
    t = title.lower()
    best = ""
    for c in cats:
        if c["name"].lower() in t and len(c["name"]) > len(best):
            best = c["name"]
    return best


def flags_for(title, cand, tools):
    fl = []
    if ADULT_RE.search(f"{title} {cand['name']} {cand['url']} {cand['desc']}"):
        fl.append("adult or gambling wording")
    p = urlparse(cand["url"])
    if p.scheme != "https":
        fl.append("http only")
    host, full = B.norm_url(cand["url"]) if p.hostname else ("", "")
    for t in tools:
        th, tf = B.norm_url(t["url"])
        if full and tf == full:
            fl.append("already listed" if t["status"] == "active" else "was archived: " + str(t.get("archived_reason", "")))
            break
        if host and th == host and t["status"] == "active":
            fl.append(f"same site as {t['id']}")
    return fl


def decide(item):
    """Suggested action only. Order matters: the first matching rule wins."""
    if item["kind"] == "pr" and item.get("ours"):
        return "ours: leave", "created by the submission workflow"
    if item.get("other_files"):
        return "review", "touches files other than README.md: " + ", ".join(item["other_files"][:3])
    cands = item["candidates"]
    if not cands:
        return ("close: not a tool entry", "no tool link found; ask the author to use the form") if item["kind"] == "pr" else ("review", "no link found")
    if any("adult" in f for c in cands for f in c["flags"]):
        return "close: policy", "adult or gambling wording"
    if all(any(f.startswith("already listed") for f in c["flags"]) for c in cands):
        return "close: duplicate", "already in the list"
    if any(f.startswith("was archived") for c in cands for f in c["flags"]):
        return "review", "was archived before: " + next(f for c in cands for f in c["flags"] if f.startswith("was archived"))
    if any(c.get("verdict") == "fail" for c in cands):
        bad = next(c for c in cands if c.get("verdict") == "fail")
        return "close: unreachable or unsafe", bad.get("why", "check failed")
    if any(c.get("verdict") == "warn" for c in cands) or any(f.startswith("same site") for c in cands for f in c["flags"]):
        return "review", "warnings; see the check column"
    return "import", "passes all checks"


def sanitize(s, n=80):
    return C.md_cell(s, n)


def check_candidates(items, tools_cache, vt_limit):
    urls = sorted({c["url"] for it in items for c in it["candidates"]})
    with ThreadPoolExecutor(6) as ex:
        results = dict(zip(urls, ex.map(lambda u: C.check_basic(u, requests.Session()), urls)))
    session = requests.Session()
    gkey, vkey = os.environ.get("GSB_API_KEY"), os.environ.get("VT_API_KEY")
    if gkey:
        try:
            matches = C.gsb_lookup([r.url for r in results.values()] + [r.final_url for r in results.values() if r.final_url], gkey, session)
            for r in results.values():
                C.apply_gsb(r, matches)
        except Exception as e:
            print(f"Safe Browsing failed ({type(e).__name__})")
    if vkey:
        vt, done = C.VirusTotal(vkey, session), 0
        for u, r in results.items():
            if done >= vt_limit:
                break
            if r.dns_fail or r.verdict == "fail" and r.availability_fail and not r.security_flag:
                continue
            try:
                C.apply_vt(r, vt.report(r.final_url or u), r.final_url or u)
                done += 1
            except Exception as e:
                print(f"VirusTotal failed ({type(e).__name__}); stopping VT")
                break
    return results


def collect(vt_limit):
    """Reads open PRs and issues from GitHub and returns the triaged items (read-only)."""
    cats, tools, errors, _ = B.load()
    prs = run_gh(["pr", "list", "--state", "open", "--limit", "200", "--json", "number,title,author,createdAt,headRefName,body,labels"])
    issues = run_gh(["issue", "list", "--state", "open", "--limit", "200", "--json", "number,title,author,createdAt,labels,body"])

    items = []
    for p in prs:
        diff = run_gh(["pr", "diff", str(p["number"])])
        d = parse_diff(diff if isinstance(diff, str) else "")
        other = [f for f in d["files"] if f != "README.md"]
        cands = [dict(l, flags=[]) for l in d["links"]][:5]
        items.append({"kind": "pr", "number": p["number"], "title": p["title"], "author": (p.get("author") or {}).get("login", "?"),
                      "created": p["createdAt"][:10], "candidates": cands, "other_files": other, "new_headings": d["headings"],
                      "ours": p["headRefName"].startswith("add-tool/"), "labels": [l["name"] for l in p.get("labels", [])]})
    for i in issues:
        if any(l["name"] in ("submission", "health", "broken-report") for l in i.get("labels", [])):
            continue  # handled by the workflows
        urls = urls_in_text(i.get("body") or "") + urls_in_text(i["title"])
        items.append({"kind": "issue", "number": i["number"], "title": i["title"], "author": (i.get("author") or {}).get("login", "?"),
                      "created": i["createdAt"][:10], "candidates": [{"name": i["title"], "url": u, "desc": "", "flags": []} for u in urls[:2]],
                      "other_files": [], "new_headings": [], "ours": False, "labels": [l["name"] for l in i.get("labels", [])],
                      "form_shaped": "### Tool name" in (i.get("body") or "")})

    for it in items:
        for c in it["candidates"]:
            c["flags"] = flags_for(it["title"], c, tools)
    results = check_candidates([it for it in items if not it["ours"]], {}, vt_limit)
    seen = {}
    for it in items:
        for c in it["candidates"]:
            r = results.get(c["url"])
            if r:
                c["verdict"] = r.verdict
                c["security"] = r.security_flag
                c["why"] = "; ".join(f.message for f in r.findings if f.level == "fail")[:160] or "check failed"
                c["suggested"] = r.suggested_url
                c["warn"] = "; ".join(f.message for f in r.findings if f.level == "warn")[:200]
            key = B.norm_url(c["url"])[1] if urlparse(c["url"]).hostname else c["url"]
            seen.setdefault(key, []).append(f"{'PR' if it['kind'] == 'pr' else 'issue'} #{it['number']}")
        it["action"], it["reason"] = decide(it)
        it["category_guess"] = guess_category(it["title"], cats)
    for it in items:  # the same link submitted more than once in the queue
        me = f"{'PR' if it['kind'] == 'pr' else 'issue'} #{it['number']}"
        others = sorted({o for c in it["candidates"] for o in seen.get(B.norm_url(c["url"])[1] if urlparse(c["url"]).hostname else c["url"], []) if o != me})
        it["also_in"] = others
        if others and it["action"] == "import":
            it["reason"] += "; also submitted in " + ", ".join(others)
        if it["action"] == "review":
            warns = "; ".join(c["warn"] for c in it["candidates"] if c.get("warn"))
            if warns:
                it["reason"] = warns
    return items, cats


ORDER = {"import": 0, "review": 1, "close: duplicate": 2, "close: policy": 3, "close: unreachable or unsafe": 4,
         "close: not a tool entry": 5, "ours: leave": 6}


def render(items):
    items = sorted(items, key=lambda x: (ORDER.get(x["action"], 9), x["number"]))
    counts = {}
    for it in items:
        counts[it["action"]] = counts.get(it["action"], 0) + 1
    out = ["# Triage of open pull requests and issues", "",
           "Suggestions only. Nothing was commented, closed or merged. "
           "A check mark means the site is reachable over HTTPS and not flagged. It says nothing about quality or fit.", "",
           "Totals: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: ORDER.get(kv[0], 9))), "",
           "| Suggested | # | Author | Opened | Title | Links (first 3) | Category guess | Why |", "|---|---|---|---|---|---|---|---|"]
    icon = {"pass": "✅", "warn": "⚠️", "fail": "❌"}
    for it in items:
        links = "<br>".join(f"{icon.get(c.get('verdict'), '-')} `{sanitize(c['url'], 55)}`" for c in it["candidates"][:3]) or "-"
        if len(it["candidates"]) > 3:
            links += f"<br>(+{len(it['candidates']) - 3})"
        out.append(f"| {it['action']} | {'PR' if it['kind'] == 'pr' else 'issue'} #{it['number']} | {sanitize(it['author'], 30)} | {it['created']} | "
                   f"{sanitize(it['title'], 70)} | {links} | {sanitize(it['category_guess'], 30) or '-'} | {sanitize(it['reason'], 200)} |")
    return "\n".join(out) + "\n", counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--json")
    ap.add_argument("--vt-limit", type=int, default=40)
    a = ap.parse_args()
    items, _ = collect(a.vt_limit)
    text, counts = render(items)
    Path(a.out).write_text(text, encoding="utf-8")
    if a.json:
        Path(a.json).write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)} items: {counts}")


if __name__ == "__main__":
    main()
