#!/usr/bin/env python3
"""Handle "Add a tool" issue submissions.

  python scripts/submission.py check --body-file body.md --out comment.md   # validate + safety check, writes a comment
  python scripts/submission.py build --body-file body.md --issue 12 ...     # write data files for the pull request

The issue body is untrusted text: it is parsed with fixed rules, every value is validated, and nothing from it
is ever placed in a shell command. Env: ISSUE_AUTHOR (GitHub login), GSB_API_KEY, VT_API_KEY.
"""
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import yaml
import build as B
import checklib as C
import formspec as F
import settings

# Tool collections ("154 free online tools", "all-in-one") are not accepted: the list is about the specific tools
# people use. Explicit patterns are refused; softer hints are only shown to the maintainer.
SUITE_RE = re.compile(r"\b\d{2,}\+?\s+(?:[\w-]+\s+){0,4}?(?:tools|utilities|calculators|generators|converters)\b"
                      r"|\ball[- ]in[- ]one\b|\b(?:collection|suite|bundle|set)\s+of\s+(?:[\w-]+\s+){0,3}?(?:tools|utilities)\b", re.I)
SUITE_MESSAGE = ("This looks like a collection of tools. Please submit the one specific tool you use, linking directly to its own page "
                 "and choosing its category (one entry per tool). If the site has several tools you like, submit them one by one.")
CATEGORY_MESSAGE = ("A new category must name a kind of tool (for example \"Color Picker\"), not a collection or a catch-all bucket "
                    "such as \"Toolbox\", \"Utilities\" or \"Misc\". Please suggest a more specific name or pick an existing category.")
OWN_CATEGORY_MESSAGE = ("A new category must be a general kind of tool that several tools could share, not the name of your own tool. "
                        "Please choose one of the listed categories; if none fits, suggest a broader name.")
GENERIC_CATEGORY_RE = re.compile(r"\b(other|general|various|tools)\b", re.I)
BAD_CHARS = re.compile(r"[<>@\[\]`\x00-\x1f]")
REPO_HOSTS = {"github.com", "gitlab.com", "codeberg.org", "bitbucket.org"}
MARKER = "<!-- tool-check -->"


TOPIC_MESSAGE = ("This list is about web tools for developers and designers. Sites about crypto, blockchain, trading, gambling or adult content are "
                 "outside its scope and are not accepted. You are welcome to submit a different tool.")
HOST_MESSAGE = ("This link points to a page on {host}, a site that hosts other people's posts, shared chats, videos, apps or short links. "
                "Please submit the tool's own website (its own domain or the maker's project page) instead.")
FORK_MESSAGE = ("Copies and forks of someone else's tool are not listed. Please submit the original project's own website instead.")
SHARED_REPO_MESSAGE = ("Sites on shared hosting platforms ({platform}) must link their source code repository so the tool can be reviewed. "
                       "Please add the link in the \"Open source repository\" field (GitHub, GitLab, Codeberg or Bitbucket).")
MAKER_ANSWER_MESSAGE = ("As the maker or owner you know how your tool handles data. Please answer Yes or No to \"Processes data in the browser only?\" "
                        "(\"Not sure\" is for people who are not the maker).")
TITLE_TOPIC_HINT = "The page title mentions a topic outside the scope of the list (crypto, trading, gambling or adult)."
HINT_MESSAGE = "Possible collection of tools: a maintainer will confirm that this entry is one specific tool."


def blocked_host(host):
    h = (host or "").lower().removeprefix("www.")
    return next((b for b in C.SETTINGS["blocked_hosts"] if h == b.lower() or h.endswith("." + b.lower())), None)


def off_topic(text):
    rx = settings.words_re(C.SETTINGS["blocked_topic_words"])
    return bool(C.SETTINGS["block_topics"] and rx and rx.search(text))


def suite_block(text):
    rx = settings.words_re(C.SETTINGS["suite_block_words"])
    return bool(rx and rx.search(text))


def suite_hint(text):
    rx = settings.words_re(C.SETTINGS["suite_hint_words"])
    return bool(rx and rx.search(text))


