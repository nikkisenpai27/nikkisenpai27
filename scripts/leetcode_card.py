#!/usr/bin/env python3
"""Generate assets/leetcode-card.svg from live LeetCode data (stdlib only)."""
import base64, datetime as dt, json, os, sys, textwrap, time, urllib.request
from xml.sax.saxutils import escape

USERNAME = os.environ.get("LEETCODE_USERNAME", "nikkisenpai27")
OUT = os.environ.get("OUT_PATH", "assets/leetcode-card.svg")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"

QUERY = """
query($u: String!, $y: Int) {
  matchedUser(username: $u) {
    username
    profile { realName userAvatar ranking aboutMe }
    submitStats { acSubmissionNum { difficulty count } }
    userCalendar(year: $y) { streak totalActiveDays submissionCalendar }
  }
  allQuestionsCount { difficulty count }
}"""


def gql(variables):
    req = urllib.request.Request(
        "https://leetcode.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Content-Type": "application/json", "Referer": "https://leetcode.com",
                 "Origin": "https://leetcode.com", "Accept": "application/json", "User-Agent": UA},
    )
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)["data"]
        except Exception as e:
            last = e
            print(f"LeetCode request failed (try {attempt + 1}/3): {e}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    sys.exit(f"Could not reach LeetCode: {last}")


def local_avatar():
    path = os.environ.get("AVATAR_FALLBACK", "assets/pfp.jpg")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()
    return None


def fetch_avatar(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            mime = r.headers.get_content_type() or "image/png"
            return f"data:{mime};base64," + base64.b64encode(r.read()).decode()
    except Exception as e:  # fall back to the picture saved in the repo
        print("avatar fetch failed, using local file:", e, file=sys.stderr)
        return local_avatar()


def collect():
    today = dt.datetime.now(dt.timezone.utc).date()
    cur = gql({"u": USERNAME, "y": today.year})
    user = cur["matchedUser"]
    if not user:
        sys.exit(f"LeetCode user {USERNAME!r} not found")
    days = {}
    years = {today.year, (today - dt.timedelta(weeks=26)).year}
    for y in years:
        d = cur if y == today.year else gql({"u": USERNAME, "y": y})
        cal = json.loads(d["matchedUser"]["userCalendar"]["submissionCalendar"] or "{}")
        for ts, n in cal.items():
            day = dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).date()
            days[day] = days.get(day, 0) + int(n)
    solved = {x["difficulty"]: x["count"] for x in user["submitStats"]["acSubmissionNum"]}
    total = {x["difficulty"]: x["count"] for x in cur["allQuestionsCount"]}
    cal_cur = user["userCalendar"]
    year_subs = sum(n for d, n in days.items() if (today - d).days < 365)
    return {
        "today": today, "days": days, "solved": solved, "total": total,
        "name": user["profile"]["realName"] or user["username"],
        "username": user["username"],
        "rank": user["profile"]["ranking"],
        "bio": (user["profile"]["aboutMe"] or "").strip(),
        "avatar": (fetch_avatar(user["profile"]["userAvatar"]) if user["profile"]["userAvatar"] else local_avatar()),
        "streak": cal_cur["streak"], "active": cal_cur["totalActiveDays"],
        "year_subs": year_subs,
    }


import math, random

KANA = "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン0123456789"
FONT_JP = "'Noto Sans JP','Yu Gothic','Hiragino Sans','Meiryo','MS Gothic',monospace"


def plexus(W, H):
    """Drifting nodes joined by faint lines; endpoints share each node's animation."""
    rnd = random.Random(27)
    nodes = []
    for _ in range(24):
        nodes.append((rnd.uniform(15, W - 15), rnd.uniform(15, H - 15),
                      rnd.uniform(-20, 20), rnd.uniform(-14, 14), rnd.uniform(9, 16)))

    def anim(attr, v0, dv, dur):
        return (f'<animate attributeName="{attr}" values="{v0:.1f};{v0+dv:.1f};{v0:.1f}" '
                f'dur="{dur:.1f}s" repeatCount="indefinite"/>')

    out = []
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            dist = math.hypot(a[0] - b[0], a[1] - b[1])
            if dist < 175:
                op = 0.06 + 0.30 * (1 - dist / 175)
                out.append(
                    f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
                    f'stroke="#8b6fe0" stroke-opacity="{op:.2f}" stroke-width="1">'
                    + anim("x1", a[0], a[2], a[4]) + anim("y1", a[1], a[3], a[4])
                    + anim("x2", b[0], b[2], b[4]) + anim("y2", b[1], b[3], b[4]) + '</line>')
    for x, y, dx, dy, dur in nodes:
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rnd.choice([1.8, 2.4, 3])}" fill="#b79cff" '
                   f'fill-opacity="0.75" filter="url(#glow)">' + anim("cx", x, dx, dur) + anim("cy", y, dy, dur) + '</circle>')
    return "\n".join(out)


