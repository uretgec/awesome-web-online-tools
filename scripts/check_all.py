#!/usr/bin/env python3
"""Re-check every active tool and keep data/health.json up to date (used by the weekly workflow).

  python scripts/check_all.py --health health.json --report report.md --status status.json

- Network and content checks run for every tool; VirusTotal (free API: 4/min, 500/day) for --vt-limit tools,
  the ones that had trouble first, then the ones checked longest ago. Safe Browsing runs for all tools in one batch.
- Results are compared with the previous run (state lives in --health), so "dead" needs several failures in a row
  and a page that quietly changed into something else is noticed.
- Nothing is ever removed or changed in data/tools/. The report only tells a human what to look at.
- A tool can list `accepted_warnings: [check, ...]` in its YAML once a maintainer has reviewed those warnings.
"""
import argparse, json, os, re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import requests, yaml
import checklib as C

ROOT = Path(__file__).resolve().parent.parent
REDIR_CHECKS = {"redirects", "changed", "cloaking"}

BOT_LOGINS = {"github-actions", "github-actions[bot]"}
SECTIONS = [
    ("security", "🚨 Possible security problems (review now)", lambda x: x["level"] == "fail" and x["kind"] == "security"),
    ("down", "❌ Not reachable or showing an offline page in several checks in a row (probably dead)", lambda x: x["level"] in ("warn", "fail") and x["kind"] == "availability"),
    ("redirects", "↪️ Moved or changed (tool moved, or domain taken over?)", lambda x: x["check"] in REDIR_CHECKS),
    ("review", "🔎 Suspicious signals worth a look", lambda x: x["level"] == "warn" and x["kind"] in ("security", "policy")),
    ("policy", "⚠️ Policy problems (for example http only)", lambda x: x["level"] == "fail"),
]


def load_tools(only=None):
    tools = {}
    for f in sorted((ROOT / "data" / "tools").glob("*.yml")):
        t = yaml.safe_load(f.read_text(encoding="utf-8"))
        if t.get("status") == "active" and (not only or f.stem in only):
            tools[f.stem] = {"url": t["url"], "accepted": t.get("accepted_warnings") or []}
    return tools


def accept(res, accepted):
    """Warnings a maintainer has reviewed no longer change the verdict. Failures can never be accepted."""
    for f in res.findings:
        if f.level == "warn" and f.check in accepted:
            f.level, f.message = "info", f"(accepted) {f.message}"


def issues(res):
    return [{"check": f.check, "level": f.level, "message": f.message, "kind": f.kind}
            for f in res.findings if f.level in ("warn", "fail")]


def classify(h, alert_after):
    if h["security_flag"]:
        return "security"
    if h["fail_streak"] >= alert_after:
        return "down"
    if h["fail_streak"] >= 1:
        return "once"
    if any(x["check"] in REDIR_CHECKS for x in h["issues"]):
        return "redirects"
    if h["verdict"] == "fail":
        return "policy"
    if any(x["level"] == "warn" and x["kind"] in ("security", "policy") for x in h["issues"]):
        return "review"
    return "warn" if h["verdict"] == "warn" else "ok"


def clean(text, n=220):
    """Strip characters that could break or inject markdown (text may come from remote pages)."""
    return re.sub(r"[|`<>\[\]\n\r]", " ", str(text)).replace("@", "(at)")[:n]


def report(health, alert_after):
    """Returns (markdown, {tool_id: kind}) for the tools that need a human."""
    kinds = {i: k for i, h in health.items() if (k := classify(h, alert_after)) in {s[0] for s in SECTIONS}}
    if not kinds:
        return "", {}
    out = ["# Weekly tool health report", ""]
    for kind, title, pred in SECTIONS:
        ids = sorted(i for i, k in kinds.items() if k == kind)
        if not ids:
            continue
        out += [f"## {title}"]
        for i in ids:
            h = health[i]
            msgs = "; ".join(clean(x["message"]) for x in h["issues"] if pred(x)) or "see health.json"
            out.append(f"- `{i}` ({clean(h['final_url'], 80) or 'unreachable'}): {msgs}")
        out.append("")
    once = sum(1 for h in health.values() if classify(h, alert_after) == "once")
    if once:
        out += [f"_{once} tool(s) failed once; they will be listed if it repeats._", ""]
    out += ["Nothing was changed automatically. Maintainers (run locally, then commit):",
            "- drop a tool: `python scripts/maintain.py archive <id> \"reason\"`",
            "- a reviewed warning that is fine: `python scripts/maintain.py accept <id> <check>`", ""]
    return "\n".join(out), kinds


def tool_name(title):
    return clean(title.replace("[Add tool]", ""), 80).strip() or "no name"