def many_functions(desc):
    """A description that lists five or more different things reads like a hub, not one tool."""
    return len([x for x in re.split(r",|;|&|\band\b", desc) if len(x.strip()) > 2]) >= 5


def slug(s):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s.lower())).strip("-")


def parse(body):
    """GitHub issue forms render as '### Label' followed by the answer."""
    sections, cur, buf = {}, None, []
    for line in body.replace("\r\n", "\n").split("\n"):
        if line.startswith("### "):
            if cur is not None:
                sections[cur] = "\n".join(buf).strip()
            cur, buf = line[4:].strip(), []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        sections[cur] = "\n".join(buf).strip()
    for k, v in sections.items():
        if v in ("_No response_", "None"):
            sections[k] = ""
    checked = {m.group(1).strip() for m in re.finditer(r"^- \[[xX]\] (.+)$", sections.get(F.L["checks"], ""), re.M)}
    return sections, checked


def new_id(url, name, taken):
    """File name / id of the tool: host plus path, so two tools from the same website never share one."""
    p = urlparse(url)
    host = (p.hostname or "").removeprefix("www.")
    base = slug(f"{host} {p.path.strip('/')}")[:80].strip("-") or slug(name) or "tool"
    cand, n = base, 2
    while cand in taken:
        cand, n = f"{base}-{n}", n + 1
    return cand


