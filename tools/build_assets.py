"""Generate the terminal-themed SVG assets for the Levi-crown profile README.

usage: python tools/build_assets.py assets   (also updates image links in README.md)
"""
import datetime as dt
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

# the portfolio's dark theme (src/index.css in levi-portfolio): storm slate, lamplight yellow, mist blue
BG, BAR, LINE = "#1f2227", "#2a2e35", "#474d57"
TXT, DIM, HI = "#d0d4da", "#a9b0ba", "#e3e5e8"
YEL, BLU = "#ff8073", "#6fc3d6"
W = 840
FONT = "'JetBrains Mono','Fira Code','Cascadia Mono',Consolas,'DejaVu Sans Mono',Menlo,monospace"

BASE_CSS = f"""
text{{font-family:{FONT};white-space:pre}}
.t{{fill:{TXT}}} .d{{fill:{DIM}}} .h{{fill:{HI}}} .b{{font-weight:700}}
.y{{fill:{YEL}}} .bl{{fill:{BLU}}}
.a{{opacity:0}}
@keyframes in{{to{{opacity:1}}}}
@keyframes vis{{0%,100%{{opacity:1}}}}
@media (prefers-reduced-motion:reduce){{
  *{{animation:none!important}} .a{{opacity:1!important}} .draw{{stroke-dashoffset:0!important}} .cv,.cur,.game,.ping{{display:none}}
}}
"""


def cw(fs):
    return fs * 0.6


def text(x, y, parts, fs=14, cls="", style=""):
    """parts: str or list of (string, class). textLength pins monospace width across fonts."""
    if isinstance(parts, str):
        parts = [(parts, "t")]
    full = "".join(p for p, _ in parts).rstrip()
    n = len(full)
    if n == 0:
        return ""
    spans = "".join(f'<tspan class="{c}">{escape(p)}</tspan>' for p, c in parts)
    st = f' style="{style}"' if style else ""
    return (f'<text x="{x}" y="{y}" font-size="{fs}" textLength="{n * cw(fs):.1f}" '
            f'lengthAdjust="spacing" xml:space="preserve" class="{cls}"{st}>{spans}</text>')


def appear(t, dur=0.15):
    return f"animation:in {dur}s linear {t:.2f}s forwards"


TITLE = "levi@kali: ~"
BAR_H = 34
TOP = BAR_H + 30  # baseline of the first prompt line


def frame(h, title=TITLE):
    """A terminal window: macOS-style traffic lights on the left, a terminal icon beside the centered title."""
    out = [f'<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="6" fill="{BG}" stroke="{LINE}"/>',
           f'<path d="M0.5 {BAR_H}V6.5a6 6 0 0 1 6-6h{W - 13}a6 6 0 0 1 6 6V{BAR_H}z" fill="{BAR}"/>',
           f'<line x1="0.5" y1="{BAR_H}" x2="{W - 0.5}" y2="{BAR_H}" stroke="{LINE}"/>']
    cy = BAR_H / 2
    # close / minimize / zoom in the standard macOS colors
    out += [f'<circle cx="{20 + i * 20}" cy="{cy}" r="6" fill="{c}"/>' for i, c in enumerate(["#ff5f57", "#febc2e", "#28c840"])]
    tl = len(title) * cw(12)
    tx = W / 2 - (tl + 26) / 2  # icon + gap + title, centered as one unit
    out.append(f'<g transform="translate({tx - 14.5:.1f} 0)"><rect x="14.5" y="10.5" width="18" height="14" rx="2.5" fill="none" stroke="{YEL}" stroke-width="1.3"/>'
               f'<path d="M18.5 14.5l3 2.5-3 2.5M23 20.5h5" fill="none" stroke="{YEL}" stroke-width="1.3" '
               f'stroke-linecap="round" stroke-linejoin="round"/></g>')
    out.append(text(tx + 26, 21.5, [(title, "d")], fs=12))
    return out


def svg(h, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" '
            f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
            f'<style>{BASE_CSS}</style>' + "".join(body) + "</svg>")


# the portfolio's prompt: lamplight user@host, mist blue path
PROMPT = [("levi@kali", "y b"), (":", "t"), ("~", "bl b"), ("$", "t")]
PROMPT_LEN = len("".join(p for p, _ in PROMPT)) + 1  # the space before the command


