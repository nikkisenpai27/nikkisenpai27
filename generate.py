#!/usr/bin/env python3
"""Regenerate contribution-status.svg from live GitHub data.

Env:
  GH_USER   GitHub username (default: nikkisenpai27)
  GH_TOKEN  token used for the GraphQL API (PAT with read:user recommended,
            so private contributions are counted; GITHUB_TOKEN also works
            for public data)
  OUT       output path (default: contribution-status.svg in repo root)
  MOCK      path to a JSON fixture (offline testing only)
"""
import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
USER = os.environ.get("GH_USER", "nikkisenpai27")
TOKEN = os.environ.get("GH_TOKEN", "")
OUT = Path(os.environ.get("OUT", HERE.parent / "contribution-status.svg"))
API = "https://api.github.com/graphql"


# ----------------------------------------------------------------- data
def gql(query, variables=None):
    req = urllib.request.Request(
        API,
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "contribution-card"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)
    if out.get("errors"):
        sys.exit(f"GraphQL error: {out['errors']}")
    return out["data"]


YEAR_Q = """
query($login:String!,$from:DateTime!,$to:DateTime!){
  user(login:$login){
    contributionsCollection(from:$from,to:$to){
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalPullRequestReviewContributions
      contributionCalendar{ weeks{ contributionDays{ date contributionCount } } }
    }
  }
}"""

LANG_Q = """
query($login:String!){
  user(login:$login){
    createdAt
    repositories(first:100, ownerAffiliations:OWNER, isFork:false){
      nodes{ languages(first:10, orderBy:{field:SIZE, direction:DESC}){
        edges{ size node{ name color } } } }
    }
  }
}"""


