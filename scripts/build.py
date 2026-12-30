#!/usr/bin/env python3
"""Build README.md and the GitHub Pages site from data/.

Usage:
  python scripts/build.py            # validate, write README.md and site/
  python scripts/build.py --check    # validate only; fail if README.md is stale
"""
import argparse, datetime, html, json, re, sys
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlparse
import yaml
import formspec
import settings

ROOT = Path(__file__).resolve().parent.parent
DATA, TPL = ROOT / "data", ROOT / "templates"
ISSUE_URL = "https://github.com/uretgec/awesome-web-online-tools/issues/new?template=add-tool.yml"
SITE_URL = "https://uretgec.github.io/awesome-web-online-tools/"
RECENT = 30   # tools in the "Recently added" view and in the RSS feed
REPORT_URL = ISSUE_URL.replace("add-tool.yml", "report-broken.yml")
GROUPS = [("tools", "Web Online Tools"), ("services", "Web Online Services")]
PRICING = {"free": "🆓", "freemium": "💰"}
STATUSES = {"active", "archived"}
ACCEPTABLE = {"content", "redirects", "changed", "cloaking", "categories", "virustotal", "https", "domain", "reachable", "unverified"}
REQUIRED = ["name", "url", "category", "description", "pricing", "status", "added_at", "submitted_by"]
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def gh_anchor(text):
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")


def md_escape(text):
    return re.sub(r"([\[\]\\])", r"\\\1", text)


def norm_url(url):
    p = urlparse(url)
    host = (p.hostname or "").lower().removeprefix("www.")
    return host, f"{host}{p.path.rstrip('/')}{('?' + p.query) if p.query else ''}"


def load():
    errors, warnings = [], []
    cats = yaml.safe_load((DATA / "categories.yml").read_text(encoding="utf-8")) or []
    cat_ids, cat_names = set(), set()
    for c in cats:
        if c.get("name", "").casefold() in cat_names:
            errors.append(f"categories.yml: duplicate name {c.get('name')!r}")
        cat_names.add(c.get("name", "").casefold())
        if not SLUG_RE.match(c.get("id", "")):
            errors.append(f"categories.yml: bad id {c.get('id')!r}")
        if c.get("group") not in dict(GROUPS):
            errors.append(f"categories.yml: {c.get('id')}: group must be tools|services")
        if c["id"] in cat_ids:
            errors.append(f"categories.yml: duplicate id {c['id']}")
        cat_ids.add(c["id"])

    errors += settings.validate()
    block = settings.words_re(settings.load()["suite_block_words"])
    for c in cats:
        if block and block.search(c.get("name", "")):
            warnings.append(f"categories.yml: category {c['name']!r} looks like a collection bucket; consider removing it")
    tools, seen_full, seen_host = [], {}, {}
    for f in sorted((DATA / "tools").glob("*.yml")):
        t = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        t["id"] = f.stem
        where = f"tools/{f.name}"
        if not SLUG_RE.match(f.stem):
            errors.append(f"{where}: file name must be lowercase-with-dashes")
        for k in REQUIRED:
            if not t.get(k):
                errors.append(f"{where}: missing '{k}'")
            elif k != "added_at" and not isinstance(t[k], str):
                errors.append(f"{where}: '{k}' is not read as text; put quotes around it")
        if errors and any(e.startswith(where) for e in errors):
            continue
        if t["category"] not in cat_ids:
            errors.append(f"{where}: unknown category '{t['category']}'")
        if t["pricing"] not in PRICING:
            errors.append(f"{where}: pricing must be one of {sorted(PRICING)}")
        if t["status"] not in STATUSES:
            errors.append(f"{where}: status must be one of {sorted(STATUSES)}")
        p = urlparse(t["url"])
        if p.scheme not in ("http", "https") or not p.hostname:
            errors.append(f"{where}: url must start with http:// or https://")
        else:
            if p.scheme == "http":
                warnings.append(f"{where}: url is http, not https")
            host, full = norm_url(t["url"])
            if full in seen_full:
                errors.append(f"{where}: duplicate of {seen_full[full]}")
            seen_full[full] = f.name
            if host in seen_host:
                warnings.append(f"{where}: same host as {seen_host[host]}")
            seen_host.setdefault(host, f.name)
        if len(t["description"]) > 160:
            errors.append(f"{where}: description longer than 160 chars")
        if "\n" in t["description"]:
            errors.append(f"{where}: description must be one line")
        acc = t.get("accepted_warnings", [])
        if not isinstance(acc, list) or not set(acc) <= ACCEPTABLE:
            errors.append(f"{where}: accepted_warnings must be a list of {sorted(ACCEPTABLE)}")
        if t.get("repo") and urlparse(str(t["repo"])).scheme != "https":
            errors.append(f"{where}: repo must be an https URL")
        tools.append(t)
    return cats, tools, errors, warnings


def line(t):
    badges = PRICING[t["pricing"]]
    if t.get("featured"):
        badges += " ⭐"
    if t.get("repo"):
        badges += f" [🔓]({t['repo']})"
    return f"- [{md_escape(t['name'])}]({t['url']}) - {md_escape(t['description'])} {badges}"