def interpret(fields, checked, cats, tools, author, today=None):
    errors, warnings = [], []
    g = lambda k: fields.get(F.L[k], "").strip()
    today = today or date.today().isoformat()

    name = g("name")
    if not 2 <= len(name) <= 60 or "\n" in name or BAD_CHARS.search(name):
        errors.append("Tool name must be 2-60 characters on one line, without < > @ [ ] or backticks.")

    url = g("url")
    p = urlparse(url)
    if p.scheme == "http":
        errors.append("URL must start with https:// (http-only sites are not accepted).")
    elif not (p.scheme == "https" and p.hostname and "." in p.hostname and not p.username and not p.password
              and not re.search(r"\s", url) and len(url) <= 200):
        errors.append("URL is not valid. Use a full link such as https://example.com/tool")

    names = {c["name"]: c["id"] for c in cats}
    cat_name, cat_id, new_cat = g("category"), None, None
    if cat_name == F.OTHER:
        sug = g("new_category")
        if C.SETTINGS["block_suites"] and (suite_block(sug) or GENERIC_CATEGORY_RE.search(sug)):
            errors.append(CATEGORY_MESSAGE)
        elif sug and (sug.casefold() in name.casefold() or name.casefold() in sug.casefold()):
            errors.append(OWN_CATEGORY_MESSAGE)
        elif re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 &/.\-]{1,38}[A-Za-z0-9]", sug) and slug(sug):
            existing = {c["name"].casefold(): c["id"] for c in cats}
            if sug.casefold() in existing:
                cat_id = existing[sug.casefold()]
            else:
                cat_id = slug(sug)
                new_cat = {"id": cat_id, "name": sug, "group": "tools"}
                if cat_id in {c["id"] for c in cats}:
                    errors.append("That category name is too close to an existing one. Please pick the existing category.")
        else:
            errors.append("You chose Other: please suggest a category name (3-40 letters, digits, spaces).")
    elif cat_name in names:
        cat_id = names[cat_name]
    else:
        errors.append("Please choose a category from the list.")

    pricing = F.PRICING.get(g("pricing"))
    if not pricing:
        errors.append("Please choose Free or Freemium.")

    desc = g("description")
    if not 15 <= len(desc) <= 160 or "\n" in desc or BAD_CHARS.search(desc) or re.search(r"https?://|www\.", desc, re.I):
        errors.append("Description must be 15-160 characters on one line, with no links and no < > @ [ ] or backticks.")

    cfg = C.SETTINGS
    if off_topic(f"{name} {desc} {url}"):
        errors.append(TOPIC_MESSAGE)
    if p.hostname and (bh := blocked_host(p.hostname)):
        errors.append(HOST_MESSAGE.format(host=bh))
    if cfg["block_suites"] and (SUITE_RE.search(f"{name} {desc}") or suite_block(name)):
        errors.append(SUITE_MESSAGE)
    elif suite_hint(f"{name} {desc}") or many_functions(desc):
        warnings.append(HINT_MESSAGE)

    repo = g("repo")
    if repo:
        rp = urlparse(repo)
        if not (rp.scheme == "https" and rp.hostname in REPO_HOSTS and not re.search(r"\s", repo) and len(repo) <= 200):
            errors.append("Repository must be an https link on GitHub, GitLab, Codeberg or Bitbucket.")

    if C.SETTINGS["shared_host_requires_repo"] and p.hostname and not repo and C.registrable(p.hostname.lower()) in C.SHARED_HOSTS:
        errors.append(SHARED_REPO_MESSAGE.format(platform=C.registrable(p.hostname.lower())))

    relation = g("relation")
    if relation not in F.RELATION:
        errors.append("Please say how you are related to the tool.")
    elif relation == F.FORK_RELATION:
        errors.append(FORK_MESSAGE)
    elif relation == F.RELATION[0] and g("client_side") not in ("Yes", "No"):
        errors.append(MAKER_ANSWER_MESSAGE)
    if not all(c in checked for c in F.CHECKS):
        errors.append("Please tick every box in the checklist.")

    author = author if re.fullmatch(r"[A-Za-z0-9-]{1,39}", author or "") else "unknown"

    host, full = B.norm_url(url) if p.hostname else ("", "")
    if not errors or p.scheme == "https":
        for t in tools:
            th, tf = B.norm_url(t["url"])
            if full and tf == full:
                if t["status"] == "active":
                    errors.append(f"This tool is already in the list (`{t['id']}`).")
                else:
                    warnings.append(f"This URL was archived before (`{t['id']}`): {t.get('archived_reason', 'no reason recorded')}")
            elif host and th == host and t["status"] == "active":
                warnings.append(f"Same website as `{t['id']}`; a maintainer will check it is a different tool.")

    if host:
        # "One website" = the registrable domain; on shared platforms (pages.dev, github.io...) = the tenant's own host.
        def site(h):
            return h if C.registrable(h) in C.SHARED_HOSTS else C.registrable(h)
        same = [t["id"] for t in tools if t["status"] == "active" and site(B.norm_url(t["url"])[0]) == site(host)]
        if len(same) >= cfg["max_per_host"]:
            errors.append(f"This website already has {len(same)} entries in the list (limit {cfg['max_per_host']}). "
                          "Please pick the ones you use most.")

    data = None
    if not errors:
        data = {"name": name, "url": url, "category": cat_id, "description": desc, "pricing": pricing,
                "status": "active", "added_at": today, "submitted_by": author}
        if repo:
            data["repo"] = repo
        cs = F.CLIENT.get(g("client_side"))
        if cs is not None:
            data["client_side"] = cs
        data["id"] = new_id(url, name, {t["id"] for t in tools})
    return {"data": data, "errors": errors, "warnings": warnings, "new_category": new_cat,
            "maker": relation == F.RELATION[0], "author": author, "url_ok": p.scheme == "https" and bool(p.hostname)}


def scalar(text):
    """Plain YAML when that reads back as the same text, quoted when it would not (a login such as 5322071, null or no)."""
    try:
        plain = yaml.safe_load(f"k: {text}") == {"k": text}
    except yaml.YAMLError:
        plain = False
    return text if plain else json.dumps(text, ensure_ascii=False)


def tool_yaml(d):
    L = [f"name: {json.dumps(d['name'], ensure_ascii=False)}", f"url: {scalar(d['url'])}", f"category: {scalar(d['category'])}",
         f"description: {json.dumps(d['description'], ensure_ascii=False)}", f"pricing: {d['pricing']}        # free | freemium"]
    if "client_side" in d:
        L.append(f"client_side: {'true' if d['client_side'] else 'false'}")
    if d.get("repo"):
        L.append(f"repo: {scalar(d['repo'])}")
    L += ["status: active      # active | archived", f"added_at: '{d['added_at']}'", f"submitted_by: {scalar(d['submitted_by'])}"]
    return "\n".join(L) + "\n"


