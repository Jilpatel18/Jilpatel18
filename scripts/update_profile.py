"""Builds README.md as plain text from profile.json and live GitHub data."""
import datetime as dt, html, io, json, os, textwrap, urllib.request
from collections import Counter
from PIL import Image, ImageFilter

USER = "Jilpatel18"
ART, GAP, INFO = 40, 3, 54   # column widths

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

def ascii_art(source):
    im = Image.open(source).convert("RGBA")
    box = im.getchannel("A").point(lambda a: 255 if a > 128 else 0).getbbox()
    im = im.crop(box).filter(ImageFilter.UnsharpMask(2, 180, 0))
    small = im.resize((ART, round(ART * im.height / im.width * 0.46)), Image.LANCZOS)
    ramp = " .:-=+*#%@"
    lines = []
    for y in range(small.height):
        line = ""
        for x in range(small.width):
            r, g, b, a = small.getpixel((x, y))
            light = (0.3 * r + 0.59 * g + 0.11 * b) / 255
            line += " " if a < 110 else ramp[max(1, round(min(1, 0.12 + light ** 0.7) * 9))]
        lines.append(line)
    return lines

# Every info line is (visible width, html)
def plain(s):
    return (len(s), html.escape(s))

def title(s, lead="─ "):
    head = lead + s + " "
    return (INFO, html.escape(lead) + f"<b>{html.escape(s)}</b> " + "─" * max(0, INFO - len(head)))

def field(label, value, width=INFO, url=None):
    value = str(value)
    value = value[: width - len(label) - 6]
    dots = "." * max(1, width - len(label) - len(value) - 5)
    shown = html.escape(value)
    if url:
        shown = f'<a href="{html.escape(url)}">{shown}</a>'
    return (width, f"· <b>{label}:</b> {dots} {shown}")

def info_lines(cfg, d):
    get = lambda k: d.get(k, "...")
    langs = cfg["languages"] if cfg["languages"] != "auto" else get("languages")
    out = [title(f"{USER.lower()}@github", ""), field("Name", cfg["name"]), field("Role", cfg["role"]),
           field("Host", cfg["host"]), field("Location", cfg["location"]), field("Uptime", get("uptime")),
           field("Languages", langs), plain(""), title("About")]
    out += [plain("  " + l) for l in textwrap.wrap(cfg["about"], INFO - 2)]
    out += [plain(""), title("Contact")]
    for label, url in cfg["contact"].items():
        out.append(field(label, url.split("//")[-1].removeprefix("www.").rstrip("/"), url=url))
    out += [plain(""), title("Projects")]
    for repo, note in cfg["projects"].items():
        w, line = field(repo, note)
        out.append((w, line.replace(f"<b>{repo}:</b>", f'<b><a href="https://github.com/{USER}/{repo}">{repo}</a>:</b>')))
    out += [plain(""), title("GitHub Stats")]
    for a, b in [("Repos", "Stars"), ("Followers", "Following"), ("Contributions", "Active days"), ("Streak", "Best streak")]:
        left, right = field(a, get(a), 26), field(b, get(b), 25)
        out.append((INFO, f"{left[1]} | {right[1]}"))
    return out

def build(cfg, d):
    source = cfg["ascii_image"]
    if source == "avatar":
        source = io.BytesIO(d["avatar"]) if d.get("avatar") else None
    art = ascii_art(source) if source else []
    info = info_lines(cfg, d)
    height = max(len(art), len(info))
    top = lambda block: (height - len(block)) // 2
    rows = []
    for i in range(height):
        a = art[i - top(art)] if 0 <= i - top(art) < len(art) else ""
        b = info[i - top(info)][1] if 0 <= i - top(info) < len(info) else ""
        rows.append((html.escape(a) + " " * (ART - len(a) + GAP) + b).rstrip())
    note = "<!-- Generated file. Edit profile.json instead: changes here are overwritten. -->"
    return note + "\n<pre>\n" + "\n".join(rows) + "\n</pre>\n"

if __name__ == "__main__":
    with open("profile.json", encoding="utf-8") as f:
        cfg = json.load(f)
    data = fetch() if os.environ.get("PROFILE_TOKEN") else {}
    with open("README.md", "w", encoding="utf-8") as f:
        f.write(build(cfg, data))
