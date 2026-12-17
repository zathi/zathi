#!/usr/bin/env python3
"""Build the profile images from live GitHub data and the livery tokens.

Usage:
  python3 scripts/build.py                 # live data, needs GH_TOKEN
  python3 scripts/build.py --sample FILE   # sample data, no network for GitHub

Tokens come from LIVERY_TOKENS (a path or URL), by default the published
dist/livery.json of zathi/livery. Nothing here invents a colour.
"""
import logging
logging.getLogger("fontTools").setLevel(logging.ERROR)
import argparse, base64, datetime as dt, html, io, json, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "assets", "fonts")
OUT = os.path.join(ROOT, "img")
TOKENS_URL = "https://raw.githubusercontent.com/zathi/livery/main/dist/livery.json"
LOGIN = os.environ.get("PROFILE_LOGIN", "zathi")
W = 840  # GitHub's readme column, give or take

# ---------------------------------------------------------------- tokens

def load_tokens(src):
    if src.startswith("http"):
        with urllib.request.urlopen(src, timeout=30) as r:
            return json.load(r)
    with open(src) as f:
        return json.load(f)


def palette(tokens, theme):
    t = tokens["themes"][theme]
    b = {k.split(".")[-1]: v for k, v in tokens["base"].items() if k.startswith("base.color.")}
    p = {
        "ground": t["bg.ground"], "panel": t["bg.panel"],
        "control": t["bg.control"], "group": t["bg.group"],
        "line": t["line.default"], "subtle": t["line.subtle"],
        "primary": t["text.primary"], "body": t["text.body"],
        "secondary": t["text.secondary"], "tertiary": t["text.tertiary"],
        "critical": t["signal.critical"], "caution": t["signal.caution"],
        "ok": t["signal.ok"], "ask": t["signal.ask"],
        "select": t["signal.select"],
    }
    # neutral ramp for data, darkest to brightest step on this ground
    if theme == "dark":
        p["ramp"] = [t["bg.control"], t["line.default"], t["data.3"],
                     t["data.2"], t["data.1"]]
        p["grain"] = (1, 1, 1, 0.3, -0.15)  # light specks only, mean stays near asphalt
    else:
        p["ramp"] = [t["bg.group"], t["line.default"], b["slate"],
                     t["text.secondary"], t["text.primary"]]
        p["grain"] = (0, 0, 0, -0.35, 0.175)  # dark specks only
    ease = tokens["base"]["easing.default"]
    p["caliper"] = b["dim"]  # carbon #4A4B50, the caliper shown on board 01
    p["ease"] = "cubic-bezier(%s)" % ",".join(str(x) for x in ease)
    p["morph"] = tokens["base"]["duration.morph"]
    return p

# ---------------------------------------------------------------- fonts

def font_face(family, file, text):
    """Subset a font to the glyphs this image uses and inline it."""
    from fontTools import subset
    opts = subset.Options(); opts.flavor = "woff2"; opts.layout_features = ["kern", "liga", "tnum"]
    font = subset.load_font(os.path.join(FONTS, file), opts)
    s = subset.Subsetter(opts); s.populate(text=text + " "); s.subset(font)
    buf = io.BytesIO(); subset.save_font(font, buf, opts)
    data = base64.b64encode(buf.getvalue()).decode()
    return "@font-face{font-family:'%s';src:url(data:font/woff2;base64,%s) format('woff2')}" % (family, data)


class Svg:
    def __init__(self, w, h, p, title):
        self.w, self.h, self.p, self.title = w, h, p, title
        self.body, self.text = [], {"sans": "", "light": "", "mono": "", "medium": ""}

    def add(self, s):
        self.body.append(s)

    def t(self, x, y, s, face="sans", size=13, fill=None, anchor="start", spacing=0, extra=""):
        self.text[face] += s
        fam = {"sans": "g", "light": "gl", "mono": "gm", "medium": "gmd"}[face]
        ls = ' letter-spacing="%s"' % spacing if spacing else ""
        self.add('<text x="%s" y="%s" font-family="%s,system-ui,sans-serif" font-size="%s" fill="%s" text-anchor="%s"%s%s>%s</text>'
                 % (x, y, fam, size, fill or self.p["primary"], anchor, ls, extra, html.escape(s)))

    def render(self):
        p = self.p
        faces = [("g", "Geist-Regular.woff2", "sans"), ("gl", "Geist-Light.woff2", "light"),
                 ("gm", "GeistMono-Regular.woff2", "mono"), ("gmd", "Geist-Medium.woff2", "medium")]
        css = "".join(font_face(f, file, self.text[k]) for f, file, k in faces if self.text[k])
        css += (
            "text{font-feature-settings:'tnum'}"
            )
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">'
            '<title>%s</title><style>%s</style>'
            '<defs>'
            '<filter id="grain" x="0" y="0" width="100%%" height="100%%">'
            '<feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="1" stitchTiles="stitch"/>'
            '<feColorMatrix values="0 0 0 0 %s  0 0 0 0 %s  0 0 0 0 %s  %s 0 0 0 %s"/>'
            '</filter>'
            '</defs>'
            '<rect width="100%%" height="100%%" rx="16" fill="%s"/>'
            '<rect width="100%%" height="100%%" rx="16" filter="url(#grain)"/>'
            '%s</svg>'
            % (self.w, self.h, self.w, self.h, html.escape(self.title), html.escape(self.title), css,
               *p["grain"], p["ground"], "".join(self.body)))