def prompt(x, y, t, cmd=None, type_start=None, type_dur=None, kid=""):
    """One prompt line. Optionally types `cmd` (list of parts) with a stepping cover + cursor."""
    out = [text(x, y, PROMPT, cls="a", style=appear(t, 0.01))]
    if cmd:
        cx = x + PROMPT_LEN * cw(14)
        n = len("".join(p for p, _ in cmd))
        dist = n * cw(14)
        out.append(text(cx, y, cmd))
        out.append(f"<style>@keyframes ty{kid}{{to{{transform:translateX({dist:.1f}px)}}}}</style>")
        mv = f"animation:ty{kid} {type_dur}s steps({n}) {type_start}s forwards"
        out.append(f'<rect class="cv" x="{cx - 1}" y="{y - 15}" width="{dist + 4:.1f}" height="20" fill="{BG}" style="{mv}"/>')
        out.append(f'<g style="{mv}"><rect class="cur" x="{cx}" y="{y - 12}" width="{cw(14):.1f}" height="16" '
                   f'fill="{TXT}" opacity="0" style="animation:vis {type_dur + 0.2}s linear {type_start}s"/></g>')
    return out


# official logo paths (Simple Icons, CC0; Android robot from its brand artwork), read from tools/logos
LOGOS = {p.stem: re.search(r' d="([^"]+)"', p.read_text(encoding="utf-8")).group(1)
         for p in (Path(__file__).parent / "logos").glob("*.svg")}