def render_readme(cats, tools):
    active = [t for t in tools if t["status"] == "active"]
    by_cat = {}
    for t in active:
        by_cat.setdefault(t["category"], []).append(t)
    toc, body = [], []
    used = 0
    for gid, gname in GROUPS:
        gcats = sorted((c for c in cats if c["group"] == gid and c["id"] in by_cat),
                       key=lambda c: c["name"].casefold())
        if not gcats:
            continue
        toc.append(f"- [{gname}](#{gh_anchor(gname)})")
        body.append(f"## {gname}\n")
        for c in gcats:
            used += 1
            items = sorted(by_cat[c["id"]], key=lambda t: (not t.get("featured"), t["name"].casefold()))
            toc.append(f"  - [{c['name']}](#{gh_anchor(c['name'])}) ({len(items)})")
            body.append(f"### {c['name']}\n")
            body.extend(line(t) for t in items)
            body.append("")
    out = (TPL / "README.md.tpl").read_text(encoding="utf-8")
    for k, v in {"{{COUNT}}": str(len(active)), "{{CATEGORY_COUNT}}": str(used),
                 "{{TOC}}": "\n".join(toc), "{{CONTENT}}": "\n".join(body).rstrip(),
                 "{{ISSUE_URL}}": ISSUE_URL, "{{REPORT_URL}}": REPORT_URL}.items():
        out = out.replace(k, v)
    return out.rstrip() + "\n"


def recent(tools, limit=RECENT):
    """The newest listed tools, newest first."""
    active = sorted((t for t in tools if t["status"] == "active"), key=lambda t: t["name"].casefold())
    return sorted(active, key=lambda t: str(t.get("added_at", "")), reverse=True)[:limit]


def render_feed(cats, tools):
    """RSS 2.0 with the newest tools. The dates come from the data, so the same data always gives the same feed."""
    names, x = {c["id"]: c["name"] for c in cats}, html.escape
    items = []
    for t in recent(tools):
        day = datetime.datetime.fromisoformat(str(t["added_at"])).replace(tzinfo=datetime.timezone.utc)
        items.append(f"""<item>
<title>{x(t['name'])}</title>
<link>{x(t['url'])}</link>
<description>{x(t['description'])}</description>
<category>{x(names[t['category']])}</category>
<guid isPermaLink="false">awesome-web-online-tools:{x(t['id'])}</guid>
<pubDate>{format_datetime(day, usegmt=True)}</pubDate>
</item>
""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
<title>Awesome Web Online Tools: recently added</title>
<link>{SITE_URL}?view=new</link>
<atom:link href="{SITE_URL}feed.xml" rel="self" type="application/rss+xml"/>
<description>New free web tools for developers and designers, reviewed by a human.</description>
<language>en</language>
{''.join(items)}</channel>
</rss>
"""


def render_site(cats, tools):
    gname = dict(GROUPS)
    active = [t for t in tools if t["status"] == "active"]
    used = {t["category"] for t in active}
    payload = {
        "categories": [{"id": c["id"], "name": c["name"], "group": gname[c["group"]]}
                       for c in sorted(cats, key=lambda c: c["name"].casefold()) if c["id"] in used],
        "tools": [{"id": t["id"], "name": t["name"], "url": t["url"], "category": t["category"],
                   "description": t["description"], "pricing": t["pricing"],
                   "featured": bool(t.get("featured")), "repo": t.get("repo") or "",
                   "client_side": t.get("client_side") is True, "added": str(t.get("added_at", ""))}
                  for t in sorted(active, key=lambda t: (not t.get("featured"), t["name"].casefold()))],
        "recent": [t["id"] for t in recent(tools)],
    }
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    page = (TPL / "index.html.tpl").read_text(encoding="utf-8")
    page = page.replace("{{DATA_JSON}}", data).replace("{{ISSUE_URL}}", html.escape(ISSUE_URL)).replace("{{REPORT_URL}}", html.escape(REPORT_URL))
    return page.replace("{{UPDATED}}", datetime.date.today().isoformat()), payload


FORM = ROOT / ".github" / "ISSUE_TEMPLATE" / "add-tool.yml"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--check-data", action="store_true", help="validate data/ only (README and form may be stale)")
    ap.add_argument("--history", help="history.json of the weekly check, for the statistics page (optional)")
    args = ap.parse_args()
    cats, tools, errors, warnings = load()
    for w in warnings:
        print("warning:", w)
    if errors:
        for e in errors:
            print("error:", e)
        sys.exit(1)
    if args.check_data:
        print(f"ok: {len(tools)} tools valid")
        return
    readme = render_readme(cats, tools)
    form = formspec.render([c["name"] for c in cats])
    target = ROOT / "README.md"
    if args.check:
        if not target.exists() or target.read_text(encoding="utf-8") != readme:
            print("error: README.md is out of date. Run: python scripts/build.py")
            sys.exit(1)
        if not FORM.exists() or FORM.read_text(encoding="utf-8") != form:
            print("error: .github/ISSUE_TEMPLATE/add-tool.yml is out of date. Run: python scripts/build.py")
            sys.exit(1)
        print(f"ok: {len(tools)} tools valid, README.md up to date")
        return
    target.write_text(readme, encoding="utf-8")
    FORM.parent.mkdir(parents=True, exist_ok=True)
    FORM.write_text(form, encoding="utf-8")
    page, payload = render_site(cats, tools)
    site = ROOT / "site"
    site.mkdir(exist_ok=True)
    (site / "index.html").write_text(page, encoding="utf-8")
    (site / "tools.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    (site / "feed.xml").write_text(render_feed(cats, tools), encoding="utf-8")
    import stats   # here, because stats.py itself imports this file
    (site / "stats.html").write_text(stats.render_page(cats, tools, stats.load_history(args.history), datetime.date.today().isoformat()), encoding="utf-8")
    (site / ".nojekyll").write_text("")
    (site / "robots.txt").write_text("User-agent: *\nAllow: /\n")
    print(f"built README.md and site/ ({len(payload['tools'])} tools, {len(payload['categories'])} categories)")


if __name__ == "__main__":
    main()
