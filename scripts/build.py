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
    login name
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


def fetch(token):
    u = gh("https://api.github.com/graphql", token, {"query": GQL, "variables": {"login": LOGIN}})["data"]["user"]
    days = [d for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    repos, langs = [], {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
        if r["name"] == LOGIN or len(repos) >= 4:
            continue
        repos.append({"name": r["name"], "description": r["description"] or "", "pushed": r["pushedAt"]})
    return {"login": u["login"], "days": days, "repos": repos, "languages": langs,
            "now": dt.datetime.now(dt.timezone.utc).isoformat()}

# ---------------------------------------------------------------- pieces

def header(p, data, theme):
    s = Svg(W, 280, p, "zathi: always one more lap to go")
    s.t(48, 64, data["login"].upper(), "mono", 11, p["tertiary"], spacing=1.6)
    s.t(W - 48, 64, "BUILT ON LIVERY", "mono", 11, p["tertiary"], "end", 1.6)
    s.t(44, 168, data["login"], "light", 96, p["primary"], spacing=-3)
    s.t(48, 222, "always one more lap to go", "sans", 18, p["secondary"])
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
    h = gy + 7 * (cell + gap) + 150
    s = Svg(W, h, p, "a year of contributions")
    s.t(48, 48, "ACTIVITY", "mono", 11, p["tertiary"], spacing=1.6)
    now = dt.datetime.fromisoformat(data["now"].replace("Z", "+00:00"))
    s.t(W - 48, 48, "updated " + now.strftime("%d %b, %H:%M utc").lower(), "mono", 11, p["tertiary"], "end")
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
    os.makedirs(OUT, exist_ok=True)
    for theme in ("dark", "light"):
        p = palette(tokens, theme)
        for name, fn in (("header", header), ("activity", activity)):
            with open(os.path.join(OUT, "%s-%s.svg" % (name, theme)), "w") as f:
                f.write(fn(p, data, theme))
    print("built", len(os.listdir(OUT)), "images")


if __name__ == "__main__":
    main()