def mascot():
    """A shaded, 3D-looking Tux in a yellow beanie (GitHub mark) and tee (Windows logo) holding the Apple and Android logos, the Kali dragon glowing behind.
    Drawn in a 250 x 240 box. The logos are extruded (stacked offset copies); only the eyes move (Tux blinks)."""
    def radial(id_, stops, cx=".35", cy=".3", r=".75"):
        return (f'<radialGradient id="{id_}" cx="{cx}" cy="{cy}" r="{r}">'
                + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</radialGradient>")

    def linear(id_, stops, x2="1", y2="1"):
        return (f'<linearGradient id="{id_}" x2="{x2}" y2="{y2}">'
                + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>")

    defs = ("<defs>"
            + radial("mBody", [(0, "#3e444d"), (.45, "#16191d"), (1, "#000000")])
            + radial("mFace", [(0, "#ffffff"), (.65, "#e3e8ee"), (1, "#a9b2bc")], cx=".42", cy=".35")
            + radial("mEye", [(0, "#ffffff"), (.7, "#eef1f4"), (1, "#a7b0ba")], cx=".4", cy=".35")
            + radial("mGold", [(0, "#ffd889"), (.55, "#f2a51f"), (1, "#a86200")], cx=".4", cy=".3")
            + radial("mGlow", [(0, "#6b7480"), (.55, "#474d57"), (1, BG)], cx=".5", cy=".5", r=".5")
            + radial("mShirt", [(0, "#ffd0c9"), (.55, "#f0776a"), (1, "#7d2a22")], cx=".35", cy=".2", r=".9")
            + linear("mApple", [(0, "#ffffff"), (.5, "#d3d9e0"), (1, "#8d97a2")])
            + linear("mDroid", [(0, "#7cf5b4"), (.5, "#3ddc84"), (1, "#169a52")])
            + '<linearGradient id="mWin" gradientUnits="userSpaceOnUse" x1="107" y1="146" x2="143" y2="182"><stop offset="0" stop-color="#4cc2ff"/><stop offset="1" stop-color="#0067c0"/></linearGradient>'
            + '<radialGradient id="mShade" cx=".42" cy=".38" r=".62"><stop offset=".55" stop-color="#2b0d09" stop-opacity="0"/><stop offset="1" stop-color="#2b0d09" stop-opacity=".55"/></radialGradient>'
            + linear("mKali", [(0, "#e3e5e8"), (1, "#8a929d")])
            + '<filter id="mDrop" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="4" stdDeviation="3.5" flood-color="#000" flood-opacity=".55"/></filter>'
            + '<filter id="mBlur" x="-50%" y="-150%" width="200%" height="400%"><feGaussianBlur stdDeviation="5"/></filter>'
            + f'<path id="mA" transform="translate(12 126) scale(2.2)" d="{LOGOS["apple"]}"/>'
            + f'<path id="mD" transform="translate(176 122) scale(.48)" d="{LOGOS["android"]}"/>'
            + "</defs>")
    # only the eyes move
    css = ("@keyframes wink{0%,90%,100%{transform:scaleY(1)}94%{transform:scaleY(.1)}}"
           ".wink{transform-box:fill-box;transform-origin:center;animation:wink 4s infinite}")

    def extrude(ref, face, side, depth=4):
        # stacked copies, darkest at the back, give the flat logo a thickness; the face sits on top
        layers = "".join(f'<use href="#{ref}" transform="translate({i * .5:.1f} {i * .7:.1f})" fill="{side}"/>' for i in range(depth, 0, -1))
        return f'<g filter="url(#mDrop)">{layers}<use href="#{ref}" fill="url(#{face})"/></g>'

    backdrop = (f'<circle cx="125" cy="112" r="112" fill="url(#mGlow)" opacity=".55"/>'
                f'<path transform="translate(-4 -14) scale(10.8)" d="{LOGOS["kali"]}" fill="url(#mKali)" opacity=".95"/>')
    body = "url(#mBody)"
    shirt = "url(#mShirt)"

    # arms cradle the logos: each flipper leaves the shoulder from behind the torso (so the sleeve grows out of
    # the side seam), runs in front of the logo's base and its tip curls up the outer side, so the logo rests
    # in the crook of the arm. The right arm is the left mirrored.
    def mirror(d):
        return re.sub(r"(-?[\d.]+) (-?[\d.]+)", lambda m: f"{250 - float(m.group(1)):g} {m.group(2)}", d)

    arm_l = "M92 132C66 140 62 172 48 182C36 188 26 180 22 168"
    arm_ps = (arm_l, mirror(arm_l))
    arms = ('<g filter="url(#mDrop)" fill="none" stroke-linecap="round">'
            + "".join(f'<path d="{d}" stroke="{body}" stroke-width="15"/>'
                      # a soft rim light along the top of the flipper gives it volume
                      f'<path d="{d}" stroke="#fff" stroke-opacity=".1" stroke-width="4" transform="translate(0 -3)"/>'
                      # short sleeve: the first stretch of the same path in shirt colour, with a dark hem
                      f'<path d="{d}" pathLength="1" stroke-dasharray=".3 1" stroke="{shirt}" stroke-width="20" stroke-linecap="butt"/>'
                      f'<path d="{d}" pathLength="1" stroke-dasharray="0 .29 .012 1" stroke="#4f1812" stroke-width="20" stroke-linecap="butt"/>'
                      for d in arm_ps) + "</g>")
    tux = (f'<ellipse cx="125" cy="228" rx="74" ry="8" fill="#000" opacity=".5" filter="url(#mBlur)"/>'
           f'<g filter="url(#mDrop)">'
           f'<ellipse cx="125" cy="152" rx="53" ry="68" fill="{body}"/>'
           # the tee follows the body's curve (clipped to the torso); the head, drawn after it, sits in a ribbed
           # crew-neck collar whose lower arc shows below the chin, over a soft shadow the head casts on the tee
           f'<clipPath id="mTorso"><ellipse cx="125" cy="152" rx="53" ry="68"/></clipPath><g clip-path="url(#mTorso)">'
           f'<path d="M60 80H190V194Q125 212 60 194z" fill="{shirt}"/>'
           f'<path d="M90 120Q81 128 77 140M160 120Q169 128 173 140" fill="none" stroke="#4f1812" stroke-opacity=".4" stroke-width="1.5"/>'
           f'<ellipse cx="125" cy="131" rx="36" ry="9" fill="#2b0d09" opacity=".3" filter="url(#mBlur)"/>'
           f'<ellipse cx="125" cy="94" rx="41" ry="38" fill="none" stroke="#e36d60" stroke-width="7"/>'
           f'<ellipse cx="125" cy="94" rx="44.5" ry="41.5" fill="none" stroke="#7d2a22" stroke-opacity=".45" stroke-width="1"/>'
           f'<path d="M66 193Q125 210 184 193" fill="none" stroke="#4f1812" stroke-width="2.5"/>'
           f'<path d="M80 130c-4 20-4 44 2 62M170 130c4 20 4 44-2 62" fill="none" stroke="#000" stroke-opacity=".25" stroke-width="3"/></g>'
           # the print takes the tee's light: slightly translucent, then the same edge shading laid over tee and print
           + '<g opacity=".9">' + "".join(f'<rect x="{107 + dx}" y="{146 + dy}" width="17" height="17" rx="1" fill="url(#mWin)"/>' for dx in (0, 19) for dy in (0, 19)) + "</g>"
           + '<ellipse cx="125" cy="152" rx="53" ry="68" fill="url(#mShade)" clip-path="url(#mTorso)"/>'
           + f'<ellipse cx="125" cy="92" rx="38" ry="36" fill="{body}"/>'
           f'<path d="M100 98c0-16 10-25 25-25s25 9 25 25c0 13-11 21-25 21s-25-8-25-21z" fill="url(#mFace)"/>'
           f'<g class="wink"><ellipse cx="115" cy="92" rx="7" ry="9" fill="url(#mEye)"/><ellipse cx="135" cy="92" rx="7" ry="9" fill="url(#mEye)"/>'
           f'<ellipse cx="116.5" cy="94" rx="3.4" ry="4.4" fill="#111"/><ellipse cx="133.5" cy="94" rx="3.4" ry="4.4" fill="#111"/>'
           f'<circle cx="117.6" cy="92.4" r="1.2" fill="#fff"/><circle cx="134.6" cy="92.4" r="1.2" fill="#fff"/></g>'
           f'<path d="M108 106c9-7 25-7 34 0-4 9-12 13-17 13s-13-4-17-13z" fill="url(#mGold)"/>'
           f'<path d="M111 107c8 3 20 3 28 0" fill="none" stroke="#8a5200" stroke-width="1.2"/>'
           f'<ellipse cx="102" cy="216" rx="24" ry="10" fill="url(#mGold)"/><ellipse cx="148" cy="216" rx="24" ry="10" fill="url(#mGold)"/>'
           # knit beanie in the tee's yellow: a domed crown over the head, a ribbed fold-up cuff across the brow
           # with the GitHub mark on its front. Clipped to the head plus a dome above it, so it hugs the head and
           # nothing sticks out past its sides
           f'<clipPath id="mHat"><ellipse cx="125" cy="92" rx="38.5" ry="36.5"/><ellipse cx="125" cy="72" rx="31" ry="33"/></clipPath>'
           f'<g clip-path="url(#mHat)"><path d="M80 86V30H170V86Z" fill="{shirt}"/>'
           f'<path d="M106 44Q104 60 104 72M125 40V72M144 44Q146 60 146 72" fill="none" stroke="#4f1812" stroke-opacity=".3" stroke-width="1.5"/>'
           f'<clipPath id="mCuff"><path d="M83 69Q125 58 167 69L168 86Q125 75 82 86Z"/></clipPath>'
           f'<g clip-path="url(#mCuff)"><rect x="80" y="55" width="90" height="35" fill="#cf5c50"/>'
           + "".join(f'<path d="M{x} 55V90" stroke="#4f1812" stroke-opacity=".35" stroke-width="1.2"/>' for x in range(86, 168, 5))
           + f'<rect x="80" y="55" width="90" height="35" fill="url(#mShirt)" opacity=".35"/></g>'
           f'<path d="M83 69Q125 58 167 69" fill="none" stroke="#4f1812" stroke-opacity=".5" stroke-width="1"/></g>'
           f'<path transform="translate(118.2 66.8) scale(.57)" d="{LOGOS["github"]}" fill="{BG}"/>'
           f'</g>')
    logos = extrude("mA", "mApple", "#6b7480") + extrude("mD", "mDroid", "#0f7a3f")
    return f"<style>{css}</style>{defs}{backdrop}{logos}{arms}{tux}"


# ---------------------------------------------------------------- neofetch
def neofetch():
    rows = [
        ("Role", "AI-assisted full-stack developer"),
        ("OS", "Linux, Windows"),
        ("Security", "Burp Suite, Metasploit, Nmap, Wireshark"),
        ("AI", "Claude Code, Gemini, Codex, Cursor"),
        ("Certs", "Cisco Ethical Hacker, Endpoint Security"),
        ("Level", "always learning"),
    ]
    lh = 30  # line height, roomy enough for the mascot beside the rows
    y0 = TOP + 34 + 44  # output starts under the prompt; header and rule take two lines
    h = y0 + len(rows) * lh + 40
    b = frame(h)
    b += prompt(24, TOP, 0.1, [("neofetch", "y")], 0.3, 0.5, "n")
    # centered on the output block, from the user@host line down to the color bar
    ay = y0 + (len(rows) * lh - 48) / 2 - 120
    b.append(f'<g class="a" transform="translate(22 {ay:.1f})" style="{appear(0.95, 0.3)}">{mascot()}</g>')
    ix, vx = 300, 300 + 12 * cw(14)
    st = appear(0.95, 0.01)
    b.append(text(ix, y0 - 44, [("levi", "bl b"), ("@", "t"), ("kali", "bl b")], cls="a", style=st))
    b.append(text(ix, y0 - 24, [("-" * 9, "d")], cls="a", style=st))
    for i, (k, v) in enumerate(rows):
        y = y0 + i * lh
        st = appear(1.0 + i * 0.05, 0.01)
        b.append(text(ix, y, [(k + ":", "bl b")], cls="a", style=st))
        b.append(text(vx, y, v, cls="a", style=st))
    ansi = ["#474d57", "#66707c", "#8a929d", "#a9b0ba", BLU, HI, "#e6b566", YEL]
    for i, c in enumerate(ansi):
        b.append(f'<rect class="a" x="{ix + i * 30}" y="{y0 + len(rows) * lh - 6}" width="30" height="16" fill="{c}" style="{appear(1.0 + len(rows) * 0.05, 0.01)}"/>')
    return svg(h, b, "neofetch: " + ". ".join(f"{k} {v}" for k, v in rows) + ".")


# ---------------------------------------------------------------- stats
USER = "Levi-crown"
PORTFOLIO = "https://chrisbenedict.vercel.app"
# the portfolio's heatmap: 30, 55, 78 and 100% lamplight over the card
LEVELS = {"NONE": "#32373f", "FIRST_QUARTILE": "#6a4145", "SECOND_QUARTILE": "#9c5550", "THIRD_QUARTILE": "#cd6a61", "FOURTH_QUARTILE": YEL}
# language palette tuned to the storm-slate theme and neofetch ANSI strip (10 distinct muted tones)
LANG_COLORS = [
    YEL, BLU, "#e6b566", "#83c59e", "#b39ad9",
    "#e588a8", "#6db5a8", "#df9b6c", "#88a8dc", "#b6c478",
]
LANG_CACHE = Path(__file__).parent / "languages_cache.json"
# Phosphor "fill" icons (MIT), the same ones the portfolio uses, on a 256 x 256 grid
ICONS = {
    "commit": "M256,128a8,8,0,0,1-8,8H183.42a56,56,0,0,1-110.84,0H8a8,8,0,0,1,0-16H72.58a56,56,0,0,1,110.84,0H248A8,8,0,0,1,256,128Z",
    "book": "M208,24H72A32,32,0,0,0,40,56V224a8,8,0,0,0,8,8H192a8,8,0,0,0,0-16H56a16,16,0,0,1,16-16H208a8,8,0,0,0,8-8V32A8,8,0,0,0,208,24Zm-24,96-25.61-19.2a4,4,0,0,0-4.8,0L128,120V40h56Z",
    "lock": "M208,80H176V56a48,48,0,0,0-96,0V80H48A16,16,0,0,0,32,96V208a16,16,0,0,0,16,16H208a16,16,0,0,0,16-16V96A16,16,0,0,0,208,80ZM96,56a32,32,0,0,1,64,0V80H96Z",
    "star": "M234.29,114.85l-45,38.83L203,211.75a16.4,16.4,0,0,1-24.5,17.82L128,198.49,77.47,229.57A16.4,16.4,0,0,1,53,211.75l13.76-58.07-45-38.83A16.46,16.46,0,0,1,31.08,86l59-4.76,22.76-55.08a16.36,16.36,0,0,1,30.27,0l22.75,55.08,59,4.76a16.46,16.46,0,0,1,9.37,28.86Z",
    "users": "M164.47,195.63a8,8,0,0,1-6.7,12.37H10.23a8,8,0,0,1-6.7-12.37,95.83,95.83,0,0,1,47.22-37.71,60,60,0,1,1,66.5,0A95.83,95.83,0,0,1,164.47,195.63Zm87.91-.15a95.87,95.87,0,0,0-47.13-37.56A60,60,0,0,0,144.7,54.59a4,4,0,0,0-1.33,6A75.83,75.83,0,0,1,147,150.53a4,4,0,0,0,1.07,5.53,112.32,112.32,0,0,1,29.85,30.83,23.92,23.92,0,0,1,3.65,16.47,4,4,0,0,0,3.95,4.64h60.3a8,8,0,0,0,7.73-5.93A8.22,8.22,0,0,0,252.38,195.48Z",
}


def graphql(query):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        try:
            token = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
        except OSError:
            pass
    if not token:
        return None
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": query}).encode(),
                                 {"Authorization": f"bearer {token}", "User-Agent": USER})
    return json.load(urllib.request.urlopen(req))["data"]["user"]


def private_repos():
    """The count the portfolio already publishes. None hides the tile, as the portfolio does."""
    try:
        req = urllib.request.Request(f"{PORTFOLIO}/api/github", headers={"User-Agent": USER})
        n = json.load(urllib.request.urlopen(req, timeout=15))["privateRepos"]
        return n if isinstance(n, int) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def pac_route(weeks):
    """Cells (week, weekday) the chomper visits: it cruises the middle row and turns off only to eat."""
    mid, row, route = 3, 3, []

    def walk(c, target):
        nonlocal row
        while row != target:
            row += 1 if target > row else -1
            route.append((c, row))

    for c, week in enumerate(weeks):
        route.append((c, row))
        food = [r for r, d in week.items() if d["contributionCount"]]
        if food:
            for target in sorted((min(food), max(food)), key=lambda r: abs(row - r)):
                walk(c, target)
        walk(c, mid)
    return route


def top_languages(repos, limit=10):
    """Per-repo normalized language shares across non-fork repos, top `limit` rounded to sum to 100%."""
    weights, repo_count = {}, 0
    for r in repos:
        lang = r.get("languages") or {}
        size = lang.get("totalSize") or 0
        if not size:
            continue
        repo_count += 1
        for edge in lang.get("edges") or []:
            name = edge["node"]["name"]
            weights[name] = weights.get(name, 0.0) + edge["size"] / size
    if not weights:
        return [], 0
    top = sorted(weights.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    total = sum(v for _, v in top)
    exact = [(name, val / total * 100.0) for name, val in top]
    floors = [int(p) for _, p in exact]
    rem = 100 - sum(floors)
    for idx in sorted(range(len(exact)), key=lambda i: exact[i][1] - floors[i], reverse=True)[:rem]:
        floors[idx] += 1
    return [(name, val / total, pct) for (name, val), pct in zip(top, floors)], repo_count


def load_or_save_languages(own_all, has_private):
    """Use live all-repo languages when private repos are visible; fall back to aggregate cache under public-only CI tokens."""
    if has_private:
        langs, repo_count = top_languages(own_all, limit=10)
        if langs:
            payload = {"repos": repo_count, "languages": [[n, round(f, 6), p] for n, f, p in langs]}
            LANG_CACHE.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return langs, repo_count
    if LANG_CACHE.exists():
        try:
            data = json.loads(LANG_CACHE.read_text(encoding="utf-8"))
            langs = [(n, float(f), int(p)) for n, f, p in data["languages"]]
            return langs, int(data["repos"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return top_languages(own_all, limit=10)


def stats():
    """The portfolio's GitHub stats section, drawn inside the terminal window."""
    user = graphql(f'{{user(login:"{USER}"){{followers{{totalCount}} '
                   'contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}} '
                   'publicCount:repositories(ownerAffiliations:OWNER,privacy:PUBLIC){totalCount} '
                   'privateCount:repositories(ownerAffiliations:OWNER,privacy:PRIVATE){totalCount} '
                   'repositories(ownerAffiliations:OWNER,first:100,orderBy:{field:PUSHED_AT,direction:DESC})'
                   '{nodes{name isPrivate isFork stargazerCount pushedAt '
                   'languages(first:10,orderBy:{field:SIZE,direction:DESC}){totalSize edges{size node{name}}}}}}}')
    if user is None:
        return None
    cal = user["contributionsCollection"]["contributionCalendar"]
    total, followers = cal["totalContributions"], user["followers"]["totalCount"]
    all_nodes = user["repositories"]["nodes"]
    own_all = [r for r in all_nodes if not r["isFork"]]
    own_public = [r for r in own_all if not r["isPrivate"]]
    public_count = user["publicCount"]["totalCount"]
    has_private = any(r["isPrivate"] for r in all_nodes)
    private = user["privateCount"]["totalCount"] if has_private else private_repos()
    stars = sum(r["stargazerCount"] for r in own_public)
    recent = [r for r in own_public if r["name"] != USER][:5]  # the profile README repo is not a project
    langs, lang_repos = load_or_save_languages(own_all, has_private)
    # the first week can start mid-week; key days by weekday, Sunday first
    weeks = [{(dt.date.fromisoformat(d["date"]).weekday() + 1) % 7: d for d in w["contributionDays"]} for w in cal["weeks"]]
    days = [d for w in weeks for d in w.values()]
    counts = [d["contributionCount"] for d in days]
    best = max(days, key=lambda d: d["contributionCount"])
    longest = run = 0
    for n in counts:
        run = run + 1 if n else 0
        longest = max(longest, run)
    # today doesn't break the streak until it's over
    current = 0
    for n in reversed(counts if counts[-1] else counts[:-1]):
        if not n:
            break
        current += 1
    active = sum(1 for n in counts if n)

    def day(iso):
        d = dt.date.fromisoformat(iso[:10])
        return f"{d:%b} {d.day}, {d.year}"

    def plural(n, word):
        return f"{n:,} {word}{'' if n == 1 else 's'}"

    ty, th = TOP + 20, 62  # tiles
    cy, ch = ty + th + 12, 218  # cards
    rw = 184  # "recently pushed" card
    lw = W - 48 - 12 - rw
    lang_rows = math.ceil(len(langs) / 5) if langs else 0
    ly, lh = cy + ch + 12, (62 + lang_rows * 22) if langs else 0  # languages card
    h = (ly + lh if langs else cy + ch) + 24
    b = frame(h)
    b += prompt(24, TOP, 0.1, [("gh", "y"), (f" stats {USER}", "t")], 0.3, 0.6, "g")

    def card(x, y, w, hh, t, body):
        """A rounded card in the title bar's color."""
        b.append(f'<g class="a" style="{appear(t, 0.35)}">'
                 f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{hh}" rx="12" fill="{BAR}" stroke="{LINE}"/>'
                 f'{"".join(body)}</g>')

    def icon(name, x, y, size, color=YEL):
        return f'<path transform="translate({x:.1f} {y:.1f}) scale({size / 256:.4f})" d="{ICONS[name]}" fill="{color}"/>'

    # ---- number tiles
    tiles = [("commit", "contributions", total), ("book", "public repos", public_count), ("lock", "private repos", private),
             ("star", "stars", stars), ("users", "followers", followers)]
    tiles = [t for t in tiles if t[2] is not None]
    tw = (W - 48 - 10 * (len(tiles) - 1)) / len(tiles)
    for i, (ic, label, value) in enumerate(tiles):
        x = 24 + i * (tw + 10)
        card(x, ty, tw, th, 0.9 + i * 0.08, [
            f'<rect x="{x + 12:.1f}" y="{ty + 14}" width="34" height="34" rx="8" fill="{BG}" stroke="{LINE}"/>',
            icon(ic, x + 20, ty + 22, 18),
            text(round(x + 56, 1), ty + 30, [(f"{value:,}", "h b")], fs=18),
            text(round(x + 56, 1), ty + 47, [(label, "d")], fs=11)])

    # ---- contribution graph
    gap = 2.5
    x0, top = 40, cy + 62
    step = (lw - 32 + gap) / len(weeks)
    cell = step - gap

    def square(x, y, size, fill, extra=""):
        return f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="2" fill="{fill}"{extra}/>'

    body = [text(x0, cy + 24, [("contribution graph", "d")], fs=12)]
    lx = 24 + lw - 16 - 4 * cw(11) - 5 * 13 - 4
    body.append(text(round(lx - 5 * cw(11), 1), cy + 24, [("less", "d")], fs=11))
    body += [square(lx + i * 13, cy + 15, 10, c) for i, c in enumerate(LEVELS.values())]
    body.append(text(round(lx + 5 * 13 + 4, 1), cy + 24, [("more", "d")], fs=11))
    shown = None
    for wi, w in enumerate(weeks):
        first = next((d["date"] for d in w.values() if int(d["date"][8:]) <= 7), None)
        if first and first[:7] != shown and wi < len(weeks) - 1:
            shown = first[:7]
            body.append(text(round(x0 + wi * step, 1), cy + 52, [(f"{dt.date.fromisoformat(first):%b}", "d")], fs=10))

    # the chomper enters from the left, eats its way across and leaves on the right; then the board refills
    route = pac_route(weeks)
    pts = [(x0 + c * step + cell / 2, top + r * step + cell / 2) for c, r in route]
    pts = [(x0 - 2 * step, pts[0][1]), *pts, (x0 + (len(weeks) + 1) * step, pts[-1][1])]
    dist = [0.0]
    for p, q in zip(pts, pts[1:]):
        dist.append(dist[-1] + math.dist(p, q))
    loop, start = dist[-1] / step / 10, 2.4  # 10 cells per second
    eaten = {}
    for i, pos in enumerate(route):
        eaten.setdefault(pos, dist[i + 1] / dist[-1] * 100)
    css, food = [], []
    for wi, w in enumerate(weeks):
        for r, d in w.items():
            x, y = x0 + wi * step, top + r * step
            body.append(square(x, y, cell, LEVELS["NONE"]))
            if d["contributionCount"]:
                css.append(f"@keyframes e{len(css)}{{{eaten[wi, r]:.2f}%,100%{{opacity:0}}}}")
                food.append(square(x, y, cell, LEVELS[d["contributionLevel"]],
                                   f' style="animation:e{len(css) - 1} {loop:.2f}s step-end {start}s infinite"'))
    path = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    css.append(f'@keyframes crawl{{from{{offset-distance:0%}}to{{offset-distance:100%}}}}'
               f'.pac{{offset-path:path("{path}");offset-rotate:auto;animation:crawl {loop:.2f}s linear {start}s infinite both}}')
    mouth_open, mouth_shut = "M0 0L8.2 -5.7A10 10 0 1 0 8.2 5.7Z", "M0 0L10 -.4A10 10 0 1 0 10 .4Z"
    body += food
    body.append(f'<style>{"".join(css)}</style><clipPath id="board"><rect x="25" y="{top - 8}" width="{lw - 2}" height="{7 * step + 12:.1f}"/></clipPath>'
                f'<g class="game" clip-path="url(#board)"><g class="pac"><g transform="scale({cell * .08:.3f})">'
                f'<path d="{mouth_open}" fill="{YEL}"><animate attributeName="d" values="{mouth_open};{mouth_shut};{mouth_open}" dur="0.28s" repeatCount="indefinite"/></path>'
                f'<circle cx="1.2" cy="-5.4" r="1.5" fill="{BG}"/></g></g></g>')

    # ---- summary row under the graph
    sy = round(top + 7 * step + 18)
    body.append(f'<path d="M{x0} {sy}H{24 + lw - 16}" stroke="{LINE}"/>')
    summary = [("best day", f"{best['contributionCount']:,}", day(best["date"])), ("longest streak", f"{longest}d", "in a row"),
               ("current streak", f"{current}d", "still going" if current else "start again"), ("active days", f"{active}", f"of {len(days)}")]
    for i, (label, value, note) in enumerate(summary):
        x = round(x0 + i * (lw - 32) / 4, 1)
        body.append(text(x, sy + 22, [(label, "d")], fs=10))
        body.append(text(x, sy + 43, [(value, "h b")], fs=16))
        body.append(text(round(x + len(value) * cw(16) + 6, 1), sy + 43, [(note, "d")], fs=10))
    card(24, cy, lw, ch, 1.35, body)

    # ---- recently pushed
    rx = 24 + lw + 12
    body = [text(rx + 16, cy + 24, [("recently pushed", "d")], fs=12)]
    for i, r in enumerate(recent):
        y, num = cy + 51 + i * 35, f"{r['stargazerCount']:,}"
        sx = rx + rw - 16 - len(num) * cw(11)
        room = int((sx - 20 - rx - 16) / cw(11))
        name = r["name"] if len(r["name"]) <= room else r["name"][:room - 1] + "…"
        body += [text(rx + 16, y, [(name, "t")], fs=11), text(rx + 16, y + 13, [(day(r["pushedAt"]), "d")], fs=10),
                 icon("star", sx - 15, y - 3, 11), text(round(sx, 1), y + 6, [(num, "d")], fs=11)]
    card(rx, cy, rw, ch, 1.5, body)

    # ---- top languages (wrapped-style breakdown bar across public + private repos)
    if langs:
        bar_x, bar_y, bar_w, bar_h = 40, ly + 36, W - 80, 10
        top_name = langs[0][0]
        hdr_note = f" · {plural(lang_repos, 'repo')}"
        body = [
            text(bar_x, ly + 24, [("languages", "d")], fs=12),
            text(round(bar_x + len("languages") * cw(12), 1), ly + 24, [(hdr_note, "d")], fs=10),
            text(round(bar_x + bar_w - len(top_name) * cw(12), 1), ly + 24, [(top_name, "y b")], fs=12),
            f'<style>@keyframes lbar{{to{{transform:translateX({bar_w}px)}}}}</style>',
            f'<clipPath id="langbar"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/></clipPath>',
        ]
        gap = 2.0
        avail = bar_w - gap * (len(langs) - 1)
        segs, cur_x = [], float(bar_x)
        for i, (name, frac, pct) in enumerate(langs):
            color = LANG_COLORS[i % len(LANG_COLORS)]
            seg_w = (bar_x + bar_w - cur_x) if i == len(langs) - 1 else max(4.0, avail * frac)
            segs.append(f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{color}"/>')
            cur_x += seg_w + gap
        segs.append(f'<rect class="cv" x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="{BAR}" '
                    f'style="animation:lbar 0.7s ease-out 1.75s forwards"/>')
        body.append(f'<g clip-path="url(#langbar)">{"".join(segs)}</g>')

        # 5-column grid legend below the bar (1 row for <=5, 2 rows for 6..10)
        cols = 5
        col_w = bar_w / cols
        for i, (name, _frac, pct) in enumerate(langs):
            color = LANG_COLORS[i % len(LANG_COLORS)]
            row, col = divmod(i, cols)
            lx = bar_x + col * col_w
            ly_txt = ly + 67 + row * 22
            body.append(f'<rect x="{lx:.1f}" y="{ly_txt - 8}" width="8" height="8" rx="2" fill="{color}"/>')
            body.append(text(round(lx + 13, 1), ly_txt, [(name, "t"), (f" {pct}%", "d")], fs=11))
        card(24, ly, W - 48, lh, 1.65, body)

    hidden = "" if private is None else f"{plural(private, 'private repo')}, "
    lang_label = (" Top languages: " + ", ".join(f"{name} {pct}%" for name, _, pct in langs) + ".") if langs else ""
    return svg(h, b, f"GitHub stats. {plural(total, 'contribution')} in the last year. {plural(public_count, 'public repo')}, {hidden}"
                     f"{plural(stars, 'star')}, {plural(followers, 'follower')}. Best day {best['contributionCount']:,} on {day(best['date'])}, "
                     f"longest streak {plural(longest, 'day')}, current streak {plural(current, 'day')}, {active} active days. "
                     "Recently pushed: " + ", ".join(r["name"] for r in recent) + "." + lang_label)


README = Path(__file__).parent.parent / "README.md"
readme = README.read_text(encoding="utf-8")
for name, fn in [("neofetch", neofetch), ("stats", stats)]:
    content = fn()
    if content is None:
        print("skipped", name, "(no GitHub token)")
        continue
    # GitHub's /raw/ redirect drops query strings and raw files are cached for 5 min,
    # so the content hash goes in the filename to give every version a fresh URL
    ver = hashlib.sha1(content.encode()).hexdigest()[:8]
    for old in OUT.glob(f"{name}*.svg"):
        old.unlink()
    (OUT / f"{name}-{ver}.svg").write_text(content, encoding="utf-8")
    readme = re.sub(rf"\./assets/{name}(-\w+)?\.svg(\?v=\w+)?", f"./assets/{name}-{ver}.svg", readme)
    # the README alt text repeats the panel's own label, so the two never drift apart
    label = re.search(r'aria-label="([^"]*)"', content).group(1)
    readme = re.sub(rf'(<img src="\./assets/{name}-{ver}\.svg"[^>]*? alt=")[^"]*"', lambda m: m.group(1) + label + '"', readme)
    print("wrote", name, ver)
README.write_text(readme, encoding="utf-8", newline="\n")
