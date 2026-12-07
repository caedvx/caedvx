"""Builds the profile art in assets/ and README.md.

Needs fonttools + uharfbuzz, Unbounded and Geist installed in ~/.local/share/fonts,
and the caedvx.github.io checkout next to this repo's parent (for the mark paths).
"""
import io
import math
import random
import re
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "tools/icons"
OUT = ROOT / "assets"
SITE = Path(sys.argv[1] if len(sys.argv) > 1 else
            "/home/caedvx/Projects/Coding/CAEDVX/caedvx.github.io/index.html").read_text()
ORBIT = re.search(r'class="mark-orbit"[^>]*d="([^"]+)"', SITE).group(1)
STAR = re.search(r'class="mark-star"[^>]*d="([^"]+)"', SITE).group(1)
FONTS = Path.home() / ".local/share/fonts"


class Face:
    def __init__(self, path, wght=None):
        tt = TTFont(path)
        if wght is not None:
            tt = instancer.instantiateVariableFont(tt, {"wght": wght})
        buf = io.BytesIO()
        tt.save(buf)
        self.tt = TTFont(io.BytesIO(buf.getvalue()))
        self.hbfont = hb.Font(hb.Face(buf.getvalue()))
        self.upem = self.tt["head"].unitsPerEm
        self.glyphs = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()

    def shape(self, text):
        b = hb.Buffer()
        b.add_str(text)
        b.guess_segment_properties()
        hb.shape(self.hbfont, b, {"kern": True, "liga": True})
        return b.glyph_infos, b.glyph_positions

    def width(self, text, size, track=0):
        _, pos = self.shape(text)
        return sum(p.x_advance for p in pos) * size / self.upem + track * (len(pos) - 1)

    def path(self, text, size, x, y, track=0):
        infos, pos = self.shape(text)
        s = size / self.upem
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}")
        cx = x
        for info, p in zip(infos, pos):
            t = TransformPen(pen, (s, 0, 0, -s, cx + p.x_offset * s, y - p.y_offset * s))
            self.glyphs[self.order[info.codepoint]].draw(t)
            cx += p.x_advance * s + track
        return pen.getCommands()


DISPLAY = Face(FONTS / "unbounded/Unbounded[wght].ttf", 600)
BODY = Face(FONTS / "geist/Geist-Regular.ttf")
MEDIUM = Face(FONTS / "geist/Geist-Medium.ttf")

THEMES = {
    "dark": dict(
        ground="#000", card="#121212", pool="#ffffff", pool_a=(.075, .02), border="#262626", edge=.3,
        ink="#f2f2f0", soft="#a8a8a4", url="#bdbdb8", tag="#1b1b1b", tag_line="#303030", tag_ink="#d8d8d4",
        motif="#ffffff", motif_k=1.0, star="#f2f2f0", star_k=1.0, glow=.16, wm=("#ffffff", "#bdbdb9"),
        tag_soft="#a8a8a4", live="#6ee7b7", chip="#111111", chip_ink="#e6e6e3",
    ),
    "light": dict(
        ground="#f8f8f6", card="#f7f7f5", pool="#ffffff", pool_a=(.9, .3), border="#dcdcd7", edge=0,
        ink="#111111", soft="#4d4d49", url="#4d4d49", tag="#ececE8", tag_line="#d4d4cf", tag_ink="#2a2a28",
        motif="#000000", motif_k=.75, star="#1a1a1a", star_k=.45, glow=.06, wm=("#111111", "#3d3d3a"),
        tag_soft="#4d4d49", live="#059669", chip="#f6f6f4", chip_ink="#1a1a1a",
    ),
}


def wrap(face, text, size, width):
    lines, cur = [], ""
    for w in text.split():
        t = f"{cur} {w}".strip()
        if face.width(t, size) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + [cur]


def svg(w, h, body, style=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            f'<style>{style}@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}</style>{body}</svg>')


