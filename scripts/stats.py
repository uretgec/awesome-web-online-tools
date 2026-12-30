#!/usr/bin/env python3
"""Count the list and the submissions (used by the weekly workflow; nothing here touches the network).

  gh issue list --state all --label submission --limit 5000 --json number,author,state,stateReason,createdAt,labels,body > issues.json
  python scripts/stats.py --issues issues.json --health health.json --status status.json --history history.json --summary stats.md

history.json gets one row of totals per run day, without any names: that is what trends and charts are made of.
The summary is for the maintainer: outcomes, decline reasons, and who and which website submits how much.
build.py uses render_page() for the public page site/stats.html, which shows totals only.
"""
import argparse, json
from collections import Counter, defaultdict
from datetime import date, timedelta
from html import escape
from pathlib import Path
from urllib.parse import urlparse
import build as B
import checklib as C
import formspec as F
import submission as S

OUTCOMES = ["accepted", "declined", "waiting", "question", "open", "closed"]
ROWS = 15   # longest table in the summary


def outcome(issue):
    """(outcome, decline reason) of one submission. A closed issue is settled; a reopened one is open again."""
    labels = {label["name"] for label in issue["labels"]}
    if issue["state"].upper() == "CLOSED":
        if "approved" in labels and (issue.get("stateReason") or "").upper() == "COMPLETED":
            return "accepted", ""
        reasons = sorted(x.removeprefix("declined").lstrip(": ") for x in labels if x.startswith("declined"))
        if reasons:
            return "declined", next((r for r in reasons if r), "no specific reason")
        return ("declined", "over the limit per website") if "over-limit" in labels else ("closed", "")
    if "question" in labels:
        return "question", ""
    return ("waiting", "") if "waiting: domain age" in labels else ("open", "")


def site(issue):
    """The submitted website, counted like the per-website limit does. The text is untrusted and may be anything."""
    try:
        url = S.parse(issue.get("body") or "")[0].get(F.L["url"], "").strip()
        return S.site_of(url) if urlparse(url).hostname else "unknown"
    except ValueError:
        return "unknown"


def submissions(issues):
    people, sites, reasons, outcomes = defaultdict(Counter), defaultdict(Counter), Counter(), Counter()
    for it in issues:
        what, why = outcome(it)
        outcomes[what] += 1
        people[(it.get("author") or {}).get("login") or "unknown"][what] += 1
        sites[site(it)][what] += 1
        if why:
            reasons[why] += 1
    return {"total": len(issues), "outcomes": outcomes, "reasons": reasons, "people": people, "sites": sites}


def listed(tools):
    active = [t for t in tools if t["status"] == "active"]
    return {"tools": len(active), "sites": len({S.site_of(t["url"]) for t in active}),
            "submitters": len({t["submitted_by"] for t in active} - {"legacy"}),
            "free": sum(t["pricing"] == "free" for t in active), "in_browser": sum(t.get("client_side") is True for t in active),
            "open_source": sum(bool(t.get("repo")) for t in active)}


def history_row(day, tools, health, subs):
    return dict({"date": day}, **listed(tools), health=health,
                submissions=dict({"total": subs["total"]}, **{o: subs["outcomes"][o] for o in OUTCOMES}))


def table(title, counts):
    """People or websites with the most submissions; those with a single one are only counted."""
    rows = sorted(((k, c) for k, c in counts.items() if sum(c.values()) > 1), key=lambda kc: (-sum(kc[1].values()), kc[0]))
    once = sum(1 for c in counts.values() if sum(c.values()) == 1)
    out = [f"### {title}", "", f"{len(counts)} in total, {once} of them with a single submission.", ""]
    if rows:
        out += ["| | Submitted | " + " | ".join(o.capitalize() for o in OUTCOMES) + " |", "|---|" + "---|" * (len(OUTCOMES) + 1)]
        out += [f"| {C.md_cell(k, 60)} | {sum(c.values())} | " + " | ".join(str(c[o] or "") for o in OUTCOMES) + " |" for k, c in rows[:ROWS]] + [""]
    return out