def code(s):
    return "`" + str(s).replace("`", "'").replace("\n", " ")[:200] + "`"


def comment(info, safety_md):
    out = [MARKER, "## Submission check", ""]
    d = info["data"]
    if info["errors"]:
        out += ["### ❌ Please fix these first (edit the issue, the check runs again automatically)", ""]
        out += [f"- {e}" for e in info["errors"]] + [""]
    if info["warnings"]:
        out += ["### ⚠️ For the maintainer", ""] + [f"- {w}" for w in info["warnings"]] + [""]
    out += [safety_md if safety_md else "_The safety check was skipped because of the problems above._", ""]
    if d:
        out += ["### Next step", "",
                "A maintainer reviews this report and the site itself. Adding the label `approved` opens a pull request "
                "with the data file below; nothing is published before that pull request is merged.", ""]
        if info["maker"]:
            out += ["_The submitter says they own or built this tool._", ""]
        if info["new_category"]:
            out += [f"_A new category {code(info['new_category']['name'])} will be created (group to be confirmed in the pull request)._", ""]
        out += ["<details><summary>Data file that will be added</summary>", "", "```yaml", tool_yaml(d).rstrip(), "```", "", "</details>"]
    return "\n".join(out) + "\n"


def site_of(url):
    """What counts as "one website": the registrable domain, or on shared platforms the tenant's own host."""
    host = B.norm_url(url)[0]
    return host if C.registrable(host) in C.SHARED_HOSTS else C.registrable(host)


def over_limit(url, number, open_issues, tools):
    """For a NEW submission: is this website already full (listed tools plus earlier open submissions)?
    Only lower issue numbers count, so when many arrive at once the first ones stay."""
    site = site_of(url)
    listed = [t for t in tools if t["status"] == "active" and site_of(t["url"]) == site]
    seen = {B.norm_url(t["url"])[1] for t in listed}
    earlier = []
    for it in sorted(open_issues, key=lambda x: x["number"]):
        if it["number"] >= number:
            continue
        other = parse(it.get("body") or "")[0].get(F.L["url"], "").strip()
        if not other.startswith("https://") or not urlparse(other).hostname or site_of(other) != site:
            continue
        key = B.norm_url(other)[1]
        if key not in seen:
            seen.add(key)
            earlier.append(it["number"])
    if len(listed) + len(earlier) < C.SETTINGS["max_per_host"]:
        return None
    return {"site": site, "listed": len(listed), "issues": earlier}


def over_limit_comment(hit, author):
    who = f" @{author}" if re.fullmatch(r"[A-Za-z0-9-]{1,39}", author or "") else ""
    limit = C.SETTINGS["max_per_host"]
    have = [f"{hit['listed']} already in the list"] if hit["listed"] else []
    if hit["issues"]:
        have.append("open submissions " + ", ".join(f"#{n}" for n in hit["issues"]))
    how = ("If you prefer this tool over one of your open submissions, close that one first and then submit this tool again through the form."
           if hit["issues"] else "The places for this website are taken by tools that are already listed.")
    return "\n".join([MARKER, "## Submission check", "",
                      f"Hi{who}, thank you! We accept at most **{limit}** tools from one website, so that no single site fills the list.", "",
                      f"{code(hit['site'])} already has {' and '.join(have)}, so this one is closed automatically.", "", how, ""])


def load_all():
    cats, tools, errors, _ = B.load()
    if errors:
        sys.exit("data/ is invalid, fix it first:\n" + "\n".join(errors))
    return cats, tools


