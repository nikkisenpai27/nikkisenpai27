#!/usr/bin/env python3
"""Add a live stats panel to the contribution card.
Usage: GH_TOKEN=... python upgrade_card.py card.svg
Safe to run repeatedly; run it after your existing card updater."""
import json, os, re, sys, urllib.request

USER = "nikkisenpai27"

def get(url, data=None, headers={}):
    req = urllib.request.Request(url, data, {"User-Agent": USER, **headers})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()

def gql(query, **v):
    body = json.dumps({"query": query, "variables": v}).encode()
    res = json.loads(get("https://api.github.com/graphql", body,
                         {"Authorization": "bearer " + os.environ["GH_TOKEN"]}))
    if "errors" in res:
        sys.exit(res["errors"])
    return res["data"]["user"]

def fetch():
    u = gql("""query($u:String!){user(login:$u){
      followers{totalCount} pullRequests{totalCount} issues{totalCount}
      repositoriesContributedTo{totalCount}
      contributionsCollection{totalCommitContributions totalPullRequestReviewContributions}}}""", u=USER)
    stars = forks = repos = 0
    cursor = None
    while True:
        page = gql("""query($u:String!,$c:String){user(login:$u){
          repositories(first:100,after:$c,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
          totalCount pageInfo{hasNextPage endCursor} nodes{stargazerCount forkCount}}}}""",
          u=USER, c=cursor)["repositories"]
        repos = page["totalCount"]
        stars += sum(n["stargazerCount"] for n in page["nodes"])
        forks += sum(n["forkCount"] for n in page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    try:  # komarev counts hits on its badge; this request adds one
        views = re.findall(r">\s*([\d,]+)\s*<", get(f"https://komarev.com/ghpvc/?username={USER}"))[-1]
    except Exception:
        views = None
    c = u["contributionsCollection"]
    return dict(stars=stars, forks=forks, repos=repos, views=views,
                followers=u["followers"]["totalCount"], prs=u["pullRequests"]["totalCount"],
                issues=u["issues"]["totalCount"], contributed=u["repositoriesContributedTo"]["totalCount"],
                commits=c["totalCommitContributions"], reviews=c["totalPullRequestReviewContributions"])

def rank(s):
    """Same formula as github-readme-stats (GitHub has no official rank)."""
    exp = lambda x: 1 - 2 ** -x
    log = lambda x: x / (1 + x)
    score = (2*exp(s["commits"]/250) + 3*exp(s["prs"]/50) + exp(s["issues"]/25)
             + exp(s["reviews"]/2) + 4*log(s["stars"]/50) + log(s["followers"]/10)) / 12
    pct = (1 - score) * 100
    levels = zip([1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100],
                 ["S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"])
    return next(l for t, l in levels if pct <= t), pct

def panel(s):
    level, pct = rank(s)
    out = ['<!--EXTRA--><g>',
           '<rect x="40" y="530" width="1020" height="2" fill="url(#line)"/>',
           '<text class="m" x="40" y="556" font-size="11" letter-spacing="2" fill="#A9FEF7">PROFILE STATS</text>',
           '<rect x="40" y="568" width="240" height="96" rx="10" fill="#17142a" stroke="#F8D847" stroke-opacity=".45"/>',
           f'<text x="100" y="628" text-anchor="middle" font-size="36" font-weight="800" fill="#F8D847">{level}</text>',
           '<text class="m" x="150" y="610" font-size="11" fill="#b9b4d6">RANK</text>',
           f'<text class="m" x="150" y="630" font-size="11" fill="#7d77a8">TOP {max(pct,0.1):.1f}%</text>']
    items = [("STARS", "stars", "#F8D847"), ("PROFILE VIEWS", "views", "#FE428E"),
             ("FOLLOWERS", "followers", "#05FFA1"), ("FORKS", "forks", "#A9FEF7"),
             ("PUBLIC REPOS", "repos", "#a78bfa"), ("CONTRIBUTED TO", "contributed", "#05FFA1")]
    for i, (label, key, color) in enumerate(items):
        x, y = 300 + (i % 3) * 256, 568 + (i // 3) * 52
        val = s[key]
        val = "n/a" if val is None else f"{val:,}" if isinstance(val, int) else val
        out += [f'<rect x="{x}" y="{y}" width="248" height="44" rx="8" fill="#17142a" stroke="{color}" stroke-opacity=".45"/>',
                f'<text class="m" x="{x+14}" y="{y+27}" font-size="11" letter-spacing="1" fill="#b9b4d6">{label}</text>',
                f'<text x="{x+234}" y="{y+28}" text-anchor="end" font-size="17" font-weight="800" fill="{color}">{val}</text>']
    return "\n".join(out) + "</g><!--/EXTRA-->"

def upgrade(svg, s):
    for old, new in [('viewBox="0 0 1100 530"', 'viewBox="0 0 1100 690"'),
                     ('height="530"', 'height="690"'), ('height="528"', 'height="688"'),
                     ('M14 498 V516', 'M14 658 V676'), ('M1086 498 V516', 'M1086 658 V676'),
                     ('to{transform:translateY(540px)}', 'to{transform:translateY(700px)}')]:
        svg = svg.replace(old, new)
    svg = re.sub(r"<!--EXTRA-->.*?<!--/EXTRA-->\n?", "", svg, flags=re.S)
    at = svg.find("<metadata>")
    if at < 0:
        at = svg.rindex("</svg>")
    return svg[:at] + panel(s) + "\n" + svg[at:]

if __name__ == "__main__":
    path = sys.argv[1]
    with open(path, encoding="utf-8") as f:
        svg = f.read()
    new = upgrade(svg, fetch())
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    print("Updated", path)