def slab(T, w, h, r, uid, light=(0.18, 0.0)):
    lx, ly = light
    a0, a1 = T["pool_a"]
    edge = (f'<linearGradient id="{uid}e" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset="{lx}" stop-color="#fff" stop-opacity="{T["edge"]}"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    return f'''<defs>
<radialGradient id="{uid}l" cx="{lx}" cy="{ly}" r="1.1" gradientTransform="translate({lx} {ly}) scale(1 {w / h * 0.55:.2f}) translate({-lx} {-ly})">
<stop offset="0" stop-color="{T["pool"]}" stop-opacity="{a0}"/><stop offset=".45" stop-color="{T["pool"]}" stop-opacity="{a1}"/><stop offset="1" stop-color="{T["pool"]}" stop-opacity="0"/></radialGradient>
{edge}<clipPath id="{uid}c"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>
</defs>
<rect width="{w}" height="{h}" rx="{r}" fill="{T["card"]}"/>
<rect width="{w}" height="{h}" rx="{r}" fill="url(#{uid}l)"/>'''


def slab_edge(T, w, h, r, uid):
    out = f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r - .5}" fill="none" stroke="{T["border"]}"/>'
    if T["edge"]:
        out += f'<path d="M{r} .5H{w - r}" stroke="url(#{uid}e)"/>'
    return out


def banner(T):
    W, H = 1200, 360
    random.seed(27)
    stars = []
    for _ in range(170):
        x, y = random.uniform(0, W), random.uniform(0, H)
        if 330 < x < 1110 and 120 < y < 250:
            continue
        r = random.choice([0.55] * 6 + [0.85] * 3 + [1.3])
        o = round(random.uniform(0.12, 0.6) * T["star_k"], 2)
        cls = (f' class="t" style="animation-delay:-{random.uniform(0, 6):.1f}s;animation-duration:{random.uniform(3, 7):.1f}s"'
               if random.random() < 0.35 else "")
        stars.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" opacity="{o}"{cls}/>')

    # Satellite on its own orbit around the mark, drawn under the mark so it passes behind the star.
    cx, cy, a, b, rot = 100, 102, 132, 50, -14.2
    ell = f"M{cx - a},{cy} a{a},{b} 0 1,1 {2 * a},0 a{a},{b} 0 1,1 {-2 * a},0"
    trail = []
    n, period = 14, 9.0
    for i in range(n):
        f = 1 - i / n
        trail.append(f'<circle r="{3.4 * f + 0.5:.2f}" fill="{T["ink"]}" opacity="{(f ** 1.6) * (1 if i == 0 else .55):.2f}">'
                     f'<animateMotion dur="{period}s" repeatCount="indefinite" begin="{-i * 0.045 - 3:.3f}s" path="{ell}"/></circle>')
    sat = (f'<g transform="rotate({rot} {cx} {cy})"><ellipse cx="{cx}" cy="{cy}" rx="{a}" ry="{b}" fill="none" '
           f'stroke="{T["motif"]}" stroke-opacity="{.09 * T["motif_k"] + (.03 if T is THEMES["light"] else 0):.3f}"/>{"".join(trail)}</g>')

    word = DISPLAY.path("CAEDVX", 92, 404, 196, track=6)
    tag = BODY.path("Software from the product down to the physics.", 25, 408, 244)
    w0, w1 = T["wm"]
    body = f'''<defs>
<radialGradient id="p1" cx="214" cy="180" r="230" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{T["motif"]}" stop-opacity="{T["glow"]}"/><stop offset=".5" stop-color="{T["motif"]}" stop-opacity="{T["glow"] / 4:.3f}"/><stop offset="1" stop-color="{T["motif"]}" stop-opacity="0"/></radialGradient>
<radialGradient id="p2" cx="980" cy="40" r="520" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{"#d9dde6" if T is THEMES["dark"] else "#ffffff"}" stop-opacity="{.07 if T is THEMES["dark"] else .9}"/><stop offset="1" stop-color="#d9dde6" stop-opacity="0"/></radialGradient>
<radialGradient id="p3" cx="640" cy="420" r="460" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{"#e8e2d9" if T is THEMES["dark"] else "#000000"}" stop-opacity="{.05 if T is THEMES["dark"] else .035}"/><stop offset="1" stop-color="#e8e2d9" stop-opacity="0"/></radialGradient>
<linearGradient id="wm" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{w0}"/><stop offset="1" stop-color="{w1}"/></linearGradient>
<linearGradient id="edge" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".2" stop-color="#fff" stop-opacity="{T["edge"]}"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>
<rect width="{W}" height="{H}" rx="22" fill="{T["ground"]}"/>
<rect width="{W}" height="{H}" rx="22" fill="url(#p2)"/>
<rect width="{W}" height="{H}" rx="22" fill="url(#p3)"/>
<g fill="{T["star"]}">{"".join(stars)}</g>
<circle class="g" cx="214" cy="180" r="230" fill="url(#p1)"/>
<g transform="translate(96 62) scale(1.18)">
{sat}
<path d="{ORBIT}" fill="{T["ink"]}" fill-rule="evenodd"/>
<path d="{STAR}" fill="{T["ink"]}" fill-rule="evenodd"/>
</g>
<path d="{word}" fill="url(#wm)"/>
<path d="{tag}" fill="{T["soft"]}"/>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="21.5" fill="none" stroke="{T["border"]}"/>
{f'<path d="M22 .5H{W - 22}" stroke="url(#edge)"/>' if T["edge"] else ""}'''
    style = (".t{animation:tw ease-in-out infinite alternate}@keyframes tw{from{opacity:.06}to{opacity:.85}}"
             ".g{animation:pl 6s ease-in-out infinite alternate}@keyframes pl{from{opacity:.75}to{opacity:1}}")
    return svg(W, H, body, style)


def motif(T, kind, w, h):
    k = T["motif_k"]
    s = f'fill="none" stroke="{T["motif"]}"'

    def o(v):
        return f'stroke-opacity="{v * k:.3f}"'

    if kind == "record":
        cx, cy = w - 40, h + 10
        rings = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" {s} {o(.05 + (r % 3) * .015)}/>' for r in range(70, 250, 7))
        return rings + f'<circle cx="{cx}" cy="{cy}" r="44" {s} {o(.14)}/>'
    if kind == "torus":
        cx, cy = w - 110, h - 60
        out = [f'<ellipse cx="{cx}" cy="{cy}" rx="{150 - i * 6 + 40}" ry="{(150 - i * 6) * .34:.1f}" {s} {o(.05 + i * .012)}/>'
               for i in range(9)]
        for j in range(14):
            t = j / 14 * math.pi
            px, py = cx + 120 * math.cos(t), cy + 38 * math.sin(t)
            out.append(f'<ellipse cx="{px:.1f}" cy="{py:.1f}" rx="16" ry="44" {s} {o(.07)} '
                       f'transform="rotate({-math.degrees(math.cos(t)) * .4:.1f} {px:.1f} {py:.1f})"/>')
        return "".join(out)
    if kind == "seal":
        cx, cy = w - 70, h - 40
        out = [f'<circle cx="{cx}" cy="{cy}" r="{r}" {s} {o(v)}/>' for r, v in ((150, .07), (118, .1), (86, .06))]
        for j in range(24):
            t = j / 24 * 2 * math.pi
            out.append(f'<path d="M{cx + 118 * math.cos(t):.1f} {cy + 118 * math.sin(t):.1f}L{cx + 150 * math.cos(t):.1f} '
                       f'{cy + 150 * math.sin(t):.1f}" {s} {o(.08)}/>')
        return "".join(out)
    if kind == "globe":
        cx, cy, R = w - 70, h - 20, 170
        out = [f'<circle cx="{cx}" cy="{cy}" r="{R}" {s} {o(.12)}/>']
        for j in range(1, 7):
            out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{R * math.cos(j / 7 * math.pi / 2):.1f}" ry="{R}" {s} {o(.07)}/>')
        for j in range(-5, 6):
            y = cy + R * math.sin(j / 6 * math.pi / 2)
            hw = math.sqrt(max(R * R - (y - cy) ** 2, 0))
            out.append(f'<path d="M{cx - hw:.1f} {y:.1f}H{cx + hw:.1f}" {s} {o(.07)}/>')
        out.append(f'<circle cx="{cx - 74}" cy="{cy - 92}" r="5" fill="{T["motif"]}" fill-opacity="{.55 * k:.2f}"/>'
                   f'<circle cx="{cx - 74}" cy="{cy - 92}" r="14" {s} {o(.25)}/>')
        return "".join(out)
    return ""


def tags(T, items, x, y):
    out, cx = [], x
    for t in items:
        tw = MEDIUM.width(t, 18)
        out.append(f'<rect x="{cx}" y="{y - 25}" width="{tw + 30:.1f}" height="36" rx="18" fill="{T["tag"]}" stroke="{T["tag_line"]}"/>'
                   f'<path d="{MEDIUM.path(t, 18, cx + 15, y - 1)}" fill="{T["tag_ink"]}"/>')
        cx += tw + 40
    return "".join(out)


def padded(w, h, pl, pr, inner):
    return svg(w + pl + pr, h, f'<g transform="translate({pl} 0)">{inner}</g>')


def card(T, uid, pl, pr, title, desc, chips, kind):
    W, H, R = 600, 348, 20
    lines = wrap(BODY, desc, 23, 440)
    text = "".join(f'<path d="{BODY.path(l, 23, 36, 134 + i * 33)}" fill="{T["soft"]}"/>' for i, l in enumerate(lines))
    inner = (slab(T, W, H, R, uid) + f'<g clip-path="url(#{uid}c)">{motif(T, kind, W, H)}</g>'
             f'<path d="{DISPLAY.path(title, 36, 36, 82)}" fill="{T["ink"]}"/>{text}'
             f'{tags(T, chips, 36, H - 30)}' + slab_edge(T, W, H, R, uid))
    return padded(W, H, pl, pr, inner)


def live(T, uid, pl, pr, title, desc, host):
    W, H, R = 400, 236, 18
    lines = wrap(BODY, desc, 21, 344)
    text = "".join(f'<path d="{BODY.path(l, 21, 28, 104 + i * 29)}" fill="{T["soft"]}"/>' for i, l in enumerate(lines))
    dy = H - 31
    dot = f'<circle cx="34" cy="{dy}" r="4.5" fill="{T["live"]}"/><circle cx="34" cy="{dy}" r="4.5" fill="{T["live"]}" class="p"/>'
    inner = (slab(T, W, H, R, uid, light=(0.1, 0.0)) + f'<path d="{DISPLAY.path(title, 27, 28, 62)}" fill="{T["ink"]}"/>{text}'
             f'{dot}<path d="{MEDIUM.path(host, 19, 50, H - 24)}" fill="{T["url"]}"/>' + slab_edge(T, W, H, R, uid))
    out = padded(W, H, pl, pr, inner)
    anim = (f".p{{transform-origin:34px {dy}px;transform-box:view-box;animation:pg 2.4s ease-out infinite}}"
            "@keyframes pg{from{transform:scale(1);opacity:.6}to{transform:scale(3.2);opacity:0}}")
    return out.replace("<style>", f"<style>{anim}", 1)


def icon(name, size=24):
    src = (ICONS / f"{name}.svg").read_text()
    vb = float(re.search(r'viewBox="0 0 ([\d.]+)', src).group(1))
    ds = re.findall(r' d="([^"]+)"', src)
    return f'<g transform="scale({size / vb:.4f})">' + "".join(f'<path d="{d}"/>' for d in ds) + "</g>"


def tools(T):
    items = [("cplusplus", "C++23"), ("qt", "Qt 6"), ("csharp", "C#"), ("typescript", "TypeScript"),
             ("cloudflare", "Cloudflare"), ("archlinux", "Arch + Hyprland")]
    gap, ih, size = 14, 58, 19
    widths = [22 + 24 + 12 + MEDIUM.width(l, size) + 22 for _, l in items]
    W = sum(widths) + gap * (len(items) - 1) + 2
    out, x = [], 1
    for (ic, label), w in zip(items, widths):
        uid = "k" + ic
        out.append(f'<g transform="translate({x:.1f} 1)">'
                   f'<defs><radialGradient id="{uid}" cx=".2" cy="0" r="1"><stop offset="0" stop-color="{T["pool"]}" stop-opacity="{T["pool_a"][0]}"/>'
                   f'<stop offset="1" stop-color="{T["pool"]}" stop-opacity="0"/></radialGradient></defs>'
                   f'<rect width="{w:.1f}" height="{ih}" rx="16" fill="{T["chip"]}"/><rect width="{w:.1f}" height="{ih}" rx="16" fill="url(#{uid})"/>'
                   f'<rect x=".5" y=".5" width="{w - 1:.1f}" height="{ih - 1}" rx="15.5" fill="none" stroke="{T["border"]}"/>'
                   f'<g transform="translate(22 {(ih - 24) / 2})" fill="{T["chip_ink"]}">{icon(ic)}</g>'
                   f'<path d="{MEDIUM.path(label, size, 22 + 24 + 12, ih / 2 + 7)}" fill="{T["chip_ink"]}"/></g>')
        x += w + gap
    return svg(int(W + 1), ih + 2, "".join(out))


CARDS = [
    ("apollo", "https://github.com/caedvx/Apollo", "Apollo: music player for Navidrome in C++23 and Qt 6",
     ("Apollo", "Music player for Navidrome. Local-first, word-by-word synced lyrics from a GPU aligner, and an Auto DJ that learns your taste.", ["C++23", "Qt 6"], "record")),
    ("hyperion", "https://caedvx.com/hyperion", "Hyperion: fusion plasma Particle-In-Cell simulation",
     ("Hyperion", "Fusion plasma simulation. Particle-In-Cell for tokamak and stellarator geometry, grown out of the GPU particle work in Metis.", ["C++", "CUDA"], "torus")),
    ("sigillvm", None, "Sigillvm: end-to-end encrypted team chat",
     ("Sigillvm", "End-to-end encrypted team chat. All crypto runs on the client. The server only ever sees ciphertext.", ["C++", "E2EE"], "seal")),
    ("geomisses", "https://github.com/caedvx/geomisses", "GeoMisses: Firefox extension for GeoGuessr misses",
     ("GeoMisses", "Firefox extension that saves every GeoGuessr NMPZ round you miss to a custom map, so you can drill it later.", ["JavaScript", "Firefox"], "globe")),
]
LIVES = [
    ("homerow", "https://homerow.caedvx.com", "Home Row typing trainer",
     ("Home Row", "Typing trainer that unlocks letters as you go. Practice sentences only use keys you already know.", "homerow.caedvx.com")),
    ("recap", "https://recap.caedvx.com", "Recap listening recap",
     ("Recap", "Wrapped-style recap for any ListenBrainz or Navidrome account.", "recap.caedvx.com")),
    ("palaestra", "https://palaestra.caedvx.com", "Palaestra Högskoleprovet trainer",
     ("Palaestra", "Högskoleprovet trainer with all eight sections, full test sims and a normed score estimate.", "palaestra.caedvx.com")),
]
# Gutters live inside the art (no whitespace between images on GitHub), so rows span the full width
# and column gaps match the paragraph gap between rows.
CARD_PAD = [(0, 12), (12, 0)]
LIVE_PAD = [(0, 16), (8, 8), (16, 0)]


def pic(name, alt, width, href=None):
    img = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
           f'<img src="assets/{name}-light.svg" alt="{alt}" width="{width}"></picture>')
    return f'<a href="{href}">{img}</a>' if href else img


def readme():
    rows = [CARDS[0:2], CARDS[2:4]]
    building = "\n".join(
        "<p>" + "".join(pic(f"card-{k}", alt, "50%", href) for k, href, alt, _ in row) + "</p>" for row in rows)
    lives = "<p>" + "".join(pic(f"live-{k}", alt, "33.33%", href) for k, href, alt, _ in LIVES) + "</p>"
    return f'''<p>{pic("banner", "CAEDVX: software from the product down to the physics", "100%", "https://caedvx.com")}</p>

<p align="center">
  <a href="https://caedvx.com">caedvx.com</a>&emsp;
  <a href="https://www.linkedin.com/in/victoranyuru/">LinkedIn</a>&emsp;
  <a href="https://caedvx.com/hyperion">Hyperion&nbsp;write-up</a>&emsp;
  <a href="https://odivm.com">ODIVM</a>
</p>

<br>

<p>I build the whole stack, from the interface you touch down to the physics underneath it.<br>Native C++ where it matters, the web where it ships faster.</p>

## Building

{building}

## Live

{lives}

## Tools

<p>{pic("tools", "C++23, Qt 6, C#, TypeScript, Cloudflare, Arch + Hyprland", "100%")}</p>

<br>

<p align="center">CAEDVX, conqueror of the heavens.</p>
'''


OUT.mkdir(exist_ok=True)
for old in OUT.glob("*.svg"):
    old.unlink()
for name, T in THEMES.items():
    (OUT / f"banner-{name}.svg").write_text(banner(T))
    (OUT / f"tools-{name}.svg").write_text(tools(T))
    for (k, _, _, args), (pl, pr) in zip(CARDS, CARD_PAD * 2):
        (OUT / f"card-{k}-{name}.svg").write_text(card(T, k, pl, pr, *args))
    for (k, _, _, args), (pl, pr) in zip(LIVES, LIVE_PAD):
        (OUT / f"live-{k}-{name}.svg").write_text(live(T, k, pl, pr, *args))
(ROOT / "README.md").write_text(readme())
print("ok", len(list(OUT.glob("*.svg"))))