# ---------------------------------------------------------------- data

GQL = """
query($login:String!){
  user(login:$login){
    login name id
    contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
    repositories(first:100, ownerAffiliations:OWNER, privacy:PUBLIC, isFork:false, orderBy:{field:PUSHED_AT,direction:DESC}){
      nodes{ name description pushedAt
        languages(first:10, orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}} }
    }
  }
}"""


def gh(url, token, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": "Bearer " + token,
                                          "Accept": "application/vnd.github+json",
                                          "User-Agent": "profile-build"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


GQL_COMMITS = """
query($login:String!, $id:ID!, $since:GitTimestamp!){
  user(login:$login){
    repositories(first:30, ownerAffiliations:OWNER, privacy:PUBLIC, isFork:false, orderBy:{field:PUSHED_AT,direction:DESC}){
      nodes{ name defaultBranchRef{ target{ ... on Commit{
        history(first:100, since:$since, author:{id:$id}){ nodes{ committedDate messageHeadline } } } } } }
    }
  }
}"""


def fetch(token):
    u = gh("https://api.github.com/graphql", token, {"query": GQL, "variables": {"login": LOGIN}})["data"]["user"]
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")
    c = gh("https://api.github.com/graphql", token, {"query": GQL_COMMITS,
           "variables": {"login": LOGIN, "id": u["id"], "since": since}})["data"]["user"]
    commits = []
    for r in c["repositories"]["nodes"]:
        ref = r["defaultBranchRef"]
        for n in ((ref or {}).get("target") or {}).get("history", {}).get("nodes", []):
            msg = n["messageHeadline"]
            if r["name"] == LOGIN:
                continue
            commits.append({"repo": r["name"], "message": msg, "date": n["committedDate"]})
    commits.sort(key=lambda x: x["date"], reverse=True)
    livery_changed = None
    try:
        livery_changed = gh("https://api.github.com/repos/%s/livery/commits?path=tokens&per_page=1" % LOGIN,
                            token)[0]["commit"]["committer"]["date"]
    except Exception:
        pass
    days = [d for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    repos, langs = [], {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
        if r["name"] == LOGIN or len(repos) >= 4:
            continue
        repos.append({"name": r["name"], "description": r["description"] or "", "pushed": r["pushedAt"]})
    return {"login": u["login"], "days": days, "repos": repos, "languages": langs,
            "commits": commits, "livery_changed": livery_changed,
            "now": dt.datetime.now(dt.timezone.utc).isoformat()}

# ---------------------------------------------------------------- pieces

TZ = os.environ.get("PROFILE_TZ", "America/Sao_Paulo")


def local(iso):
    from zoneinfo import ZoneInfo
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ZoneInfo(TZ))


def ago(iso, now):
    s = (now - dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))).total_seconds()
    for unit, n in (("d", 86400), ("h", 3600), ("min", 60)):
        if s >= n:
            return "%d %s ago" % (s // n, unit)
    return "just now"


def clip(text, n):
    text = text.rstrip(".").lower()
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def header(p, data, theme):
    now = dt.datetime.fromisoformat(data["now"].replace("Z", "+00:00"))
    s = Svg(W, 300, p, "zathi: always one more lap to go")
    s.t(48, 64, data["login"].upper(), "mono", 11, p["tertiary"], spacing=1.6)
    s.t(44, 168, data["login"], "light", 96, p["primary"], spacing=-3)
    s.t(48, 214, "always one more lap to go", "sans", 18, p["secondary"])
    if data.get("commits"):
        c = data["commits"][0]
        line = "last commit · %s · %s · %s" % (c["repo"], clip(c["message"], 48), ago(c["date"], now))
        s.add('<line x1="48" x2="%d" y1="244" y2="244" stroke="%s"/>' % (W - 48, p["subtle"]))
        s.t(48, 272, line, "sans", 13, p["tertiary"])
    return s.render()


CALIPER = "M -34.28 26.78 A 43.5 43.5 0 0 1 -34.28 -26.78 L -26.79 -20.93 A 34 34 0 0 0 -26.79 20.93 Z"


def mark(x, y, size, disc, caliper):
    """livery's mark, as drawn on board 01: a brake disc seen face on, bitten by a slim caliper."""
    k = size / 96
    bobbins = "".join('<circle cx="%.2f" cy="%.2f" r="2.8" fill="%s"/>' % (cx, cy, disc) for cx, cy in
                      ((0, -24), (20.78, -12), (20.78, 12), (0, 24), (-20.78, 12), (-20.78, -12)))
    return (
        '<g transform="translate(%.2f %.2f) scale(%.4f) translate(51.35 48)">'
        '<defs><mask id="lvd"><rect x="-50" y="-50" width="100" height="100" fill="#fff"/>'
        '<circle r="24" fill="none" stroke="#000" stroke-width="4.5"/><circle r="13" fill="#000"/></mask>'
        '<mask id="lvc" maskUnits="userSpaceOnUse" x="-50" y="-50" width="100" height="100">'
        '<rect x="-50" y="-50" width="100" height="100" fill="#fff"/>'
        '<path d="%s" fill="#000" stroke="#000" stroke-width="11.40" stroke-linejoin="round"/></mask></defs>'
        '<g mask="url(#lvc)"><circle r="40" fill="%s" mask="url(#lvd)"/>%s</g>'
        '<path d="%s" fill="%s" stroke="%s" stroke-width="6.40" stroke-linejoin="round"/></g>'
        % (x, y, k, CALIPER, disc, bobbins, CALIPER, caliper, caliper))


FLAGS = (("critical", "critical"), ("caution", "caution"), ("ok", "ok"), ("ask", "ask"), ("select", "select"))


def livery_strip(p, data, theme):
    now = dt.datetime.fromisoformat(data["now"].replace("Z", "+00:00"))
    s = Svg(W, 88, p, "built on livery")
    # "built on livery" followed by the mark; gap = the mark's radius, as on board 01
    s.t(48, 51, "built on", "sans", 15, p["secondary"])
    s.t(108, 52, "livery", "light", 26, p["primary"], spacing=-1)
    s.add(mark(168 + 12, 30, 26, p["primary"], p["caliper"]))
    s.t(222, 51, "v%s" % data.get("livery_version", "0.1"), "mono", 12, p["tertiary"])
    x = 276
    for key, label in FLAGS:
        s.add('<circle cx="%d" cy="45.5" r="4" fill="%s"/>' % (x, p[key]))
        s.t(x + 10, 50, label.upper(), "mono", 10, p["tertiary"], spacing=1.2)
        x += 20 + len(label) * 7.2 + 8
    if data.get("livery_changed"):
        s.t(W - 48, 50, "tokens changed " + ago(data["livery_changed"], now), "sans", 13, p["secondary"], "end")
    return s.render()


def streaks(days):
    longest = cur = 0
    for d in days:
        cur = cur + 1 if d["contributionCount"] else 0
        longest = max(longest, cur)
    current = 0
    for d in reversed(days):
        if d["contributionCount"]:
            current += 1
        elif current or d is days[-1]:
            if current:
                break
        else:
            break
    return longest, current


def level(n, top):
    if n == 0:
        return 0
    return min(4, 1 + int(3 * n / max(top, 1)))


def activity(p, data, theme):
    days = data["days"][-364:]
    total = sum(d["contributionCount"] for d in days)
    longest, current = streaks(days)
    top = sorted(d["contributionCount"] for d in days)[int(len(days) * 0.95)] or 1
    cell, gap = 11, 3
    weeks = (len(days) + 6) // 7
    gx, gy = 48, 116
    has_rhythm = bool(data.get("commits"))
    h = gy + 7 * (cell + gap) + 150 + (130 if has_rhythm else 0)
    s = Svg(W, h, p, "a year of contributions")
    s.t(48, 48, "ACTIVITY", "mono", 11, p["tertiary"], spacing=1.6)
    s.t(W - 48, 48, "updated " + local(data["now"]).strftime("%d %b, %H:%M").lower(), "mono", 11, p["tertiary"], "end")
    stats = [("%s" % format(total, ","), "contributions this year"),
             ("%d d" % longest, "longest streak"), ("%d d" % current, "current streak")]
    for i, (big, small) in enumerate(stats):
        x = 48 + i * 200
        s.t(x, 88, big, "light", 28, p["primary"])
        s.t(x + 2, 106, small, "sans", 12, p["tertiary"])
    start = dt.date.fromisoformat(days[0]["date"])
    offset = (start.weekday() + 1) % 7  # weeks start on sunday
    for i, d in enumerate(days):
        k = i + offset
        x, y = gx + (k // 7) * (cell + gap), gy + 16 + (k % 7) * (cell + gap)
        s.add('<rect x="%d" y="%d" width="%d" height="%d" rx="2.5" fill="%s"><title>%s · %d</title></rect>'
              % (x, y, cell, cell, p["ramp"][level(d["contributionCount"], top)], d["date"], d["contributionCount"]))
    # languages: one neutral bar, no colour without a signal
    langs = sorted(data["languages"].items(), key=lambda kv: -kv[1])
    tot = sum(v for _, v in langs) or 1
    parts = langs[:3] + ([("other", sum(v for _, v in langs[3:]))] if len(langs) > 3 else [])
    by = gy + 16 + 7 * (cell + gap) + 36
    s.t(48, by, "LANGUAGES", "mono", 11, p["tertiary"], spacing=1.6)
    shades = [p["ramp"][4], p["ramp"][3], p["ramp"][2], p["ramp"][1]]
    x, bw = 48.0, W - 96
    for i, (name, v) in enumerate(parts):
        w = bw * v / tot
        s.add('<rect x="%.1f" y="%d" width="%.1f" height="6" rx="1.5" fill="%s"/>' % (x, by + 14, max(w - 3, 1), shades[i]))
        x += w
    lx = 48
    for i, (name, v) in enumerate(parts):
        label = "%s %d%%" % (name.lower(), round(100 * v / tot))
        s.add('<rect x="%d" y="%d" width="8" height="8" rx="2" fill="%s"/>' % (lx, by + 36, shades[i]))
        s.t(lx + 14, by + 44, label, "sans", 12, p["secondary"])
        lx += 14 + len(label) * 7 + 28
    if has_rhythm:
        hours = [0] * 24
        for c in data["commits"]:
            hours[local(c["date"]).hour] += 1
        ry = by + 96
        s.t(48, ry, "RHYTHM", "mono", 11, p["tertiary"], spacing=1.6)
        peak = max(range(24), key=lambda i: hours[i])
        s.t(W - 48, ry, "most commits around %02d h, local time" % peak, "sans", 12, p["secondary"], "end")
        top_h, base = 44, ry + 64
        slot = (W - 96) / 24
        for i, n in enumerate(hours):
            hh = max(2, top_h * n / max(max(hours), 1))
            fill = p["ramp"][4] if i == peak else p["ramp"][2] if n else p["ramp"][1]
            s.add('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="1.5" fill="%s"><title>%02d h · %d</title></rect>'
                  % (48 + i * slot, base - hh, slot - 4, hh, fill, i, n))
        for i in (0, 6, 12, 18):
            s.t(48 + i * slot, base + 18, "%02d" % i, "mono", 10, p["tertiary"])
    return s.render()

# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample")
    a = ap.parse_args()
    tokens = load_tokens(os.environ.get("LIVERY_TOKENS", TOKENS_URL))
    if a.sample:
        data = json.load(open(a.sample))
    else:
        data = fetch(os.environ["GH_TOKEN"])
    data["livery_version"] = tokens.get("version", "0.1")
    os.makedirs(OUT, exist_ok=True)
    for theme in ("dark", "light"):
        p = palette(tokens, theme)
        for name, fn in (("header", header), ("livery", livery_strip), ("activity", activity)):
            with open(os.path.join(OUT, "%s-%s.svg" % (name, theme)), "w") as f:
                f.write(fn(p, data, theme))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from site_page import write_site
    write_site(data, tokens, os.path.join(ROOT, "site"), mark, local)
    print("built", len(os.listdir(OUT)), "images and the page")


if __name__ == "__main__":
    main()
