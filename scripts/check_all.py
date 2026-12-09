#!/usr/bin/env python3
"""Re-check every active tool and update data/health.json.

  python scripts/check_all.py --report report.md

- Network and content checks run for every tool.
- Google Safe Browsing runs for every tool in one batch (needs GSB_API_KEY).
- VirusTotal's free API allows 500 requests/day and 4/minute, so only the --vt-limit
  tools checked longest ago are sent each run (needs VT_API_KEY).
- Nothing is ever removed or changed in data/tools/. The report only tells a human what to look at.
- The report file is written only when something needs attention.
"""
import argparse, json, os, re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests, yaml
import checklib as C

ROOT = Path(__file__).resolve().parent.parent


def load_tools(only=None):
    tools = {}
    for f in sorted((ROOT / "data" / "tools").glob("*.yml")):
        t = yaml.safe_load(f.read_text(encoding="utf-8"))
        if t.get("status") == "active" and (not only or f.stem in only):
            tools[f.stem] = t["url"]
    return tools


def issues(res):
    return [{"check": f.check, "level": f.level, "message": f.message, "kind": f.kind}
            for f in res.findings if f.level in ("warn", "fail")]


def report(health, ids, alert_after):
    sec, down, once, redir, policy, warn = [], [], [], [], [], 0
    for i in ids:
        h = health[i]
        if h["security_flag"]:
            sec.append(i)
        elif h["fail_streak"] >= alert_after:
            down.append(i)
        elif h["fail_streak"] >= 1:
            once.append(i)
        elif any(x["check"] == "redirects" for x in h["issues"]):
            redir.append(i)
        elif h["verdict"] == "fail":
            policy.append(i)
        elif h["verdict"] == "warn":
            warn += 1

    def lines(group, only=None):
        out = []
        for i in group:
            h = health[i]
            probs = "; ".join(x["message"] for x in h["issues"] if (x["check"] == only if only else x["level"] == "fail")) or "see health.json"
            out.append(f"- `{i}` ({h['final_url'] or 'unreachable'}): {probs}")
        return out

    if not (sec or down or redir or policy):
        return ""
    out = ["# Weekly tool health report", ""]
    if sec:
        out += ["## 🚨 Possible security problems (review now)", *lines(sec), ""]
    if down:
        out += [f"## ❌ Failing {alert_after}+ checks in a row (probably dead)", *lines(down), ""]
    if redir:
        out += ["## ↪️ Redirects to another domain (tool moved, or domain taken over?)", *lines(redir, "redirects"), ""]
    if policy:
        out += ["## ⚠️ Policy problems (for example http only)", *lines(policy), ""]
    if once:
        out += [f"_{len(once)} tool(s) failed once; they will be reported if it repeats._", ""]
    if warn:
        out += [f"_{warn} tool(s) have warnings only; see `data/health.json`._", ""]
    out += ["Nothing was changed automatically. Archive a tool by setting `status: archived` in its file.", ""]
    return "\n".join(out)


def clean(text, n=220):
    """Strip characters that could break or inject markdown (text may come from remote redirects)."""
    return re.sub(r"[|`<>\[\]\n\r]", " ", str(text))[:n]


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
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--vt-limit", type=int, default=20)
    ap.add_argument("--alert-after", type=int, default=2)
    ap.add_argument("--no-gsb", action="store_true")
    ap.add_argument("--no-vt", action="store_true")
    a = ap.parse_args()

    tools = load_tools(a.only)
    hp = Path(a.health)
    old = json.loads(hp.read_text())["tools"] if hp.exists() else {}

    with ThreadPoolExecutor(a.workers) as ex:
        results = dict(zip(tools, ex.map(lambda u: C.check_basic(u, requests.Session()), tools.values())))

    session = requests.Session()
    gkey, vkey = os.environ.get("GSB_API_KEY"), os.environ.get("VT_API_KEY")
    if gkey and not a.no_gsb:
        urls = [r.url for r in results.values()] + [r.final_url for r in results.values() if r.final_url]
        try:
            matches = C.gsb_lookup(urls, gkey, session)
            for r in results.values():
                C.apply_gsb(r, matches)
        except Exception as e:
            print(f"Safe Browsing lookup failed ({type(e).__name__}); skipped")
    vt_done = set()
    if vkey and not a.no_vt:
        vt = C.VirusTotal(vkey, session)
        # tools whose own check had trouble go first (VT's visit is a second opinion), then the stalest
        queue = sorted((i for i, r in results.items() if not r.dns_fail),
                       key=lambda i: (0 if results[i].verdict != "pass" else 1, old.get(i, {}).get("vt_checked", "")))[:a.vt_limit]
        for i in queue:
            r = results[i]
            try:
                C.apply_vt(r, vt.report(r.final_url or r.url), r.final_url or r.url)
                vt_done.add(i)
            except Exception as e:
                print(f"VirusTotal failed for {i} ({type(e).__name__}); stopping VT for this run")
                break

    # A runner without internet would make every tool look dead. Don't count that as a failure.
    down = sum(1 for r in results.values() if r.availability_fail)
    outage = len(results) >= 10 and down > len(results) / 2
    if outage:
        print(f"WARNING: {down}/{len(results)} tools unreachable; looks like a network problem, failure counters not increased")
    health = {}
    for i, r in results.items():
        prev = old.get(i, {})
        health[i] = {
            "checked_at": r.checked_at, "verdict": r.verdict, "status": r.status,
            "final_url": r.final_url, "title": r.title, "suggested_url": r.suggested_url,
            "fail_streak": prev.get("fail_streak", 0) if outage else (prev.get("fail_streak", 0) + 1 if r.availability_fail else 0),
            "security_flag": r.security_flag,
            "vt_checked": C.now_iso() if i in vt_done else prev.get("vt_checked", ""),
            "issues": issues(r),
        }
    hp.write_text(json.dumps({"generated_at": C.now_iso(), "tools": health}, ensure_ascii=False,
                             indent=1, sort_keys=True) + "\n", encoding="utf-8")
    counts = {v: sum(1 for h in health.values() if h["verdict"] == v) for v in ("pass", "warn", "fail")}
    print(f"checked {len(health)} tools: {counts}; virustotal: {len(vt_done)}")
    if a.summary:
        Path(a.summary).write_text(summary(health), encoding="utf-8")
    text = "" if outage else report(health, list(health), a.alert_after)
    if text and a.report:
        Path(a.report).write_text(text, encoding="utf-8")
        print(f"attention needed, report written to {a.report}")
    elif a.report:
        Path(a.report).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