def rain(W, H):
    """Falling Japanese-character columns, brightest at the head."""
    rnd = random.Random(5)
    out = []
    for c in range(int(W / 24)):
        x = 14 + c * 24 + rnd.uniform(-4, 4)
        length, fs = rnd.randint(7, 13), rnd.choice([11, 12, 13])
        dur = rnd.uniform(6, 13)
        spans = []
        for k in range(length):
            frac = (k + 1) / length
            fill = "#e9d5ff" if k == length - 1 else "#a78bfa"
            spans.append(f'<tspan x="{x:.1f}" dy="{fs + 2}" fill="{fill}" '
                         f'fill-opacity="{0.07 + 0.5 * frac ** 1.5:.2f}">{rnd.choice(KANA)}</tspan>')
        total = length * (fs + 2)
        out.append(f'<text y="0" font-size="{fs}" style="font-family:{FONT_JP}">{"".join(spans)}'
                   f'<animateTransform attributeName="transform" type="translate" '
                   f'values="0 {-total};0 {H + 10}" dur="{dur:.1f}s" begin="-{rnd.uniform(0, dur):.1f}s" '
                   f'repeatCount="indefinite"/></text>')
    return "\n".join(out)


def heat_color(n):
    if n <= 0: return "#1e1730"
    if n == 1: return "#4c3a8a"
    if n <= 3: return "#7c5cd6"
    if n <= 6: return "#a78bfa"
    return "#e9d5ff"