def summary(row, before, subs):
    def num(now, old):
        return f"{now} ({now - old:+d})" if old is not None and now != old else str(now)
    old, total = before or {}, subs["total"]
    out = ["# Numbers", "", f"Changes since {before['date']} are in brackets." if before else "First run: changes will show from the next one.", "",
           "| The list | |", "|---|---|"]
    out += [f"| {k.replace('_', ' ').capitalize()} | {num(row[k], old.get(k))} |" for k in ("tools", "sites", "submitters", "free", "in_browser", "open_source")]
    was = old.get("submissions", {})
    out += ["", "| Submissions | | |", "|---|---|---|", f"| All | {num(total, was.get('total'))} | |"]
    out += [f"| {o.capitalize()} | {num(subs['outcomes'][o], was.get(o))} | {subs['outcomes'][o] / total:.0%} |" for o in OUTCOMES if subs["outcomes"][o]]
    if subs["reasons"]:
        out += ["", "| Declined because | |", "|---|---|"] + [f"| {C.md_cell(r)} | {n} |" for r, n in subs["reasons"].most_common()]
    return "\n".join(out + [""] + table("By person", subs["people"]) + table("By website", subs["sites"])) + "\n"


# ---------- the public page: plain HTML, no scripts, no names of people or websites ----------
def load_history(path):
    """The site must never fail because of the numbers: without a readable history those sections are left out."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")) if path else []
    except (OSError, ValueError) as e:
        print(f"warning: no history for the statistics page ({type(e).__name__})")
        return []


def long_date(day):
    d = date.fromisoformat(day)
    return f"{d:%B} {d.day}, {d.year}"


def weeks(tools, today, limit=52):
    """[(Monday, tools added)] from the first submission until today; empty weeks count as 0."""
    monday = lambda day: date.fromisoformat(str(day)) - timedelta(days=date.fromisoformat(str(day)).weekday())
    n = Counter(monday(t["added_at"]) for t in tools if t["status"] == "active" and t["submitted_by"] != "legacy")
    if not n:
        return []
    first, last = min(n), max(monday(today), max(n))
    every = [first + timedelta(weeks=i) for i in range((last - first).days // 7 + 1)]
    return [(d.isoformat(), n[d]) for d in every[-limit:]]


def outcome_groups(s):
    return [("Accepted", s["accepted"]), ("Not accepted", s["declined"] + s["closed"]),
            ("Waiting until the domain is old enough", s["waiting"]), ("In review", s["question"] + s["open"])]


def bars(rows, cls="", total=None):
    """rows: (label, count, link, accent). With a total each count also shows its share."""
    top, out = max([n for _, n, _, _ in rows] + [1]), []
    for label, n, link, accent in rows:
        tag, attr = ("a", f' href="{escape(link)}"') if link else ("div", "")
        share = f" <small>{n / total:.0%}</small>" if total else ""
        out.append(f'<li{"" if accent else " class=rest"}><{tag}{attr}><span>{escape(label)}</span>'
                   f'<i style="width:{n / top:.1%}"></i><b>{n}{share}</b></{tag}></li>')
    return f'<ul class="bars {cls}">' + "\n".join(out) + "</ul>"


def growth(rows, older):
    top, many = max([n for _, n in rows] + [1]), len(rows) > 13
    step = -(-len(rows) // 13)                              # at most 13 dates on the axis, the newest always there
    day = lambda d: f"{date.fromisoformat(d):%b} {date.fromisoformat(d).day}"
    cols = "\n".join(f'<li title="Week of {long_date(d)}: {n}"><b>{n}</b><i style="height:{n / top * 85:.1f}%"></i>'
                     + (f"<span>{day(d)}</span>" if (len(rows) - 1 - i) % step == 0 else "") + "</li>" for i, (d, n) in enumerate(rows))
    table = "".join(f"<tr><td>{long_date(d)}</td><td>{n}</td></tr>" for d, n in reversed(rows))
    note = "By week, starting on Monday. The newest week is not over yet."
    if older:
        note += f" {older} more tools were on the list before submissions opened."
    return (f'<section><h2>Tools added per week</h2><p class="note">{note}</p><ol class="weeks{" many" if many else ""}">{cols}</ol>'
            f"<details><summary>Show as a table</summary><table><tr><th>Week of</th><th>Tools added</th></tr>{table}</table></details></section>")


def render_page(cats, tools, history, today):
    n, active = listed(tools), [t for t in tools if t["status"] == "active"]
    headline = f"{n['tools']} tools from {n['sites']} websites, with submissions from {n['submitters']} people"
    lead = (f"{n['free']} are free and {n['tools'] - n['free']} have paid extras. {n['open_source']} link their source code, and "
            f"{n['in_browser']} run in your browser, according to the people who submitted them.")
    sections, added = [], weeks(tools, today)
    if added:
        sections.append(growth(added, sum(t["submitted_by"] == "legacy" for t in active)))
    used = Counter(t["category"] for t in active)
    rows = sorted(((c["name"], used[c["id"]], f"./?category={c['id']}", True) for c in cats if used[c["id"]]), key=lambda r: (-r[1], r[0].casefold()))
    sections.append('<section><h2>Tools by category</h2><p class="note">Choose a category to see its tools.</p>' + bars(rows, "cats") + "</section>")
    pair = []
    if history:
        last = history[-1]
        total = last["submissions"]["total"]
        if total:
            groups = [(label, k, None, label == "Accepted") for label, k in outcome_groups(last["submissions"])]
            pair.append(f'<section><h2>What happened to {total} submissions</h2><p class="note">Every accepted tool was approved by a person. Counted on {long_date(last["date"])}.</p>'
                        + bars(groups, total=total) + "</section>")
        checked = next((r for r in reversed(history) if r["health"]), None)
        if checked:
            h = checked["health"]
            count = sum(h.values())
            pair.append(f'<section><h2>Weekly health check</h2><p class="note">{h["pass"]} of {count} tools passed every check on {long_date(checked["date"])}.</p>'
                        + bars([("Passed every check", h["pass"], None, True), ("Something to look at", h["warn"], None, False),
                                ("Failed a check", h["fail"], None, False)], total=count) + "</section>")
    if pair:
        sections.append('<div class="pair">' + "\n".join(pair) + "</div>")
    page = (B.TPL / "stats.html.tpl").read_text(encoding="utf-8")
    for k, v in {"{{HEADLINE}}": headline, "{{LEAD}}": lead, "{{ISSUE_URL}}": escape(B.ISSUE_URL), "{{UPDATED}}": today,
                 "{{SECTIONS}}": "\n".join(sections)}.items():
        page = page.replace(k, v)
    return page


def main():
    ap = argparse.ArgumentParser()
    for name in ("issues", "health", "status", "history", "summary"):
        ap.add_argument(f"--{name}", required=True)
    a = ap.parse_args()
    read = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    path = Path(a.history)
    history = read(path) if path.exists() else []          # a damaged file stops here, so it is never replaced by a new one
    _, tools, errors, _ = B.load()
    if errors:
        raise SystemExit("data/ is invalid, fix it first")
    subs, day = submissions(read(a.issues)), C.now_iso()[:10]
    verdicts = Counter(h["verdict"] for h in read(a.health)["tools"].values())
    health = None if read(a.status)["outage"] else {v: verdicts[v] for v in ("pass", "warn", "fail")}
    history = [r for r in history if r["date"] != day]
    row = history_row(day, tools, health, subs)
    Path(a.summary).write_text(summary(row, history[-1] if history else None, subs), encoding="utf-8")
    path.write_text("[\n" + ",\n".join(json.dumps(r) for r in history + [row]) + "\n]\n", encoding="utf-8")
    print(f"{row['tools']} tools, {subs['total']} submissions, {len(history) + 1} rows of history")


if __name__ == "__main__":
    main()
