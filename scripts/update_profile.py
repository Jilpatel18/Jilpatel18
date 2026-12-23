"""Draws assets/profile.svg and README.md from profile.json and live GitHub data."""
import base64, datetime as dt, hashlib, html, io, json, os, textwrap, urllib.request
from collections import Counter
from PIL import Image, ImageFilter

USER = "Jilpatel18"
COLS, CW, LH = 84, 4.95, 7.6   # ASCII grid: columns, cell width, line height

def gql(query, **variables):
    req = urllib.request.Request("https://api.github.com/graphql",
        json.dumps({"query": query, "variables": variables}).encode(),
        {"Authorization": "bearer " + os.environ["PROFILE_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        raise RuntimeError(out["errors"])
    return out["data"]

def fetch():
    u = gql("""query($u:String!){user(login:$u){createdAt avatarUrl(size:400)
      followers{totalCount} following{totalCount}
      repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC){
        totalCount nodes{stargazerCount primaryLanguage{name}}}}}""", u=USER)["user"]
    today = dt.datetime.now(dt.timezone.utc).date()
    created = dt.date.fromisoformat(u["createdAt"][:10])
    days = {}
    for year in range(created.year, today.year + 1):
        c = gql("""query($u:String!,$a:DateTime!,$b:DateTime!){user(login:$u){contributionsCollection(from:$a,to:$b){
          contributionCalendar{weeks{contributionDays{contributionCount date}}}}}}""",
          u=USER, a=f"{year}-01-01T00:00:00Z", b=f"{year}-12-31T23:59:59Z")["user"]["contributionsCollection"]
        for w in c["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                if d["date"] <= today.isoformat():
                    days[d["date"]] = d["contributionCount"]
    counts = [days[k] for k in sorted(days)]
    best = run = 0
    for n in counts:
        run = run + 1 if n else 0
        best = max(best, run)
    streak = 0
    past = counts[:-1] if counts and not counts[-1] else counts  # today may still be empty
    for n in reversed(past):
        if not n:
            break
        streak += 1
    months = (today.year - created.year) * 12 + today.month - created.month - (today.day < created.day)
    repos = u["repositories"]
    langs = Counter(r["primaryLanguage"]["name"] for r in repos["nodes"] if r["primaryLanguage"])
    with urllib.request.urlopen(u["avatarUrl"], timeout=30) as r:
        avatar = r.read()
    return {"Repos": repos["totalCount"], "Stars": sum(r["stargazerCount"] for r in repos["nodes"]),
            "Followers": u["followers"]["totalCount"], "Following": u["following"]["totalCount"],
            "Contributions": sum(counts), "Active days": sum(1 for n in counts if n),
            "Streak": f"{streak}d", "Best streak": f"{best}d",
            "uptime": f"{months // 12} years, {months % 12} months on GitHub",
            "languages": ", ".join(n for n, _ in langs.most_common(4)), "avatar": avatar}

FONT = "ui-monospace,SFMono-Regular,Consolas,Menlo,'DejaVu Sans Mono',monospace"

def text(x, y, s, size=16, fill="#e6e8f2", extra=""):
    # textLength pins the width, so the layout is the same with any monospace font
    return (f'<text x="{x:.1f}" y="{y}" font-size="{size}" fill="{fill}" textLength="{len(s) * size * 0.6:.1f}" '
            f'lengthAdjust="spacingAndGlyphs" xml:space="preserve" {extra}>{html.escape(s)}</text>')

def mix(a, b, t):
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))

def ascii_art(source, x0, y0, w, h):
    """Coloured ASCII: denser and brighter characters mean a brighter pixel."""
    im = Image.open(source).convert("RGBA")
    box = im.getchannel("A").point(lambda a: 255 if a > 128 else 0).getbbox()
    im = im.crop(box)
    im = im.crop((round(im.width * 0.1), 0, round(im.width * 0.9), im.height)).filter(ImageFilter.UnsharpMask(2, 220, 0))
    rows = round(COLS * im.height / im.width * CW / LH)
    if rows * LH > h:
        rows = int(h // LH)
    cols = min(COLS, round(rows * LH * im.width / im.height / CW))
    small = im.resize((cols, rows), Image.LANCZOS)
    left, top = x0 + (w - cols * CW) / 2, y0 + (h - rows * LH) / 2
    out = []
    for y in range(rows):
        spans = []  # [colour, characters, x positions]
        for x in range(cols):
            r, g, b, a = small.getpixel((x, y))
            if a < 110:
                continue
            l = (0.3 * r + 0.59 * g + 0.11 * b) / 255
            if b > r + 60 and b > 130:             # glowing blue
                colour, char = "#4fe0ff", "#"
            elif l > 0.5:                          # face, shirt, highlights: solid and warm
                colour = mix((214, 164, 140), (255, 240, 225), round((l - 0.5) * 12) / 6)
                char = "@" if l > 0.72 else "%"
            elif l > 0.2:                          # hands, folds, edges
                colour, char = mix((135, 128, 200), (225, 220, 255), round((l - 0.2) * 10) / 3), "*" if l > 0.33 else "+"
            elif l > 0.07:                         # hood and jacket
                colour, char = "#6f68b8", "=" if l > 0.12 else "-"
            else:                                  # black: glasses, tie, hair shadow
                colour, char = "#474284", ":"
            if not spans or spans[-1][0] != colour:
                spans.append([colour, "", []])
            spans[-1][1] += char
            spans[-1][2].append(f"{left + x * CW:.1f}")
        line = "".join(f'<tspan x="{" ".join(xs)}" fill="{c}">{html.escape(s)}</tspan>' for c, s, xs in spans)
        out.append(f'<text y="{top + (y + 1) * LH:.1f}" font-size="8.6" font-weight="bold">{line}</text>')
    return "".join(out)

def field(x, y, width, label, value, size=16):
    cw = size * 0.6
    room = int(width / cw) - len(label) - 7
    value = str(value) if len(str(value)) <= room else str(value)[: room - 1] + "…"
    start = x + (len(label) + 3) * cw + 8
    end = x + width - len(value) * cw - 8
    dots = f'<line x1="{start:.1f}" y1="{y - 3}" x2="{end:.1f}" y2="{y - 3}" stroke="#7c80a8" stroke-width="2" stroke-dasharray="2 6"/>'
    return (text(x, y, "·", size) + text(x + 2 * cw, y, label + ":", size, "#4fe3d8", 'font-weight="bold"')
            + dots + text(x + width - len(value) * cw, y, value, size))

def card(cfg, d):
    X, W = 492, 560
    get = lambda k: d.get(k, "...")
    body, y = [], 92

    def header(title, lead="─ ", fill="#e6e8f2"):
        head = lead + title
        rule = X + len(head) * 9.6 + 10
        return (text(X, y, head, 16, fill, 'font-weight="bold"')
                + f'<line x1="{rule:.0f}" y1="{y - 5}" x2="{X + W}" y2="{y - 5}" stroke="#8e8fb8"/>')

    body.append(header(f"{USER.lower()}@github", "", "#d8a6ff"))
    y += 26
    langs = cfg["languages"] if cfg["languages"] != "auto" else get("languages")
    for label, value in [("Name", cfg["name"]), ("Role", cfg["role"]), ("Host", cfg["host"]),
                         ("Location", cfg["location"]), ("Uptime", get("uptime")), ("Languages", langs)]:
        body.append(field(X, y, W, label, value))
        y += 23
    y += 16
    body.append(header("About"))
    y += 24
    for line in textwrap.wrap(cfg["about"], 55):
        body.append(text(X + 19, y, line))
        y += 22
    for title, items in [("Contact", [(k, v.split("//")[-1].removeprefix("www.").rstrip("/")) for k, v in cfg["contact"].items()]),
                         ("Projects", list(cfg["projects"].items()))]:
        y += 16
        body.append(header(title))
        y += 25
        for label, value in items:
            body.append(field(X, y, W, label, value))
            y += 23
    y += 16
    body.append(header("GitHub Stats"))
    y += 25
    for a, b in [("Repos", "Stars"), ("Followers", "Following"), ("Contributions", "Active days"), ("Streak", "Best streak")]:
        body.append(field(X, y, 270, a, get(a)) + text(X + 279, y, "|", 16, "#7c80a8") + field(X + 298, y, W - 298, b, get(b)))
        y += 23
    height = y + 14

    px, py, pw, ph = 28, 74, 436, height - 100
    source = cfg["ascii_image"]
    if source == "avatar":
        source = io.BytesIO(d["avatar"]) if d.get("avatar") else None
    art = photo = ""
    if source:
        raw = source.getvalue() if isinstance(source, io.BytesIO) else open(source, "rb").read()
        art = ascii_art(io.BytesIO(raw), px + 8, py + 8, pw - 16, ph - 16)
        thumb = io.BytesIO()
        Image.open(io.BytesIO(raw)).convert("RGBA").resize((160, 160), Image.LANCZOS).save(thumb, "PNG")
        cx, cy = px + pw - 52, py + ph - 52
        photo = (f'<circle cx="{cx}" cy="{cy}" r="44" fill="#f4c95d" stroke="#1b1c3a" stroke-width="4"/>'
                 f'<clipPath id="c"><circle cx="{cx}" cy="{cy}" r="42"/></clipPath>'
                 f'<image x="{cx - 44}" y="{cy - 40}" width="88" height="88" clip-path="url(#c)" '
                 f'href="data:image/png;base64,{base64.b64encode(thumb.getvalue()).decode()}"/>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{height}" viewBox="0 0 1080 {height}" font-family="{FONT}">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2b2360"/><stop offset=".5" stop-color="#191a36"/><stop offset="1" stop-color="#06333f"/></linearGradient>
<radialGradient id="glow" cx=".55" cy="0" r=".55"><stop offset="0" stop-color="#8a2f7a" stop-opacity=".8"/><stop offset="1" stop-color="#8a2f7a" stop-opacity="0"/></radialGradient>
</defs>
<rect x="1" y="1" width="1078" height="{height - 2}" rx="20" fill="url(#bg)" stroke="#4a4a7c" stroke-width="2"/>
<rect x="1" y="1" width="1078" height="{height - 2}" rx="20" fill="url(#glow)"/>
<circle cx="34" cy="28" r="7" fill="#ff5f57"/><circle cx="57" cy="28" r="7" fill="#febc2e"/><circle cx="80" cy="28" r="7" fill="#28c840"/>
<rect x="110" y="10" width="160" height="38" rx="7" fill="#ffffff" opacity=".09"/>
{text(128, 35, "README.md", 17, extra='font-weight="bold"')}
{text(1054 - len(USER + "~/") * 9, 34, "~/" + USER, 15, "#a9abd0")}
<line x1="1" y1="56" x2="1079" y2="56" stroke="#ffffff" opacity=".12"/>
<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="10" fill="#0e0f26" opacity=".72" stroke="#6b6da8"/>
{art}
<rect x="{px}" y="{py}" width="{pw}" height="2" fill="#5ce1ff" opacity=".55"><animate attributeName="y" values="{py};{py + ph - 2};{py}" dur="8s" repeatCount="indefinite"/></rect>
{photo}
{"".join(body)}
</svg>
"""

def button(label, accent):
    w = len(label) * 9.6 + 56
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="40" viewBox="0 0 {w:.0f} 40" font-family="{FONT}">'
            f'<rect x="1" y="1" width="{w - 2:.0f}" height="38" rx="9" fill="#191a36" stroke="{accent}" stroke-width="2"/>'
            + text(16, 26, label, 16, "#ffffff", 'font-weight="bold"')
            + text(w - 30, 26, "↗", 16, accent) + "</svg>\n")

def readme(cfg, version):
    """README with the card, then one clickable button per project and contact link."""
    os.makedirs("assets/buttons", exist_ok=True)
    for old in os.listdir("assets/buttons"):
        os.remove(os.path.join("assets/buttons", old))
    rows = []
    for kind, accent, links in [
            ("project", "#d8a6ff", [(k, f"https://github.com/{USER}/{k}") for k in cfg["projects"]]),
            ("contact", "#4fe3d8", list(cfg["contact"].items()))]:
        row = []
        for label, url in links:
            svg = button(label, accent)
            name = "".join(c if c.isalnum() else "-" for c in f"{kind}-{label}").lower()
            path = f"assets/buttons/{name}.svg"
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)
            tag = hashlib.sha1(svg.encode()).hexdigest()[:8]
            row.append(f'<a href="{html.escape(url)}"><img src="{path}?v={tag}" height="36" alt="{html.escape(label)}" /></a>')
        rows.append("\n".join(row))
    alt = html.escape(f'{cfg["name"]}: {cfg["role"]}, {cfg["location"]}')
    return ("<!-- Generated file. Edit profile.json instead: changes here are overwritten. -->\n"
            f'<div align="center">\n\n<img src="assets/profile.svg?v={version}" width="100%" alt="{alt}" />\n\n'
            + "\n<br />\n".join(rows) + "\n\n</div>\n")

if __name__ == "__main__":
    with open("profile.json", encoding="utf-8") as f:
        cfg = json.load(f)
    data = fetch() if os.environ.get("PROFILE_TOKEN") else {}
    os.makedirs("assets", exist_ok=True)
    with open("assets/profile.svg", "w", encoding="utf-8") as f:
        picture = card(cfg, data)
        f.write(picture)
    with open("README.md", "w", encoding="utf-8") as f:
        # a new address whenever the card changes, so browsers do not show a cached copy
        f.write(readme(cfg, hashlib.sha1(picture.encode()).hexdigest()[:8]))