def cmd_check(a):
    import check_tool
    cats, tools = load_all()
    fields, checked = parse(Path(a.body_file).read_text(encoding="utf-8"))
    info = interpret(fields, checked, cats, tools, os.environ.get("ISSUE_AUTHOR", ""))
    # Too many from one website: close it without spending the VirusTotal quota on it.
    flag = getattr(a, "over_limit_flag", None)
    url = fields.get(F.L["url"], "").strip()
    if flag and info["url_ok"] and getattr(a, "open_issues", None):
        opened = json.loads(Path(a.open_issues).read_text(encoding="utf-8"))
        hit = over_limit(url, a.issue, opened, tools)
        if hit:
            Path(a.out).write_text(over_limit_comment(hit, os.environ.get("ISSUE_AUTHOR", "")), encoding="utf-8")
            Path(flag).write_text("closed", encoding="utf-8")
            print(f"over the limit for {hit['site']}")
            return
    safety = ""
    if info["url_ok"] and not any("already in the list" in e for e in info["errors"]):
        url = fields.get(F.L["url"], "").strip()
        res = check_tool.run(url, use_gsb=True, use_vt=True)
        if off_topic(res.title or ""):
            res.add("scope", "warn", TITLE_TOPIC_HINT, "policy")
        hints = [w for w in info["warnings"] if w == HINT_MESSAGE]
        if suite_hint(res.title or "") or SUITE_RE.search(res.title or ""):
            hints.append("The page title mentions several tools: a maintainer will confirm that this entry is one specific tool.")
        info["warnings"] = [w for w in info["warnings"] if w != HINT_MESSAGE]
        for h in hints[:1]:   # one visible row in the check table, so the verdict reads REVIEW and not PASS
            res.add("scope", "warn", h, "policy")
        safety = C.markdown(res)
    Path(a.out).write_text(comment(info, safety), encoding="utf-8")
    print(f"errors: {len(info['errors'])}, warnings: {len(info['warnings'])}")


def cmd_build(a):
    cats, tools = load_all()
    fields, checked = parse(Path(a.body_file).read_text(encoding="utf-8"))
    info = interpret(fields, checked, cats, tools, os.environ.get("ISSUE_AUTHOR", ""))
    if info["errors"]:
        sys.exit("cannot build, problems: " + "; ".join(info["errors"]))
    d = info["data"]
    target = B.DATA / "tools" / f"{d['id']}.yml"
    if target.exists():
        sys.exit(f"{target.name} already exists")
    target.write_text(tool_yaml(d), encoding="utf-8")
    todo = ["- [ ] I opened the site and it matches the description",
            "- [ ] The core features really work without payment or account"]
    nc = info["new_category"]
    if nc:
        with open(B.DATA / "categories.yml", "a", encoding="utf-8") as f:
            f.write(f"\n- id: {scalar(nc['id'])}\n  name: {json.dumps(nc['name'], ensure_ascii=False)}\n  group: tools\n")
        todo.append(f"- [ ] New category `{nc['id']}`: confirm its group (`tools` or `services`) in `data/categories.yml`")
    pr = [f"Closes #{a.issue}", "", f"Tool: {code(d['name'])} ({code(d['url'])})", f"Submitted by @{info['author']}"
          + (" (says they own or built it)" if info["maker"] else ""), "", "Checklist for the maintainer:"] + todo
    Path(a.pr_body).write_text("\n".join(pr) + "\n", encoding="utf-8")
    Path(a.id_file).write_text(d["id"], encoding="utf-8")
    print(f"created data/tools/{d['id']}.yml")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("--body-file", required=True); c.add_argument("--out", required=True)
    c.add_argument("--issue", type=int); c.add_argument("--open-issues", help="JSON of open issues (number, body)")
    c.add_argument("--over-limit-flag", help="file written when the website is full; only given for new submissions")
    b = sub.add_parser("build"); b.add_argument("--body-file", required=True); b.add_argument("--issue", required=True)
    b.add_argument("--pr-body", required=True); b.add_argument("--id-file", required=True)
    a = ap.parse_args()
    {"check": cmd_check, "build": cmd_build}[a.cmd](a)


if __name__ == "__main__":
    main()
