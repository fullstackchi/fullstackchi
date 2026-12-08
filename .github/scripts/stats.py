"""Render assets/stats.svg (monochrome contribution card) from the GitHub GraphQL API.

Usage: GITHUB_TOKEN=... python .github/scripts/stats.py <username> [out.svg]
"""
import datetime as dt
import json
import os
import sys
import urllib.request

USER = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else "assets/stats.svg"
TOKEN = os.environ["GITHUB_TOKEN"]

QUERY = """query($login:String!){user(login:$login){
  createdAt
  repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount}
  contributionsCollection{
    totalCommitContributions totalPullRequestContributions restrictedContributionsCount
    contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}
  }}}"""


def fetch():
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
                                 headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if "errors" in body:
        raise SystemExit(f"graphql error: {body['errors']}")
    return body["data"]["user"]


def streaks(days):
    """days: list of (date, count) ascending. Current streak may end yesterday (today not over yet)."""
    longest = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    cur, items = 0, list(days)
    if items and items[-1][1] == 0:
        items.pop()  # today with no contributions yet does not break the streak
    for _, c in reversed(items):
        if not c:
            break
        cur += 1
    return cur, longest


def level(c, q):
    return 0 if c == 0 else 1 + sum(c > t for t in q)


def render(u):
    cc = u["contributionsCollection"]
    weeks = cc["contributionCalendar"]["weeks"]
    days = [(d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"]]
    cur, longest = streaks(days)
    metrics = [
        (f'{cc["contributionCalendar"]["totalContributions"]:,}', "contributions · year"),
        (str(cur), "day streak"),
        (str(longest), "longest streak"),
        (f'{cc["totalCommitContributions"] + cc["restrictedContributionsCount"]:,}', "commits"),
        (str(u["repositories"]["totalCount"]), "repositories"),
    ]
    nz = sorted(c for _, c in days if c)
    q = [nz[int(len(nz) * f)] for f in (.25, .5, .75)] if nz else [1, 2, 3]
    shades = ["#111111", "#2e2e2e", "#5c5c5c", "#9a9a9a", "#e8e8e8"]

    W, cell, gap = 1000, 14, 4
    step = cell + gap
    gx = (W - (len(weeks) * step - gap)) / 2
    gy = 150
    H = gy + 7 * step + 40
    MONO = "'JetBrains Mono','Fira Code',Consolas,monospace"
    SANS = "'Inter','Segoe UI',Helvetica,Arial,sans-serif"
    p = ['<style>.c{opacity:0;animation:in .5s ease forwards}@keyframes in{to{opacity:1}}'
         '.n{opacity:0;animation:in .8s ease forwards}</style>',
         f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="14" fill="#000" stroke="#1c1c1c"/>']
    col = (W - 2 * gx) / len(metrics)
    for i, (val, lab) in enumerate(metrics):
        x = gx + col * i
        p.append(f'<g class="n" style="animation-delay:{i*.12:.2f}s"><text x="{x:.0f}" y="76" font-family="{SANS}" font-size="34" font-weight="600" fill="#e8e8e8">{val}</text>'
                 f'<text x="{x:.0f}" y="104" font-family="{MONO}" font-size="12" fill="#5c5c5c">{lab}</text></g>')
    p.append(f'<line x1="{gx:.0f}" y1="126" x2="{W-gx:.0f}" y2="126" stroke="#1c1c1c"/>')
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            wd = dt.date.fromisoformat(d["date"]).isoweekday() % 7  # sunday = 0, like GitHub
            c = d["contributionCount"]
            p.append(f'<rect class="c" style="animation-delay:{.4 + wi*.018:.2f}s" x="{gx + wi*step:.0f}" y="{gy + wd*step}" width="{cell}" height="{cell}" rx="3" fill="{shades[level(c, q)]}"><title>{d["date"]}: {c}</title></rect>')
    lx = W - gx - 5 * step - 30
    p.append(f'<text x="{gx:.0f}" y="{H-14}" font-family="{MONO}" font-size="11" fill="#5c5c5c">updated {dt.date.today().isoformat()}</text>')
    p.append(f'<text x="{lx-8}" y="{H-14}" text-anchor="end" font-family="{MONO}" font-size="11" fill="#5c5c5c">less</text>')
    for i, s in enumerate(shades):
        p.append(f'<rect x="{lx + i*step}" y="{H-25}" width="12" height="12" rx="3" fill="{s}"/>')
    p.append(f'<text x="{lx + 5*step + 4}" y="{H-14}" font-family="{MONO}" font-size="11" fill="#5c5c5c">more</text>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img">{"".join(p)}</svg>'


if __name__ == "__main__":
    assert streaks([("a", 1), ("b", 0), ("c", 2), ("d", 3), ("e", 0)]) == (2, 2)
    assert streaks([("a", 1), ("b", 1), ("c", 1)]) == (3, 3)
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(render(fetch()))
    print("wrote", OUT)