def ready(items, today):
    """Submissions labelled "waiting: domain age" whose date has come, oldest first. `items` comes from `gh issue list`."""
    found = []
    for it in items:
        dates = [m.group(1) for c in it.get("comments") or []
                 if (c.get("author") or {}).get("login") in BOT_LOGINS and "<!-- tool-check -->" in c["body"]
                 and (m := re.search(r"eligible from (\d{4}-\d{2}-\d{2})", c["body"]))]
        if dates and dates[-1] <= today:
            found.append({"number": it["number"], "since": dates[-1], "name": tool_name(it["title"])})
    return sorted(found, key=lambda r: (r["since"], r["number"]))


def ready_section(found):
    return "\n".join(["## ⏰ Ready for another look",
                      "The domains of these submissions should be old enough now. Comment `/recheck` on an issue to run its checks again.", ""]
                     + [f"- #{r['number']} `{r['name']}`: eligible since {r['since']}" for r in found]) + "\n"


def questions(items, today, wait_days):
    """Open issues labelled "question", split by who spoke last: (the submitter replied, no reply for wait_days).
    Only maintainers and the submitter count; bots, other people and commands such as /recheck do not."""
    limit = (date.fromisoformat(today) - timedelta(days=wait_days)).isoformat()
    replied, silent = [], []
    for it in items:
        answered, since = False, it["createdAt"]
        for c in sorted(it.get("comments") or [], key=lambda c: c["createdAt"]):
            maintainer = c.get("authorAssociation") in ("OWNER", "MEMBER", "COLLABORATOR")
            submitter = (c.get("author") or {}).get("login") == (it.get("author") or {}).get("login")
            if (maintainer or submitter) and not c["body"].startswith("/"):
                answered, since = not maintainer, c["createdAt"]
        row = {"number": it["number"], "since": since[:10], "name": tool_name(it["title"])}
        if answered:
            replied.append(row)
        elif row["since"] <= limit:
            silent.append(row)
    return tuple(sorted(x, key=lambda r: (r["since"], r["number"])) for x in (replied, silent))


def questions_section(replied, silent, wait_days):
    out = ["## 💬 Questions", ""]
    if replied:
        out += ["**They replied, your turn**", ""] + [f"- #{r['number']} `{r['name']}`: replied on {r['since']}" for r in replied] + [""]
    if silent:
        out += [f"**No reply for {wait_days} days or more**", "",
                "Look at the issue first: some people answer by editing its text (see \"edited\" at the top of the issue). "
                "To close one, add the label `declined: no reply`.", ""]
        out += [f"- #{r['number']} `{r['name']}`: waiting since {r['since']}" for r in silent] + [""]
    return "\n".join(out)