def fetch():
    if os.environ.get("MOCK"):
        return json.load(open(os.environ["MOCK"]))
    meta = gql(LANG_Q, {"login": USER})["user"]
    created = datetime.fromisoformat(meta["createdAt"].replace("Z", "+00:00")).year
    today = datetime.now(timezone.utc).date()
    days, tot = {}, dict(commits=0, prs=0, issues=0, reviews=0)
    for year in range(created, today.year + 1):
        frm = f"{year}-01-01T00:00:00Z"
        to = f"{year}-12-31T23:59:59Z"
        c = gql(YEAR_Q, {"login": USER, "from": frm, "to": to})["user"]["contributionsCollection"]
        tot["commits"] += c["totalCommitContributions"]
        tot["prs"] += c["totalPullRequestContributions"]
        tot["issues"] += c["totalIssueContributions"]
        tot["reviews"] += c["totalPullRequestReviewContributions"]
        for w in c["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    langs = {}
    for repo in meta["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]
            cur = langs.setdefault(n["name"], [0, n["color"] or "#8b8b8b"])
            cur[0] += e["size"]
    return {"days": days, "totals": tot, "langs": langs, "created": created}


# ------------------------------------------------------------ calculations
def streaks(days, today):
    d0 = min(date.fromisoformat(k) for k in days)
    longest = (0, None, None)
    run, start = 0, None
    d = d0
    while d <= today:
        if days.get(d.isoformat(), 0) > 0:
            if run == 0:
                start = d
            run += 1
            if run > longest[0]:
                longest = (run, start, d)
        else:
            run = 0
        d += timedelta(days=1)
    # current streak: today may still be empty, so allow starting from yesterday
    d = today if days.get(today.isoformat(), 0) > 0 else today - timedelta(days=1)
    cur = 0
    while days.get(d.isoformat(), 0) > 0:
        cur += 1
        d -= timedelta(days=1)
    return cur, longest, d0


def human(n):
    return f"{n/1000:.1f}k" if n >= 1000 else str(n)


def fmt_date(d):
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def cell_color(n):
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
    # 53 columns, Sunday-first; last column holds today's week
    week_sun = today - timedelta(days=(today.weekday() + 1) % 7)
    first = week_sun - timedelta(weeks=52)
    cells = []
    d = first
    while d <= today:
        cells.append((d, days.get(d.isoformat(), 0)))
        d += timedelta(days=1)
    best = max(cells, key=lambda c: c[1])
    total = sum(c[1] for c in cells)

    out = []
    # month labels: first Sunday of each month (skip the very first column)
    for k in range(1, 53):
        sun = first + timedelta(weeks=k)
        if sun.day <= 7:
            out.append(
                f'<text class="m" x="{74 + 17 * k}" y="272" font-size="9" fill="#7d77a8">{sun.strftime("%b").upper()}</text>'
            )
    for i, (d, n) in enumerate(cells):
        col, row = divmod(i, 7)
        x, y = 74 + 17 * col, 278 + 17 * row
        delay = f"{col * 0.02:.2f}s"
        tip = f"<title>{d.isoformat()}: {n}</title>"
        if d == best[0] and n > 0:
            out.append(
                f'<rect class="ping" x="{x}" y="{y}" width="14" height="14" rx="3" fill="none" stroke="#FE428E" stroke-width="1.5"/>'
            )
            out.append(
                f'<rect class="c" style="animation-delay:{delay}" x="{x}" y="{y}" width="14" height="14" rx="3" fill="#FE428E" stroke="#FE428E" stroke-opacity=".45" stroke-width="2">{tip}</rect>'
            )
        elif n >= 10:
            tw = f"{(i * 37 % 300) / 100:.2f}s"
            out.append(
                f'<rect class="t" style="animation-delay:{delay},{tw}" x="{x}" y="{y}" width="14" height="14" rx="3" fill="#05FFA1" stroke="#05FFA1" stroke-opacity=".35" stroke-width="2">{tip}</rect>'
            )
        else:
            out.append(
                f'<rect class="c" style="animation-delay:{delay}" x="{x}" y="{y}" width="14" height="14" rx="3" fill="{cell_color(n)}">{tip}</rect>'
            )
    return "\n".join(out), total, best[1]


def languages(langs):
    top = sorted(langs.items(), key=lambda kv: kv[1][0], reverse=True)[:6]
    if not top:
        return ""
    s = sum(v[0] for _, v in top)
    gap = 2
    avail = 1020 - gap * (len(top) - 1)
    bars, legend, x = [], [], 40.0
    for i, (name, (size, color)) in enumerate(top):
        pct = size * 100 / s
        w = max(pct * avail / 100, 3)
        bars.append(
            f'<rect class="grow" style="animation-delay:{0.9 + 0.15 * i:.2f}s" x="{x:.1f}" y="0" width="{w:.1f}" height="12" fill="{color}"/>'
        )
        x += w + gap
        lx = 46 + 170 * i
        legend.append(
            f'<g class="slide" style="animation-delay:{1.4 + 0.1 * i:.2f}s">'
            f'<circle cx="{lx}.0" cy="500" r="5" fill="{color}" filter="url(#glow)"/>'
            f'<text x="{lx + 12}.0" y="504" font-size="12" font-weight="600" fill="#e6e3ff">{name}</text>'
            f'<text class="m" x="{lx + 12}.0" y="518" font-size="10" fill="#7d77a8">{pct:.2f}%</text></g>'
        )
    return (
        '<g transform="translate(0 464)"><g clip-path="url(#barclip)">\n'
        + "\n".join(bars)
        + '\n<path class="sweep2" d="M-220 0 H-150 L-170 12 H-240 Z" fill="url(#shine)"/></g></g>\n'
        + "\n".join(legend)
    )


# ------------------------------------------------------------------ main
def main():
    data = fetch()
    today = datetime.now(timezone.utc).date()
    if os.environ.get("TODAY"):
        today = date.fromisoformat(os.environ["TODAY"])
    days, tot = data["days"], data["totals"]
    cur, (lng, ls, le), d0 = streaks(days, today)
    heat, last12, best = heatmap(days, today)
    ring = round(226.2 * (min(cur / lng, 1) if lng else 0), 1)

    vals = {
        "USER": USER,
        "SYNC": today.isoformat(),
        "TOTAL": f"{sum(days.values()):,}",
        "SINCE": fmt_date(date(data["created"], 1, 1)),
        "RING": f"{ring}",
        "CUR": f"{cur:,}",
        "LONG": f"{lng:,}",
        "LONGRANGE": f"{fmt_date(ls)} - {fmt_date(le)}" if ls else "-",
        "COMMITS": human(tot["commits"]),
        "PRS": human(tot["prs"]),
        "ISSUES": human(tot["issues"]),
        "REVIEWS": human(tot["reviews"]),
        "LAST12": f"{last12:,}",
        "BEST": str(best),
        "HEAT": heat,
        "LANGS": languages(data["langs"]),
    }
    svg = (HERE / "template.svg").read_text(encoding="utf-8")
    for k, v in vals.items():
        svg = svg.replace("{{" + k + "}}", v)
    assert "{{" not in svg, "unreplaced token"
    OUT.write_text(svg, encoding="utf-8")
    print(f"wrote {OUT}: total={vals['TOTAL']} streak={cur} longest={lng} last12={last12}")


if __name__ == "__main__":
    main()
