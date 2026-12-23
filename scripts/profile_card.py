"""Draws the pixel-art profile card. Live numbers come from GitHub when GITHUB_TOKEN is set."""
import base64, datetime as dt, json, os, textwrap, urllib.request
from xml.sax.saxutils import escape

USER = "Jilpatel18"
NAME = "Jil Patel"
TAGLINE = "Developer | Cybersecurity enthusiast | Currently learning Rust and backend development."
LOCATION = "Vadodara, India"
FEATURED = [  # repo, fallback description, language
    ("Stem-OS", "Game-based STEM learning platform.", "JavaScript"),
    ("File-Manager-Bash", "Menu-driven terminal file manager.", "Shell"),
]

def gql(query, **variables):
    req = urllib.request.Request("https://api.github.com/graphql",
        json.dumps({"query": query, "variables": variables}).encode(),
        {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        raise RuntimeError(out["errors"])
    return out["data"]

def fetch():
    u = gql("""query($u:String!){user(login:$u){
      createdAt avatarUrl(size:200) followers{totalCount} pullRequests{totalCount}
      repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,orderBy:{field:PUSHED_AT,direction:DESC}){
        totalCount nodes{name description stargazerCount primaryLanguage{name}
          defaultBranchRef{target{... on Commit{history(first:4){nodes{messageHeadline}}}}}}}}}""", u=USER)["user"]
    commits, days = 0, []
    now = dt.datetime.now(dt.timezone.utc)
    for year in range(int(u["createdAt"][:4]), now.year + 1):
        c = gql("""query($u:String!,$a:DateTime!,$b:DateTime!){user(login:$u){contributionsCollection(from:$a,to:$b){
          totalCommitContributions contributionCalendar{weeks{contributionDays{contributionCount date}}}}}}""",
          u=USER, a=f"{year}-01-01T00:00:00Z", b=f"{year}-12-31T23:59:59Z")["user"]["contributionsCollection"]
        commits += c["totalCommitContributions"]
        days += [d for w in c["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    best = run = 0
    for d in sorted(days, key=lambda d: d["date"]):
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)
    repos = u["repositories"]["nodes"]
    log = []
    for r in repos:
        if r["name"] != USER and r["defaultBranchRef"]:
            log += [f'{r["name"]}: {n["messageHeadline"]}' for n in r["defaultBranchRef"]["target"]["history"]["nodes"][:2]]
    with urllib.request.urlopen(u["avatarUrl"], timeout=30) as r:
        avatar = f'data:{r.headers.get_content_type()};base64,' + base64.b64encode(r.read()).decode()
    return dict(commits=commits, prs=u["pullRequests"]["totalCount"], stars=sum(r["stargazerCount"] for r in repos),
                streak=best, followers=u["followers"]["totalCount"], repos=u["repositories"]["totalCount"],
                avatar=avatar, log=log, info={r["name"]: r for r in repos})

# 5x7 pixel font
FONT = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.- ", """
01110 10001 10001 11111 10001 10001 10001|11110 10001 10001 11110 10001 10001 11110|01111 10000 10000 10000 10000 10000 01111|11110 10001 10001 10001 10001 10001 11110|11111 10000 10000 11110 10000 10000 11111|11111 10000 10000 11110 10000 10000 10000|01111 10000 10000 10111 10001 10001 01111|10001 10001 10001 11111 10001 10001 10001|11111 00100 00100 00100 00100 00100 11111|00111 00010 00010 00010 00010 10010 01100|10001 10010 10100 11000 10100 10010 10001|10000 10000 10000 10000 10000 10000 11111|10001 11011 10101 10101 10001 10001 10001|10001 11001 10101 10011 10001 10001 10001|01110 10001 10001 10001 10001 10001 01110|11110 10001 10001 11110 10000 10000 10000|01110 10001 10001 10001 10101 10010 01101|11110 10001 10001 11110 10100 10010 10001|01111 10000 10000 01110 00001 00001 11110|11111 00100 00100 00100 00100 00100 00100|10001 10001 10001 10001 10001 10001 01110|10001 10001 10001 10001 10001 01010 00100|10001 10001 10001 10101 10101 10101 01010|10001 10001 01010 00100 01010 10001 10001|10001 10001 01010 00100 00100 00100 00100|11111 00001 00010 00100 01000 10000 11111|01110 10001 10011 10101 11001 10001 01110|00100 01100 00100 00100 00100 00100 01110|01110 10001 00001 00010 00100 01000 11111|11110 00001 00001 01110 00001 00001 11110|00010 00110 01010 10010 11111 00010 00010|11111 10000 11110 00001 00001 10001 01110|00110 01000 10000 11110 10001 10001 01110|11111 00001 00010 00100 01000 01000 01000|01110 10001 10001 01110 10001 10001 01110|01110 10001 10001 01111 00001 00010 01100|00000 00000 00000 00000 00000 01100 01100|00000 00000 00000 11111 00000 00000 00000|00000 00000 00000 00000 00000 00000 00000""".strip().split("|")))

def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" {extra}/>'

def pix(s, x, y, size, fill):
    out = []
    for i, ch in enumerate(s.upper()):
        for r, row in enumerate(FONT.get(ch, FONT[" "]).split()):
            out += [rect(x + (i * 6 + c) * size, y + r * size, size, size, fill) for c, b in enumerate(row) if b == "1"]
    return "".join(out)

def text(x, y, s, size=13, fill="#c9d1d9", extra=""):
    return f'<text x="{x}" y="{y}" font-family="Consolas,Menlo,DejaVu Sans Mono,monospace" font-size="{size}" fill="{fill}" {extra}>{escape(s)}</text>'

def panel(x, y, w, h):
    return rect(x, y, w, h, "#161b26", 'rx="8" stroke="#30394a"')

def svg(w, h, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" shape-rendering="crispEdges">{body}</svg>'

def scene(log):
    o = [rect(0, 0, 800, 270, "#111629", 'rx="10"')]
    o += [rect(x, 0, 14, 232, "#141a30") for x in range(20, 800, 48)]
    o += [rect(0, 232, 800, 38, "#4a2a1f")] + [rect(x, 232, 3, 38, "#351d16") for x in range(30, 800, 70)]
    # window
    o += [rect(46, 26, 150, 106, "#5a3a28"), rect(54, 34, 134, 90, "#0a0f24")]
    o += [rect(x, y, 3, 3, "#dfe6ff") for x, y in [(66,46),(90,100),(108,42),(140,110),(176,90),(80,72),(166,44)]]
    o += [rect(150,52,18,24,"#f3edc4"), rect(158,48,16,24,"#0a0f24"), rect(72,58,44,9,"#59627f"), rect(82,51,22,9,"#59627f")]
    o += [rect(118,34,6,90,"#5a3a28"), rect(54,77,134,6,"#5a3a28"), rect(40,132,162,9,"#7a5034")]
    # name sign
    wid = len(NAME) * 6 * 4 - 4
    o += [rect(400 - wid//2 - 16, 14, wid + 32, 46, "#f1e7c9"), pix(NAME, 400 - wid//2, 23, 4, "#171717")]
    # monitor, desk, mug, chair
    o += [rect(280,70,240,112,"#8b93a5"), rect(286,76,228,100,"#07120f")]
    for i, line in enumerate((["$ git log --oneline"] + log)[:6]):
        o.append(text(292, 91 + i * 16, line[:33], 11, "#7ee0a1"))
    o += [rect(388,182,24,10,"#8b93a5"), rect(230,192,340,12,"#8a5a36"), rect(248,204,12,38,"#6b432a"), rect(540,204,12,38,"#6b432a")]
    o += [rect(530,170,20,22,"#eee"), rect(550,175,7,11,"#eee")]
    o += [rect(368,206,64,10,"#3b4256"), rect(395,216,10,24,"#596178"), rect(372,240,56,6,"#596178")]
    # lamp
    o += [rect(236,106,34,14,"#e8c34a"), rect(244,98,18,8,"#e8c34a"), rect(251,120,5,70,"#777f92"), rect(240,188,28,5,"#777f92"),
          '<polygon points="236,120 270,120 296,192 214,192" fill="#ffe27a" opacity="0.10"/>']
    # plant
    o += [rect(132,212,40,30,"#b95f3c"), rect(127,206,50,9,"#d07248"), rect(149,160,6,46,"#2f8f4e")]
    o += [rect(x, y, 22, 9, "#43b86a") for x, y in [(127,172),(155,163),(130,190),(155,185),(141,152)]]
    # shelves, books, trophies
    o += [rect(604,112,150,8,"#7a5034"), rect(604,170,150,8,"#7a5034")]
    o += [rect(614 + i*17, 112 - h, 13, h, c) for i, (h, c) in enumerate([(38,"#3b82c4"),(46,"#e5b53c"),(40,"#3fa66a"),(48,"#3b82c4"),(36,"#c4483b")])]
    for x in (650, 678, 706):
        o += [rect(x,146,18,11,"#f0b83a"), rect(x+6,157,6,8,"#f0b83a"), rect(x+2,165,14,5,"#b8862a")]
    # clock
    o += ['<circle cx="690" cy="36" r="24" fill="#f1e7c9"/>', rect(688,20,4,18,"#222"), rect(688,35,14,4,"#222")]
    # sleeping cat
    o += [rect(640,222,62,22,"#e39a45"), rect(690,210,30,26,"#eba752"), rect(690,203,8,8,"#eba752"), rect(712,203,8,8,"#eba752"),
          rect(697,222,6,2,"#3a2314"), rect(710,222,6,2,"#3a2314"), rect(626,236,20,8,"#c97f30"),
          pix("Z", 728, 182, 2, "#8c96b5"), pix("Z", 742, 164, 3, "#8c96b5")]
    return "".join(o)

def card(d):
    o = [rect(0, 0, 832, 560, "#0b0e16", 'rx="14"'), '<g transform="translate(16,16)">', scene(d.get("log", [])), '</g>']
    o += [panel(16, 298, 800, 140), text(34, 324, "> ABOUT", 14, "#4ade80"), text(34, 350, NAME, 20, "#fff", 'font-weight="bold"')]
    o += [text(34, 374 + i*18, l) for i, l in enumerate(textwrap.wrap(TAGLINE, 66)[:2])]
    meta = f'{LOCATION} · Parul University · {d.get("followers","--")} followers · {d.get("repos","--")} repositories'
    o.append(text(34, 422, meta, 12, "#8b949e"))
    o += [rect(690, 316, 104, 104, "#e8c34a"), rect(695, 321, 94, 94, "#1d2333")]
    if d.get("avatar"):
        o.append(f'<image x="695" y="321" width="94" height="94" href="{d["avatar"]}"/>')
    else:
        o.append(pix("JP", 720, 354, 4, "#e8c34a"))
    o.append(panel(16, 448, 800, 96))
    for i, (key, label) in enumerate([("commits","COMMITS"),("prs","PULL REQS"),("stars","STARS"),("streak","BEST STREAK")]):
        v = d.get(key)
        s = "--" if v is None else (f"{v/1000:.1f}K" if v >= 1000 else str(v)) + ("D" if key == "streak" else "")
        x = 44 + i * 200
        o += [pix(s, x, 466, 5, "#f5f5f5"), text(x, 526, label, 13, "#8b949e")]
    return svg(832, 560, "".join(o))

def repo_card(name, desc, lang, stars):
    o = [panel(1, 1, 398, 128), rect(16, 20, 88, 88, "#17365c")]
    seed = sum(map(ord, name)) * 2654435761
    for r in range(7):  # mirrored identicon
        for c in range(4):
            if seed >> (r * 4 + c) & 1:
                o += [rect(25 + k*10, 29 + r*10, 10, 10, "#4ea3f5") for k in {c, 6 - c}]
    o.append(text(118, 34, name, 16, "#fff", 'font-weight="bold"'))
    o += [text(118, 56 + i*16, l, 12, "#a9b4c2") for i, l in enumerate(textwrap.wrap(desc, 36, max_lines=2, placeholder="..."))]
    o += [text(118, 108, "★ " + str(stars), 13, "#4ade80"), rect(268, 98, 10, 10, "#4ea3f5"), text(284, 108, lang, 12)]
    return svg(400, 130, "".join(o))

if __name__ == "__main__":
    d = fetch() if os.environ.get("GITHUB_TOKEN") else {}
    os.makedirs("assets", exist_ok=True)
    out = {"assets/profile-card.svg": card(d)}
    for i, (name, desc, lang) in enumerate(FEATURED, 1):
        r = d.get("info", {}).get(name, {})
        out[f"assets/repo-{i}.svg"] = repo_card(name, r.get("description") or desc,
            (r.get("primaryLanguage") or {}).get("name", lang), r.get("stargazerCount", "--"))
    for path, content in out.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