def summary(health):
    order = {"fail": 0, "warn": 1, "pass": 2}
    icon = {"fail": "❌", "warn": "⚠️", "pass": "✅"}
    n = {v: sum(1 for h in health.values() if h["verdict"] == v) for v in order}
    out = ["# Tool health check", "",
           f"{len(health)} tools: ✅ {n['pass']} · ⚠️ {n['warn']} · ❌ {n['fail']}", "",
           "| Tool | | HTTP | Final URL | Page title | Notes |", "|---|---|---|---|---|---|"]
    for i, h in sorted(health.items(), key=lambda kv: (order[kv[1]["verdict"]], kv[0])):
        notes = "; ".join(x["message"] for x in h["issues"])
        final = f"`{clean(h['final_url'], 80)}`" if h["final_url"] else "-"
        out.append(f"| {i} | {icon[h['verdict']]} | {h['status'] or '-'} | {final} | {clean(h.get('title', ''), 60)} | {clean(notes)} |")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--health", default=str(ROOT / "data" / "health.json"))
    ap.add_argument("--report")
    ap.add_argument("--summary", help="write a full markdown table of every tool")
    ap.add_argument("--status", help="write a small JSON file for the workflow (outage, attention, new)")
    ap.add_argument("--waiting", help="JSON of open submissions waiting for their domain age (number, title, comments)")
    ap.add_argument("--questions", help="JSON of open issues labelled question (number, title, author, createdAt, comments)")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--vt-limit", type=int, default=20)
    ap.add_argument("--alert-after", type=int, default=C.SETTINGS["dead_after_weeks"])
    ap.add_argument("--no-gsb", action="store_true")
    ap.add_argument("--no-vt", action="store_true")
    a = ap.parse_args()

    tools = load_tools(a.only)
    hp = Path(a.health)
    before = json.loads(hp.read_text()) if hp.exists() else {}
    old, told = before.get("tools", {}), before.get("ready", [])      # told, told_q: what was already announced
    told_q = before.get("questions", [])

    with ThreadPoolExecutor(a.workers) as ex:
        results = dict(zip(tools, ex.map(lambda t: C.check_basic(t["url"], requests.Session()), tools.values())))

    session = requests.Session()
    gkey, vkey = os.environ.get("GSB_API_KEY"), os.environ.get("VT_API_KEY")
    if gkey and not a.no_gsb:
        urls = [r.url for r in results.values()] + [r.final_url for r in results.values() if r.final_url]
        try:
            matches = C.gsb_lookup(urls, gkey, session)
            for r in results.values():
                C.apply_gsb(r, matches)
        except Exception as e:
            print(f"Safe Browsing lookup failed ({type(e).__name__})")
            for r in results.values():
                C.lookup_failed(r, "safe-browsing", "Google Safe Browsing", e)
    vt_done = set()
    if vkey and not a.no_vt:
        vt = C.VirusTotal(vkey, session)
        queue = sorted((i for i, r in results.items() if not r.dns_fail),
                       key=lambda i: (0 if results[i].verdict != "pass" else 1, old.get(i, {}).get("vt_checked", "")))[:a.vt_limit]
        for i in queue:
            r = results[i]
            try:
                C.apply_vt(r, vt.report(r.final_url or r.url), r.final_url or r.url)
                vt_done.add(i)
            except Exception as e:
                print(f"VirusTotal failed for {i} ({type(e).__name__}); stopping VT for this run")
                C.lookup_failed(r, "virustotal", "VirusTotal", e)
                break

    for i, r in results.items():
        C.compare_with_previous(r, old.get(i))
        accept(r, tools[i]["accepted"])

    # A runner without internet would make every tool look dead. Don't count that as a failure.
    down = sum(1 for r in results.values() if r.looks_down)
    outage = len(results) >= 10 and down > len(results) / 2
    if outage:
        print(f"WARNING: {down}/{len(results)} tools unreachable; looks like a network problem, state not changed")
    health = {}
    for i, r in results.items():
        prev = old.get(i, {})
        health[i] = {
            "checked_at": r.checked_at, "verdict": r.verdict, "status": r.status,
            "final_url": r.final_url, "title": r.title, "suggested_url": r.suggested_url,
            "fail_streak": prev.get("fail_streak", 0) if outage else (prev.get("fail_streak", 0) + 1 if r.looks_down else 0),
            "security_flag": r.security_flag,
            "vt_checked": C.now_iso() if i in vt_done else prev.get("vt_checked", ""),
            "reported": prev.get("reported", ""),
            "issues": issues(r),
        }
        if outage and prev:  # keep what we knew before the outage
            health[i].update({k: prev[k] for k in ("final_url", "title", "status") if k in prev})
    text, kinds = ("", {}) if outage else report(health, a.alert_after)
    new = sorted(i for i, k in kinds.items() if health[i]["reported"] != k)
    if not outage:
        for i in health:
            health[i]["reported"] = kinds.get(i, "")
    ready_new = []
    if a.waiting and Path(a.waiting).exists() and not outage:
        found = ready(json.loads(Path(a.waiting).read_text(encoding="utf-8")), C.now_iso()[:10])
        ready_new = [r["number"] for r in found if r["number"] not in told]
        told = [r["number"] for r in found]
        if found:
            text = (text or "# Weekly tool health report\n") + "\n" + ready_section(found)
    questions_new = []
    if a.questions and Path(a.questions).exists() and not outage:
        wait = C.SETTINGS["question_wait_days"]
        replied, silent = questions(json.loads(Path(a.questions).read_text(encoding="utf-8")), C.now_iso()[:10], wait)
        keys = {f"{r['number']} {kind} {r['since']}": r["number"] for kind, rows in (("replied", replied), ("silent", silent)) for r in rows}
        questions_new = [n for k, n in keys.items() if k not in told_q]
        told_q = list(keys)
        if keys:
            text = (text or "# Weekly tool health report\n") + "\n" + questions_section(replied, silent, wait)
    hp.write_text(json.dumps({"generated_at": C.now_iso(), "ready": told, "questions": told_q, "tools": health}, ensure_ascii=False,
                             indent=1, sort_keys=True) + "\n", encoding="utf-8")
    counts = {v: sum(1 for h in health.values() if h["verdict"] == v) for v in ("pass", "warn", "fail")}
    print(f"checked {len(health)} tools: {counts}; virustotal: {len(vt_done)}; needing attention: {len(kinds)} ({len(new)} new)")
    if a.summary:
        Path(a.summary).write_text(summary(health), encoding="utf-8")
    if a.report:
        if text:
            Path(a.report).write_text(text, encoding="utf-8")
        else:
            Path(a.report).unlink(missing_ok=True)
    if a.status:
        Path(a.status).write_text(json.dumps({"outage": outage, "attention": len(kinds), "new": new, "ready_new": ready_new, "questions_new": questions_new}), encoding="utf-8")


if __name__ == "__main__":
    main()
