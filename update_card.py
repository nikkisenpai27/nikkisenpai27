#!/usr/bin/env python3
"""Refresh contribution-status.svg with live GitHub data.

Requires env GH_TOKEN (Personal Access Token with repo + read:user).
Optional: GH_USER, SVG, MOCK, TODAY
"""

import json
import os
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USER = os.environ.get("GH_USER", "nikkisenpai27")
TOKEN = os.environ.get("GH_TOKEN", "")
SVG = Path(os.environ.get("SVG", "contribution-status.svg"))
START_YEAR = int(os.environ.get("START_YEAR", "2020"))

YEAR_Q = """query($l:String!,$f:DateTime!,$t:DateTime!){user(login:$l){
  contributionsCollection(from:$f,to:$t){
   totalCommitContributions totalPullRequestContributions
   totalIssueContributions totalPullRequestReviewContributions
   contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""

LANG_Q = """query($l:String!){user(login:$l){createdAt
  repositories(first:100,ownerAffiliations:OWNER,isFork:false){nodes{
   languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""


def gql(q, v):
    if not TOKEN:
        sys.exit("ERROR: GH_TOKEN is missing. Create a Personal Access Token and set it as secret GH_PAT.")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": q, "variables": v}).encode(),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "User-Agent": "contribution-card",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)
    if out.get("errors"):
        sys.exit(f"GraphQL error: {out['errors']}")
    return out["data"]


def fetch():
    if os.environ.get("MOCK"):
        return json.load(open(os.environ["MOCK"]))
    meta = gql(LANG_Q, {"l": USER})["user"]
    created = min(int(meta["createdAt"][:4]), START_YEAR)
    today = datetime.now(timezone.utc).date()
    min_day, max_day = f"{created}-01-01", today.isoformat()
    days, tot = {}, dict(commits=0, prs=0, issues=0, reviews=0)

    for y in range(created, today.year + 1):
        c = gql(YEAR_Q, {
            "l": USER,
            "f": f"{y}-01-01T00:00:00Z",
            "t": f"{y}-12-31T23:59:59Z"
        })["user"]["contributionsCollection"]
        tot["commits"] += c["totalCommitContributions"]
        tot["prs"] += c["totalPullRequestContributions"]
        tot["issues"] += c["totalIssueContributions"]
        tot["reviews"] += c["totalPullRequestReviewContributions"]
        for w in c["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                if min_day <= d["date"] <= max_day:
                    days[d["date"]] = d["contributionCount"]

    langs = {}
    for repo in meta["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]
            langs.setdefault(n["name"], [0, n["color"] or "#8b8b8b"])[0] += e["size"]
    return {"days": days, "totals": tot, "langs": langs}


def streaks(days, today):
    if not days:
        return 0, (0, None, None)
    d = min(date.fromisoformat(k) for k in days)
    last = (0, None, None)
    run, start = 0, None
    while d <= today:
        if days.get(d.isoformat(), 0) > 0:
            if run == 0:
                start = d
            run += 1
            if run > last[0]:
                last = (run, start, d)
        else:
            run = 0
        d += timedelta(days=1)

    d = today if days.get(today.isoformat(), 0) > 0 else today - timedelta(days=1)
    cur = 0
    while days.get(d.isoformat(), 0) > 0:
        cur += 1
        d -= timedelta(days=1)
    return cur, last


def human(n):
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def fdate(d):
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def color(n):
    if n == 0:
        return "#1c1a30"
    if n <= 2:
        return "#0d4b3b"
    if n <= 5:
        return "#0a8a5f"
    if n <= 9:
        return "#05d484"
    return "#05FFA1"


def heatmap(days, today):
    # Align to start of week (Sunday)
    first = today - timedelta(days=(today.weekday() + 1) % 7) - timedelta(weeks=52)
    cells, d = [], first
    while d <= today:
        cells.append((d, days.get(d.isoformat(), 0)))
        d += timedelta(days=1)

    best = max(cells, key=lambda c: c[1]) if cells else (today, 0)
    o = []

    for k in range(1, 53):
        sun = first + timedelta(weeks=k)
        if sun.day <= 7:
            o.append(f'<text class="m" x="{74 + 17 * k}" y="272" font-size="9" fill="#7d77a8">{sun.strftime("%b").upper()}</text>')

    for lab, y in (("Mon", 306), ("Wed", 340), ("Fri", 374)):
        o.append(f'<text class="m" x="40" y="{y}" font-size="9" fill="#7d77a8">{lab}</text>')

    for i, (d, n) in enumerate(cells):
        c, r = divmod(i, 7)
        x, y, dl = 74 + 17 * c, 278 + 17 * r, f"{c * 0.02:.2f}s"
        tip = f"<title>{d.isoformat()}: {n}</title>"

        if d == best[0] and n > 0:
            o.append(f'<rect class="ping" x="{x}" y="{y}" width="14" height="14" rx="3" fill="none" stroke="#FE428E" stroke-width="1.5"/>')
            o.append(f'<rect class="c" style="animation-delay:{dl}" x="{x}" y="{y}" width="14" height="14" rx="3" fill="#FE428E" stroke="#FE428E" stroke-opacity=".45" stroke-width="2">{tip}</rect>')
        elif n >= 10:
            o.append(f'<rect class="t" style="animation-delay:{dl},{(i * 37 % 300) / 100:.2f}s" x="{x}" y="{y}" width="14" height="14" rx="3" fill="#05FFA1" stroke="#05FFA1" stroke-opacity=".35" stroke-width="2">{tip}</rect>')
        else:
            o.append(f'<rect class="c" style="animation-delay:{dl}" x="{x}" y="{y}" width="14" height="14" rx="3" fill="{color(n)}">{tip}</rect>')

    return "\n".join(o), sum(c[1] for c in cells), best[1]


def languages(langs):
    top = sorted(langs.items(), key=lambda kv: kv[1][0], reverse=True)[:6]
    if not top:
        return ""
    s = sum(v[0] for _, v in top)
    avail, bars, leg, x = 1020 - 2 * (len(top) - 1), [], [], 40.0

    for i, (name, (size, col)) in enumerate(top):
        pct = size * 100 / s
        w = max(pct * avail / 100, 3)
        bars.append(f'<rect class="grow" style="animation-delay:{0.9 + 0.15 * i:.2f}s" x="{x:.1f}" y="0" width="{w:.1f}" height="12" fill="{col}"/>')
        x += w + 2
        lx = 46 + 170 * i
        leg.append(
            f'<g class="slide" style="animation-delay:{1.4 + 0.1 * i:.2f}s">'
            f'<circle cx="{lx}.0" cy="500" r="5" fill="{col}" filter="url(#glow)"/>'
            f'<text x="{lx + 12}.0" y="504" font-size="12" font-weight="600" fill="#e6e3ff">{name}</text>'
            f'<text class="m" x="{lx + 12}.0" y="518" font-size="10" fill="#7d77a8">{pct:.2f}%</text></g>'
        )

    return (
        '<g transform="translate(0 464)"><g clip-path="url(#barclip)">\n'
        + "\n".join(bars)
        + '\n<path class="sweep2" d="M-220 0 H-150 L-170 12 H-240 Z" fill="url(#shine)"/></g></g>\n'
        + "\n".join(leg)
    )


def setid(svg, i, val):
    svg, n = re.subn(rf'(id="{i}"[^>]*>)[^<]*', lambda m: m.group(1) + str(val), svg)
    if n != 1:
        print(f"Warning: slot {i} found {n} times", file=sys.stderr)
    return svg


def block(svg, tag, body):
    svg, n = re.subn(rf"<!--{tag}-->.*?<!--/{tag}-->", lambda m: f"<!--{tag}-->{body}<!--/{tag}-->", svg, flags=re.S)
    if n != 1:
        print(f"Warning: block {tag} found {n} times", file=sys.stderr)
    return svg


def main():
    data = fetch()
    today = datetime.now(timezone.utc).date()
    if os.environ.get("TODAY"):
        today = date.fromisoformat(os.environ["TODAY"])

    days, t = data["days"], data["totals"]
    cur, (lng, ls, le) = streaks(days, today)
    heat, last12, best = heatmap(days, today)
    ring = round(226.2 * (min(cur / lng, 1) if lng else 0), 1)

    svg = SVG.read_text(encoding="utf-8")

    for k, v in {
        "v-total": f"{sum(days.values()):,}",
        "v-sync": today.isoformat(),
        "v-cur": f"{cur:,}",
        "v-long": f"{lng:,}",
        "v-range": f"{fdate(ls)} - {fdate(le)}" if ls else "-",
        "v-commits": human(t["commits"]),
        "v-prs": human(t["prs"]),
        "v-issues": human(t["issues"]),
        "v-reviews": human(t["reviews"]),
        "v-last12": f"{last12:,}",
        "v-best": str(best),
    }.items():
        svg = setid(svg, k, v)

    svg = re.sub(
        r'stroke-dasharray="[\d.]+ 226\.2"( transform="rotate\(-90 550 128\)")',
        rf'stroke-dasharray="{ring} 226.2"\1',
        svg,
    )
    svg = re.sub(r"--l:[\d.]+", f"--l:{ring}", svg)
    svg = block(svg, "HEAT", heat)
    svg = block(svg, "LANGS", languages(data["langs"]))

    SVG.write_text(svg, encoding="utf-8")
    print(f"updated {SVG}: total={sum(days.values()):,} streak={cur} longest={lng} last12={last12}")


if __name__ == "__main__":
    main()