def render(d):
    W, H = 940, 300
    s = []
    a = s.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
      f'width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
      f'aria-label="LeetCode stats for {escape(d["username"])}">')
    a('''<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#120d1c"/><stop offset="1" stop-color="#0a0810"/></linearGradient>
<linearGradient id="gl" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#e9d5ff"/><stop offset="1" stop-color="#a78bfa"/></linearGradient>
<clipPath id="av"><circle cx="72" cy="72" r="40"/></clipPath>
<filter id="glow"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<style>
text{font-family:"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
.t{fill:#f3e8ff}.m{fill:#a99bd1}.d{fill:#7d6fa8}
</style>''')
    a(f'<defs><clipPath id="card"><rect x="5" y="5" width="{W-10}" height="{H-10}" rx="28"/></clipPath>'
      '<filter id="bigglow" x="-20%" y="-80%" width="140%" height="260%"><feGaussianBlur stdDeviation="7"/></filter></defs>')
    a(f'<rect x="5" y="5" width="{W-10}" height="{H-10}" rx="28" fill="url(#bg)"/>')
    a('<g clip-path="url(#card)">')
    a('<g opacity="0.9">' + plexus(W, H) + '</g>')
    a('<g opacity="0.45">' + rain(W, H) + '</g>')
    a('</g>')
    a(f'<rect x="5" y="5" width="{W-10}" height="{H-10}" rx="28" fill="none" stroke="#3b2f5c" stroke-width="2"/>')

    # avatar
    a('<circle cx="72" cy="72" r="43" fill="none" stroke="#a78bfa" stroke-width="2.5" filter="url(#glow)"/>')
    if d["avatar"]:
        a(f'<image href="{d["avatar"]}" x="32" y="32" width="80" height="80" clip-path="url(#av)" preserveAspectRatio="xMidYMid slice"/>')
    else:
        a('<circle cx="72" cy="72" r="40" fill="#2a2045"/>')

    # name / bio
    nm = escape(d["name"])
    a(f'<text x="132" y="62" font-size="26" font-weight="800" fill="#a78bfa" filter="url(#bigglow)">'
      f'<animate attributeName="opacity" values="0.5;1;0.5" dur="3.2s" repeatCount="indefinite"/>{nm}</text>')
    a(f'<text x="132" y="62" font-size="26" font-weight="800" fill="url(#gl)" filter="url(#glow)">{nm}</text>')
    a(f'<text x="132" y="84" class="m" font-size="13">@{escape(d["username"])}  ·  LeetCode</text>')
    bio = " ".join(d["bio"].split()) or "No bio yet"
    lines = textwrap.wrap(bio, 56)
    if len(lines) > 2:
        lines = lines[:2]
        lines[1] = lines[1][:53].rstrip() + "…"
    for i, ln in enumerate(lines):
        a(f'<text x="132" y="{106 + i*17}" class="d" font-size="12.5" font-style="italic">{escape(ln)}</text>')

    # stat boxes
    rank = f'#{d["rank"]:,}' if d["rank"] else "N/A"
    boxes = [("GLOBAL RANK", rank, 112), (d.get("streak_label", "STREAK"), (f'{d["streak"]} d' if d["streak"] is not None else "—"), 92),
             ("ACTIVE DAYS", ("—" if d["active"] is None else str(d["active"])), 92),
             ("SUBMISSIONS 1Y", ("—" if d["year_subs"] is None else str(d["year_subs"])), 98)]
    x = 497
    for label, val, w in boxes:
        a(f'<rect x="{x}" y="28" width="{w}" height="72" rx="14" fill="#1a1230" stroke="#3b2f5c"/>')
        a(f'<text x="{x+w/2}" y="62" text-anchor="middle" font-size="18" font-weight="700" fill="url(#gl)" filter="url(#glow)">{escape(val)}</text>')
        a(f'<text x="{x+w/2}" y="85" text-anchor="middle" class="m" font-size="9.5" letter-spacing="1">{label}</text>')
        x += w + 8

    # divider
    a(f'<line x1="40" y1="138" x2="{W-40}" y2="138" stroke="#2a2045"/>')

    # solved ring
    all_solved = d["solved"].get("All")
    all_total = d["total"].get("All", 1) or 1
    shown_solved = "—" if all_solved is None else all_solved
    all_solved = all_solved or 0
    r = 42; c = 2 * 3.14159265 * r
    frac = min(all_solved / all_total, 1)
    a(f'<circle cx="92" cy="206" r="{r}" fill="none" stroke="#1e1730" stroke-width="8"/>')
    a(f'<circle cx="92" cy="206" r="{r}" fill="none" stroke="#a78bfa" stroke-width="8" stroke-linecap="round" '
      f'stroke-dasharray="{c*frac:.1f} {c:.1f}" transform="rotate(-90 92 206)" filter="url(#glow)"/>')
    a(f'<text x="92" y="209" text-anchor="middle" class="t" font-size="22" font-weight="700">{shown_solved}</text>')
    a(f'<text x="92" y="225" text-anchor="middle" class="m" font-size="9.5" letter-spacing="1">SOLVED</text>')

    # difficulty bars
    rows = [("Easy", "#7ee0c3", 172), ("Medium", "#fbbf6a", 204), ("Hard", "#f87aa0", 236)]
    for name, col, y in rows:
        sv, tt = d["solved"].get(name, 0), d["total"].get(name, 1) or 1
        a(f'<text x="170" y="{y-176+182}" class="m" font-size="12">{name}</text>')
        a(f'<rect x="228" y="{y-176+173}" width="190" height="8" rx="4" fill="#1e1730"/>')
        a(f'<rect x="228" y="{y-176+173}" width="{190*min(sv/tt,1):.1f}" height="8" rx="4" fill="{col}"/>')
        a(f'<text x="430" y="{y-176+182}" class="t" font-size="12">{"—" if name not in d["solved"] else sv}<tspan class="d">/{tt}</tspan></text>')

    # heatmap (26 weeks)
    today = d["today"]
    last_sun = today - dt.timedelta(days=(today.weekday() + 1) % 7)
    start = last_sun - dt.timedelta(weeks=25)
    a('<text x="525" y="158" class="m" font-size="10" letter-spacing="1">CONTRIBUTIONS · LAST 26 WEEKS</text>')
    for col in range(26):
        for row in range(7):
            day = start + dt.timedelta(days=col * 7 + row)
            if day > today:
                continue
            n = d["days"].get(day, 0)
            a(f'<rect x="{525 + col*15}" y="{171 + row*15}" width="12" height="12" rx="3" fill="{heat_color(n)}"><title>{day}{"" if d.get("approx") else f": {n}"}</title></rect>')

    # footer
    a(f'<text x="40" y="{H-16}" class="d" font-size="10" letter-spacing="3">✦ CODE · SOLVE · REPEAT ✦</text>')
    a(f'<text x="{W-40}" y="{H-16}" text-anchor="end" class="d" font-size="10">updated {today} UTC</text>')
    a('</svg>')
    return "\n".join(s)


if __name__ == "__main__":
    data = collect()
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(render(data))
    print("wrote", OUT)
