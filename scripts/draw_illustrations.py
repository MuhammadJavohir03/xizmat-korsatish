"""static/illustrations/*.svg ni yaratadi (logo mijozdan: static/img/brand/).

Yagona uslub: zamonaviy yassi (kontursiz, gradient va yumshoq soyali), ikki rangli palitra (logo ko'ki + firuza).
Rasmlar "jonli": SVG ichidagi CSS animatsiyalar (strelka tebranadi, ilmoq chayqaladi, tutun ko'tariladi,
odamlar sekin nafas oladi). <img> ichida ham ishlaydi; "harakatni kamaytirish" yoqilgan bo'lsa to'xtaydi. Odam figuralari, setka, shkala
va QR naqshi umumiy yordamchi funksiyalardan chiziladi, shuning uchun hamma rasm bir xil ko'rinadi.

    python scripts/draw_illustrations.py
"""

import math
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "static" / "illustrations"

INK = "#16223A"
INK2 = "#1B3157"
LINE = "#D6DDE8"
PAPER = "#F5F7FA"
ACCENT = "#244579"
ACCENT_D = "#1B3560"
ASOFT = "#E7EDF6"
ABRIGHT = "#9FBBE6"
SIGNAL = "#14B8A6"  # ikkinchi brend rangi: firuza
TEAL_D = "#0F766E"
TEAL_S = "#DDF6F2"
TEAL_B = "#5EEAD4"
SKIN = "#E6C29E"
SKIN2 = "#C99A72"
WHITE = "#FFFFFF"
OK = "#2E7D4F"
DANGER = "#B3261E"

W, H = 480, 360
GROUND = 318


STYLE = """<style>
@media (prefers-reduced-motion: no-preference) {
.fl{animation:fl 6s ease-in-out infinite}
.fl2{animation:fl 7.5s ease-in-out -2.5s infinite}
.br{animation:br 4.2s ease-in-out infinite}
.nd{animation:nd 3.4s ease-in-out infinite}
.sw{animation:sw 5s ease-in-out infinite}
.bl{animation:bl 2.4s ease-in-out infinite}
.sc{animation:sc 2.8s ease-in-out infinite}
.st{animation:st 4.5s ease-out infinite;transform-box:fill-box;transform-origin:center}
.fz{animation:fz .9s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:50% 100%}
.ds{animation:ds 1.4s linear infinite}
.sp{animation:sp 14s linear infinite;transform-box:fill-box;transform-origin:center}
.gr{animation:gr 4s ease-in-out infinite;transform-box:fill-box;transform-origin:0 50%}
.tw{animation:tw 3s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
.pp{animation:pp 4s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
}
@keyframes fl{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
@keyframes br{0%,100%{transform:translateY(0)}50%{transform:translateY(-1.6px)}}
@keyframes nd{0%,100%{transform:rotate(-14deg)}45%{transform:rotate(10deg)}60%{transform:rotate(6deg)}}
@keyframes sw{0%,100%{transform:rotate(-2.6deg)}50%{transform:rotate(2.6deg)}}
@keyframes bl{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes sc{0%,100%{transform:translateY(-22px)}50%{transform:translateY(24px)}}
@keyframes st{0%{transform:translateY(8px) scale(.6);opacity:0}25%{opacity:.9}100%{transform:translateY(-26px) scale(1.25);opacity:0}}
@keyframes fz{from{transform:scaleY(.86) scaleX(1.04)}to{transform:scaleY(1.08) scaleX(.96)}}
@keyframes ds{to{stroke-dashoffset:-24}}
@keyframes sp{to{transform:rotate(360deg)}}
@keyframes gr{0%,100%{transform:scaleX(.55)}50%{transform:scaleX(1)}}
@keyframes tw{0%,100%{transform:scale(.4);opacity:0}50%{transform:scale(1);opacity:1}}
@keyframes pp{0%,100%{transform:scale(1)}50%{transform:scale(1.08)}}
</style>"""

DEFS = (
    "<defs>"
    f'<radialGradient id="blob" cx="50%" cy="45%" r="60%"><stop offset="0" stop-color="{TEAL_S}"/>'
    f'<stop offset=".55" stop-color="{ASOFT}" stop-opacity=".9"/><stop offset="1" stop-color="{ASOFT}" stop-opacity="0"/></radialGradient>'
    f'<radialGradient id="sun" cx="40%" cy="35%" r="70%"><stop offset="0" stop-color="{TEAL_B}" stop-opacity=".55"/>'
    f'<stop offset="1" stop-color="{TEAL_S}" stop-opacity=".25"/></radialGradient>'
    f'<linearGradient id="floor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#DCE5F1"/><stop offset="1" stop-color="#DCE5F1" stop-opacity="0"/></linearGradient>'
    f'<linearGradient id="navy" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3A6BB5"/><stop offset="1" stop-color="{ACCENT_D}"/></linearGradient>'
    f'<linearGradient id="navyDeep" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#284A7E"/><stop offset="1" stop-color="#13233F"/></linearGradient>'
    f'<linearGradient id="pants" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#22406E"/><stop offset="1" stop-color="#162B4D"/></linearGradient>'
    f'<linearGradient id="teal" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{TEAL_B}"/><stop offset="1" stop-color="#0EA294"/></linearGradient>'
    f'<linearGradient id="sky" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#CFE0F6"/><stop offset="1" stop-color="#86A8DC"/></linearGradient>'
    f'<linearGradient id="light" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#D3DEED"/></linearGradient>'
    f'<linearGradient id="steel" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#C5D1E0"/><stop offset=".45" stop-color="#EEF3F8"/><stop offset="1" stop-color="#B4C3D6"/></linearGradient>'
    f'<linearGradient id="flame" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{ACCENT}"/><stop offset=".5" stop-color="{SIGNAL}"/><stop offset="1" stop-color="{TEAL_B}"/></linearGradient>'
    '<filter id="sh" x="-20%" y="-20%" width="140%" height="150%">'
    '<feDropShadow dx="0" dy="8" stdDeviation="8" flood-color="#244579" flood-opacity=".18"/></filter>'
    "</defs>"
)

# Eski konturli chizmalarni zamonaviy uslubga o'tkazish: rangli shakllardan qora kontur olinadi,
# yorug' shakllarga yumshoq kontur, tekis ranglar o'rniga hajm beruvchi gradientlar, kartochkalarga soya.
FILLS = {
    ACCENT: "url(#navy)",
    INK2: "url(#navyDeep)",
    SIGNAL: "url(#teal)",
    ASOFT: "url(#light)",
    LINE: "url(#steel)",
    ABRIGHT: "url(#sky)",
}
LIGHT = {ASOFT, LINE, WHITE, PAPER, TEAL_S}
TAG = re.compile(r"<(rect|path|circle|ellipse|polygon)\b[^>]*>")
STROKE_ATTRS = re.compile(r'\s(?:stroke|stroke-width|stroke-opacity)="[^"]*"')


def _restyle_tag(m):
    tag = m.group(0)
    fill = re.search(r'\sfill="([^"]+)"', tag)
    fill = fill.group(1) if fill else None
    if f'stroke="{INK}"' in tag:
        if fill and fill != "none" and not fill.startswith("url("):
            if fill in LIGHT:
                tag = STROKE_ATTRS.sub("", tag).replace(
                    "<" + m.group(1), "<" + m.group(1) + ' stroke="#B3C2D7" stroke-width="1.3"', 1
                )
            else:
                tag = STROKE_ATTRS.sub("", tag)
        else:
            tag = tag.replace(f'stroke="{INK}"', 'stroke="#2B4A7A"')
    if fill in FILLS and not (m.group(1) == "rect" and 'height="' in tag and _thin(tag)):
        tag = tag.replace(f'fill="{fill}"', f'fill="{FILLS[fill]}"', 1)
    if m.group(1) == "rect" and re.search(r'\srx="(?:[89]|\d\d)"', tag) and "filter=" not in tag:
        tag = tag.replace("<rect", '<rect filter="url(#sh)"', 1)
    return tag


def _thin(tag):
    h = re.search(r'\sheight="([\d.]+)"', tag)
    w = re.search(r'\swidth="([\d.]+)"', tag)
    return (h and float(h.group(1)) < 1) or (w and float(w.group(1)) < 1)


def restyle(body: str) -> str:
    body = TAG.sub(_restyle_tag, body)
    return body.replace(f'<g stroke="{INK}"', '<g stroke="#8EA2BF"')


def sparkle(x, y, r=6, delay=0.0, color=SIGNAL):
    """To'rt qirrali yulduzcha: sekin yonib-o'chadi (bezak)."""
    d = f"M{x} {y - r}Q{x} {y} {x + r} {y}Q{x} {y} {x} {y + r}Q{x} {y} {x - r} {y}Q{x} {y} {x} {y - r}z"
    return f'<path class="tw" style="animation-delay:{delay}s" d="{d}" fill="{color}"/>'


def anim(cls, body, origin=None, delay=None):
    """Animatsiya guruhi. origin: (x, y) aylanish markazi (viewBox koordinatasi)."""
    style = []
    if origin:
        style.append(f"transform-origin:{origin[0]}px {origin[1]}px")
    if delay:
        style.append(f"animation-delay:{delay}s")
    attr = f' style="{";".join(style)}"' if style else ""
    return f'<g class="{cls}"{attr}>{body}</g>'


def svg(body: str, title: str, sparkles=((52, 40, 0), (440, 70, 1.2), (420, 250, 2.1))) -> str:
    deco = f'<ellipse cx="{W / 2}" cy="{H / 2 - 10}" rx="{W / 2 - 10}" ry="{H / 2 - 20}" fill="url(#blob)"/>'
    deco += "".join(sparkle(x, y, 6, d) for x, y, d in sparkles)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'fill="none" stroke-linejoin="round" stroke-linecap="round">\n'
        f"<title>{title}</title>\n{STYLE}\n{DEFS}\n{deco}\n{restyle(body)}\n</svg>\n"
    )


def grid(step=40, opacity=0.06):
    """Fon: katta firuza "quyosh", nuqtali naqsh va yengil gorizont (eski setka o'rniga)."""
    dots = "".join(
        f'<circle cx="{x}" cy="{y}" r="1.6"/>'
        for x in range(352, 452, 14)
        for y in range(26, 96, 14)
    )
    return (
        f'<circle cx="360" cy="118" r="86" fill="url(#sun)"/>'
        f'<g fill="{ACCENT}" fill-opacity=".14">{dots}</g>'
        f'<path d="M24 {GROUND - 70}h70M60 {GROUND - 92}h46" stroke="{WHITE}" stroke-width="10" stroke-opacity=".7"/>'
    )


def ground(x0=24, x1=W - 24):
    """Pol: yumshoq gradient tasma va yumaloq chiziq."""
    return (
        f'<rect filter="none" x="{x0 - 8}" y="{GROUND}" width="{x1 - x0 + 16}" height="{H - GROUND - 8}" rx="14" fill="url(#floor)"/>'
        f'<path d="M{x0} {GROUND}H{x1}" stroke="#B9C8DC" stroke-width="2.5"/>'
        f'<path d="M{x0 + 30} {GROUND + 14}h40M{x0 + 120} {GROUND + 14}h18M{x1 - 90} {GROUND + 14}h50" '
        f'stroke="#C9D6E7" stroke-width="3"/>'
    )


def pipe(d, width=8, color=LINE):
    """Quvur: to'q chekka, asosiy rang va o'rtada yorug' chiziq (hajm beradi)."""
    edge = {LINE: "#9FB1C9", TEAL_B: TEAL_D, SIGNAL: TEAL_D}.get(color, ACCENT_D)
    return (
        f'<path d="{d}" stroke="{edge}" stroke-width="{width + 3}"/>'
        f'<path d="{d}" stroke="{color}" stroke-width="{width}"/>'
        f'<path d="{d}" stroke="{WHITE}" stroke-opacity=".55" stroke-width="{max(1.2, width / 4)}"/>'
    )


def limb(d, color, width=7):
    return pipe(d, width, color)


SHADE = {
    ACCENT: ACCENT_D,
    ACCENT_D: INK2,
    INK2: INK,
    SIGNAL: TEAL_D,
    WHITE: "#D5DEEA",
    ABRIGHT: "#7698CB",
    LINE: "#AEBBCD",
}


def _end(d):
    nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", d)]
    return nums[-2], nums[-1]


def person(
    cx,
    feet,
    shirt=ACCENT,
    helmet=True,
    vest=True,
    skin=SKIN,
    hair=INK,
    arm_l=None,
    arm_r=None,
    pants=INK2,
):
    """Zamonaviy yassi uslubdagi odam (kontursiz, hajmli). arm_l / arm_r: yelkadan qo'lgacha path."""
    y = feet
    sh_l, sh_r = (cx - 16, y - 112), (cx + 16, y - 112)
    arm_l = arm_l or f"M{sh_l[0]} {sh_l[1]} L{cx - 24} {y - 70}"
    arm_r = arm_r or f"M{sh_r[0]} {sh_r[1]} L{cx + 24} {y - 70}"
    shade = SHADE.get(shirt, ACCENT_D)
    parts = [
        # oyoqlar
        f'<path d="M{cx - 15} {y - 64}h13v58h-13z" fill="url(#pants)"/>',
        f'<path d="M{cx + 2} {y - 64}h13v58h-13z" fill="url(#pants)"/>',
        f'<path d="M{cx - 3} {y - 64}v58" stroke="{INK}" stroke-opacity=".25" stroke-width="2"/>',
        # poyabzal
        f'<path d="M{cx - 15} {y - 8}h13v8h-17a4 4 0 0 1 4-8z" fill="{INK}"/>',
        f'<path d="M{cx + 2} {y - 8}h13a4 4 0 0 1 4 8h-17z" fill="{INK}"/>',
        # qo'llar (tana orqasida) va kaftlar
        f'<path d="{arm_l}" stroke="{shade}" stroke-width="10"/>',
        f'<path d="{arm_r}" stroke="{shade}" stroke-width="10"/>',
    ]
    for d in (arm_l, arm_r):
        hx, hy = _end(d)
        parts.append(f'<circle cx="{hx}" cy="{hy}" r="5.5" fill="{skin}"/>')
    # tana: yumaloq yelkalar
    parts.append(
        f'<path d="M{cx - 22} {y - 58}V{y - 108}a16 16 0 0 1 16-16h12a16 16 0 0 1 16 16V{y - 58}z" fill="{shirt}"/>'
    )
    parts.append(
        f'<path d="M{cx + 10} {y - 122}a16 16 0 0 1 12 14V{y - 58}h-8z" fill="{shade}" fill-opacity=".45"/>'
    )
    if vest:
        parts.append(
            f'<path d="M{cx - 22} {y - 104}l12-18 10 20 10-20 12 18V{y - 58}H{cx - 22}z" fill="url(#teal)"/>'
            f'<path d="M{cx - 22} {y - 84}h44M{cx - 22} {y - 72}h44" stroke="{WHITE}" stroke-opacity=".85" stroke-width="3.5"/>'
            f'<path d="M{cx} {y - 102}V{y - 58}" stroke="{TEAL_D}" stroke-opacity=".5" stroke-width="1.5"/>'
        )
    else:
        parts.append(f'<path d="M{cx - 6} {y - 123}l6 10 6-10z" fill="{WHITE}" fill-opacity=".9"/>')
    # bo'yin va bosh
    parts += [
        f'<rect x="{cx - 5}" y="{y - 132}" width="10" height="10" rx="3" fill="{SKIN2}"/>',
        f'<circle cx="{cx}" cy="{y - 144}" r="14" fill="{skin}"/>',
        f'<circle cx="{cx + 13}" cy="{y - 143}" r="3.5" fill="{skin}"/>',
        f'<path d="M{cx + 3} {y - 138}a8 8 0 0 0 7-3" stroke="{SKIN2}" stroke-width="2"/>',
        f'<circle cx="{cx + 6}" cy="{y - 145}" r="1.8" fill="{INK}"/>',
    ]
    if helmet:
        parts.append(
            f'<path d="M{cx - 15} {y - 146}a15 15 0 0 1 30 0z" fill="url(#teal)"/>'
            f'<rect x="{cx - 19}" y="{y - 148}" width="38" height="5" rx="2.5" fill="{TEAL_D}"/>'
            f'<path d="M{cx - 8} {y - 156}a10 10 0 0 1 7-4" stroke="{WHITE}" stroke-opacity=".7" stroke-width="2.5"/>'
            f'<path d="M{cx} {y - 160}v12" stroke="{TEAL_D}" stroke-opacity=".5" stroke-width="2"/>'
        )
    else:
        parts.append(
            f'<path d="M{cx - 14} {y - 144}a14 14 0 0 1 28 -2c-4-6-12-6-18-3-4 2-7 4-10 5z" fill="{hair}"/>'
        )
    shadow = f'<ellipse cx="{cx}" cy="{y + 2}" rx="30" ry="5" fill="{INK}" fill-opacity=".12"/>'
    return shadow + anim("br", "".join(parts), delay=round(-(cx % 7) * 0.6, 1))


def seated_back(cx, top, shirt, hair=INK, skin=SKIN):
    """Orqa tomondan o'tirgan tinglovchi (yelka va bosh)."""
    return anim(
        "br",
        (
            f'<path d="M{cx - 32} {top + 62}c0-26 12-36 32-36s32 10 32 36z" fill="{shirt}" stroke="{INK}" stroke-width="1.5"/>'
            f'<circle cx="{cx}" cy="{top + 12}" r="15" fill="{skin}" stroke="{INK}" stroke-width="1.5"/>'
            f'<path d="M{cx - 15} {top + 12}a15 15 0 0 1 30 0c0 6-4 10-4 10h-22s-4-4-4-10z" fill="{hair}" stroke="{INK}" stroke-width="1.5"/>'
        ),
        delay=round(-(cx % 5) * 0.7, 1),
    )


def qr(x, y, size, modules=21, seed=7, color=INK):
    """QR ko'rinishidagi naqsh (haqiqiy kod emas): 3 ta qidiruv kvadrati + tasodifiy modullar."""
    rnd = random.Random(seed)  # noqa: S311 - faqat bezak naqshi, kriptografiya emas
    m = size / modules
    cells = []

    def finder(fx, fy):
        return (
            f'<rect x="{x + fx * m:.1f}" y="{y + fy * m:.1f}" width="{7 * m:.1f}" height="{7 * m:.1f}" fill="{color}"/>'
            f'<rect x="{x + (fx + 1) * m:.1f}" y="{y + (fy + 1) * m:.1f}" width="{5 * m:.1f}" height="{5 * m:.1f}" fill="{WHITE}"/>'
            f'<rect x="{x + (fx + 2) * m:.1f}" y="{y + (fy + 2) * m:.1f}" width="{3 * m:.1f}" height="{3 * m:.1f}" fill="{color}"/>'
        )

    reserved = set()
    for fx, fy in ((0, 0), (modules - 7, 0), (0, modules - 7)):
        for i in range(-1, 8):
            for j in range(-1, 8):
                reserved.add((fx + i, fy + j))
    for i in range(modules):
        for j in range(modules):
            if (i, j) in reserved:
                continue
            if rnd.random() < 0.48:
                cells.append(f"M{x + i * m:.1f} {y + j * m:.1f}h{m:.1f}v{m:.1f}h-{m:.1f}z")
    out = f'<rect x="{x - m:.1f}" y="{y - m:.1f}" width="{size + 2 * m:.1f}" height="{size + 2 * m:.1f}" fill="{WHITE}"/>'
    out += f'<path d="{"".join(cells)}" fill="{color}"/>'
    for fx, fy in ((0, 0), (modules - 7, 0), (0, modules - 7)):
        out += finder(fx, fy)
    return out


def gauge(cx, cy, r, value=0.62, ticks=9, face=WHITE, zone=True):
    """Manometr: shkala, sariq zona, strelka."""
    parts = [
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{face}" stroke="{INK}" stroke-width="1.5"/>'
    ]
    start, end = math.radians(225), math.radians(-45)
    if zone:
        a0, a1 = start + (end - start) * 0.75, end
        x0, y0 = cx + (r - 6) * math.cos(a0), cy - (r - 6) * math.sin(a0)
        x1, y1 = cx + (r - 6) * math.cos(a1), cy - (r - 6) * math.sin(a1)
        parts.append(
            f'<path d="M{x0:.1f} {y0:.1f}A{r - 6} {r - 6} 0 0 1 {x1:.1f} {y1:.1f}" stroke="{SIGNAL}" stroke-width="3.5"/>'
        )
    for i in range(ticks):
        a = start + (end - start) * i / (ticks - 1)
        r0 = r - 4
        r1 = r - (11 if i % 2 == 0 else 8)
        parts.append(
            f'<path d="M{cx + r0 * math.cos(a):.1f} {cy - r0 * math.sin(a):.1f}L{cx + r1 * math.cos(a):.1f} {cy - r1 * math.sin(a):.1f}" '
            f'stroke="{INK}" stroke-width="1.5"/>'
        )
    a = start + (end - start) * value
    parts.append(
        anim(
            "nd",
            f'<path d="M{cx} {cy}L{cx + (r - 12) * math.cos(a):.1f} {cy - (r - 12) * math.sin(a):.1f}" stroke="{ACCENT}" stroke-width="2.5"/>',
            origin=(cx, cy),
        )
        + f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="{INK}"/>'
    )
    return "".join(parts)


def text_lines(x, y, widths, gap=10, color=LINE, width=4):
    return "".join(
        f'<path d="M{x} {y + i * gap}h{w}" stroke="{color}" stroke-width="{width}"/>'
        for i, w in enumerate(widths)
    )


# ---------------------------------------------------------------------------------------------
def inspector_column():
    b = [grid(), ground()]
    # orqa fondagi rezervuar
    b.append(
        f'<path d="M44 {GROUND}V236a36 12 0 0 1 72 0V{GROUND}" fill="{LINE}" stroke="{INK}" stroke-width="1.5"/>'
        f'<path d="M44 266h72M44 292h72" stroke="{INK}" stroke-opacity=".3"/>'
    )
    # kolonna
    b.append(f'<g stroke="{INK}" stroke-width="1.5">')
    b.append(f'<path d="M262 {GROUND}V80a34 34 0 0 1 68 0V{GROUND}" fill="{ASOFT}"/>')
    b.append('<path d="M262 120h68M262 170h68M262 270h68" stroke-opacity=".35"/>')
    b.append(
        f'<path d="M289 46v-12h14v12" fill="{LINE}"/><path d="M285 34h22" stroke-width="2.5"/>'
    )
    b.append(f'<rect x="282" y="182" width="28" height="20" rx="2" fill="{WHITE}"/>')
    b.append(
        text_lines(287, 188, [18, 12], gap=7, color=INK, width=1.5).replace(
            "<path", '<path stroke-opacity=".5"'
        )
    )
    # platformalar va to'siqlar
    for py in (150, 250):
        b.append(f'<path d="M248 {py}h96" stroke-width="3"/>')
        b.append(
            f'<path d="M248 {py}v-18M344 {py}v-18M248 {py - 18}h96M248 {py - 9}h96" stroke-opacity=".7"/>'
        )
    # narvon
    rungs = " ".join(f"M336 {y}h12" for y in range(108, GROUND, 16))
    b.append(f'<path d="M336 96V{GROUND}M348 96V{GROUND}"/><path d="{rungs}" stroke-opacity=".7"/>')
    b.append("</g>")
    # yon shtutser va quvur
    b.append(pipe(f"M262 222H226V{GROUND}"))
    b.append(
        f'<rect x="250" y="212" width="6" height="20" rx="1" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        f'<rect x="216" y="270" width="20" height="6" rx="1" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    # inspektor: o'ng qo'lida qalinlik o'lchagich
    b.append(
        person(
            176,
            GROUND,
            arm_r="M192 202 C206 206 216 204 228 196",
            arm_l="M160 202 C150 222 150 238 156 250",
        )
    )
    # planshet (chap qo'l)
    b.append(
        f'<rect x="142" y="242" width="22" height="28" rx="3" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(text_lines(147, 250, [12, 9, 12], gap=6, color=ACCENT, width=1.5))
    # asbob va zond
    b.append(f'<rect x="226" y="184" width="16" height="24" rx="3" fill="{INK}"/>')
    b.append(f'<rect x="229" y="187" width="10" height="8" rx="1" fill="{ABRIGHT}"/>')
    b.append(f'<path d="M242 200c8 2 12 4 18 4" stroke="{INK}" stroke-width="1.5"/>')
    b.append(
        f'<circle class="bl" cx="261" cy="204" r="3.5" fill="{SIGNAL}" stroke="{INK}" stroke-width="1.5"/>'
    )
    # o'lchov natijasi kartochkasi
    b.append(
        f'<path class="ds" d="M234 184L178 120" stroke="{SIGNAL}" stroke-width="1.8" stroke-dasharray="3 4"/>'
    )
    card = [
        f'<rect x="40" y="52" width="140" height="74" rx="10" fill="{ACCENT}" fill-opacity=".12"/>',
        f'<rect x="40" y="48" width="140" height="74" rx="10" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>',
    ]
    b.append('<g class="fl">' + "".join(card))
    b.append(f'<path d="M54 64h44" stroke="{LINE}" stroke-width="4"/>')
    b.append(
        f'<text x="54" y="100" font-family="Inter, Arial, sans-serif" font-size="22" font-weight="700" fill="{INK}">12,4</text>'
        f'<text x="104" y="100" font-family="Inter, Arial, sans-serif" font-size="12" font-weight="600" fill="{ACCENT}">mm</text>'
    )
    b.append(
        f'<path d="M54 110h92" stroke="{ASOFT}" stroke-width="4"/><path class="gr" d="M54 110h64" stroke="{SIGNAL}" stroke-width="4"/>'
    )
    b.append(
        f'<circle class="pp" cx="160" cy="66" r="7" fill="{SIGNAL}"/><path d="M156.5 66l2.5 2.5 4.5-5" stroke="{WHITE}" stroke-width="1.8"/>'
    )
    b.append("</g>")
    return svg("".join(b), "Inspektor kolonnani o'lchov asbobi bilan tekshirmoqda")


def pressure_vessel():
    b = [grid(), ground()]
    # tayanchlar
    for sx in (140, 280):
        b.append(
            f'<path d="M{sx - 22} 252l-8 {GROUND - 252}h60l-8-{GROUND - 252}z" fill="{LINE}" stroke="{INK}" stroke-width="1.5"/>'
        )
    # idish
    b.append(
        f'<path d="M110 150h200a44 50 0 0 1 0 100H110a44 50 0 0 1 0-100z" fill="{ASOFT}" stroke="{INK}" stroke-width="1.5"/>'
        f'<path d="M110 150v100M210 150v100M310 150v100" stroke="{INK}" stroke-opacity=".3" stroke-width="1.5"/>'
        f'<path d="M86 176h22M86 224h22" stroke="{WHITE}" stroke-width="3" stroke-opacity=".8"/>'
    )
    # tablichka
    b.append(
        f'<rect x="184" y="186" width="52" height="30" rx="2" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        text_lines(191, 195, [36, 26, 32], gap=6, color=INK, width=1.5).replace(
            "<path", '<path stroke-opacity=".45"'
        )
    )
    # yuqori patrubok
    b.append(
        f'<rect x="150" y="128" width="18" height="22" fill="{LINE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        f'<rect x="144" y="122" width="30" height="7" rx="1" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    # saqlash klapani
    b.append(f'<path d="M100 150v-24h14v24" fill="{LINE}" stroke="{INK}" stroke-width="1.5"/>')
    b.append(
        f'<path d="M94 126h26M98 118h18v8H98z" fill="{SIGNAL}" stroke="{INK}" stroke-width="1.5"/>'
    )
    # manometr
    b.append(pipe("M262 150V112", width=5))
    b.append(
        f'<rect x="254" y="104" width="16" height="8" rx="1" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(gauge(262, 70, 32, value=0.58))
    # chiqish quvuri va zadvijka
    b.append(pipe(f"M354 200H430V{GROUND}"))
    b.append(
        f'<path d="M418 238l24 16v-32l-24 16z" fill="{ACCENT}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        f'<path d="M430 238l-12-8v16zM430 238l12-8v16z" fill="{ACCENT}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(f'<path d="M430 230v-14" stroke="{INK}" stroke-width="2"/>')
    b.append(
        f'<ellipse cx="430" cy="214" rx="16" ry="4" fill="{SIGNAL}" stroke="{INK}" stroke-width="1.5"/>'
    )
    # o'lchov belgisi: payvand chok nazorati
    b.append(
        f'<circle class="sp" cx="310" cy="168" r="10" fill="none" stroke="{SIGNAL}" stroke-width="2" stroke-dasharray="4 3"/>'
    )
    b.append(
        f'<path class="ds" d="M360 200H430V{GROUND - 6}" stroke="{TEAL_B}" stroke-width="2.5" stroke-dasharray="4 8"/>'
    )
    return svg("".join(b), "Bosim ostida ishlaydigan idish, quvurlar va manometr")


def classroom():
    b = [grid(), ground()]
    # doska
    b.append(
        f'<rect x="168" y="36" width="276" height="160" rx="4" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(f'<path d="M160 196h292" stroke="{INK}" stroke-width="3"/>')
    # doskadagi chizma: idish va o'lchov chiziqlari
    b.append(
        f'<path d="M196 92h70a18 22 0 0 1 0 44h-70a18 22 0 0 1 0-44z" fill="{TEAL_S}" stroke="{ACCENT}" stroke-width="1.5"/>'
        f'<path d="M178 150h106M178 146v8M284 146v8" stroke="{INK}" stroke-width="1.2" stroke-opacity=".6"/>'
        f'<path d="M296 92v44M292 92h8M292 136h8" stroke="{INK}" stroke-width="1.2" stroke-opacity=".6"/>'
        f'<path d="M196 62h80" stroke="{INK}" stroke-width="4" stroke-opacity=".8"/>'
    )
    # tekshiruv ro'yxati
    for i, w in enumerate((80, 64, 72)):
        y = 70 + i * 26
        b.append(
            f'<rect x="326" y="{y - 7}" width="14" height="14" rx="3" fill="{ASOFT}" stroke="{ACCENT}" stroke-width="1.5"/>'
        )
        b.append(
            f'<path class="bl" style="animation-delay:{i * 0.8}s" d="M329.5 {y}l3 3 5-6" stroke="{TEAL_D}" stroke-width="1.8"/>'
        )
        b.append(f'<path d="M348 {y}h{w - 20}" stroke="{LINE}" stroke-width="4"/>')
    b.append(
        f'<g class="pp"><path d="M326 160l10-18 10 18z" fill="{SIGNAL}" stroke="{INK}" stroke-width="1.5"/><path d="M336 149v5M336 157v.5" stroke="{INK}" stroke-width="1.8"/></g>'
    )
    b.append(f'<path d="M354 154h54" stroke="{LINE}" stroke-width="4"/>')
    # o'qituvchi: qo'li bilan doskani ko'rsatmoqda
    b.append(
        person(
            110,
            GROUND,
            shirt=ACCENT_D,
            helmet=False,
            vest=False,
            arm_r="M126 202 C140 186 152 170 166 156",
            arm_l="M94 202 L88 246",
        )
    )
    b.append(
        anim("sw", f'<path d="M166 156l10-8" stroke="{INK}" stroke-width="2"/>', origin=(166, 156))
    )
    # partalar va tinglovchilar
    b.append(
        f'<rect x="176" y="290" width="284" height="10" rx="2" fill="{LINE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        f'<path d="M196 300v{GROUND - 300}M440 300v{GROUND - 300}" stroke="{INK}" stroke-width="1.5"/>'
    )
    for cx, shirt, hair in ((226, ACCENT, INK), (318, SIGNAL, "#5a4636"), (410, ABRIGHT, INK)):
        b.append(seated_back(cx, 226, shirt, hair=hair))
    return svg("".join(b), "O'quv xonasida mehnat muhofazasi bo'yicha dars")


def certificate_qr():
    b = [grid()]
    # sertifikat varag'i
    b.append(
        f'<rect x="56" y="34" width="228" height="292" rx="6" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        f'<rect x="66" y="44" width="208" height="272" rx="3" stroke="{ACCENT}" stroke-width="1.2" stroke-dasharray="2 3"/>'
    )
    # muhr belgisi (umumiy, davlat gerbi emas)
    b.append(
        f'<circle cx="170" cy="80" r="18" fill="{ASOFT}" stroke="{ACCENT}" stroke-width="1.5"/>'
    )
    star = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        r = 9 if i % 2 == 0 else 4
        star.append(f"{170 + r * math.cos(a):.1f},{80 - r * math.sin(a):.1f}")
    b.append(f'<polygon points="{" ".join(star)}" fill="{ACCENT}"/>')
    b.append(f'<path d="M108 116h124" stroke="{INK}" stroke-width="6"/>')
    b.append(f'<path d="M124 132h92" stroke="{SIGNAL}" stroke-width="4"/>')
    b.append(text_lines(84, 156, [172, 140, 160, 120, 150], gap=14))
    # imzo
    b.append(f'<path d="M86 262c10-14 18 6 26-4s10-12 18 2" stroke="{INK}" stroke-width="1.5"/>')
    b.append(f'<path d="M84 272h64" stroke="{LINE}" stroke-width="2"/>')
    # QR (sertifikatda, chap pastda)
    b.append(qr(206, 238, 56, seed=11))
    # telefon
    b.append('<g class="fl2">')
    b.append(
        f'<rect x="268" y="112" width="138" height="236" rx="20" fill="{ACCENT}" fill-opacity=".14"/>'
    )
    b.append(
        f'<rect x="262" y="104" width="138" height="236" rx="20" fill="url(#navy)" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(f'<rect x="271" y="118" width="120" height="208" rx="12" fill="{WHITE}"/>')
    b.append(f'<path d="M318 111h26" stroke="{INK2}" stroke-width="3"/>')
    # skaner ramkasi
    b.append(qr(306, 146, 50, seed=11))
    corners = "M296 152v-12h12M366 140h12v12M378 200v12h-12M308 212h-12v-12"
    b.append(f'<path d="{corners}" stroke="{ACCENT}" stroke-width="3"/>')
    b.append(
        anim(
            "sc",
            f'<rect x="290" y="172" width="94" height="8" fill="{SIGNAL}" fill-opacity=".18"/>'
            f'<path d="M290 176h94" stroke="{SIGNAL}" stroke-width="2.5"/>',
        )
    )
    # natija
    b.append(f'<rect x="282" y="228" width="98" height="36" rx="8" fill="{TEAL_S}"/>')
    b.append(
        f'<circle class="pp" cx="300" cy="246" r="10" fill="{SIGNAL}"/><path d="M295.5 246l3 3 6-6.5" stroke="{WHITE}" stroke-width="2"/>'
    )
    b.append(
        f'<path d="M318 241h50M318 251h36" stroke="{TEAL_D}" stroke-width="3" stroke-opacity=".7"/>'
    )
    b.append(text_lines(284, 282, [92, 70, 84], gap=11))
    b.append("</g>")
    return svg("".join(b), "QR kodli sertifikat va uni telefonda tekshirish")


def factory():
    b = [grid(), ground()]
    # tutun
    for i, (cx, cy, r) in enumerate(((214, 44, 10), (228, 32, 13), (246, 24, 9))):
        b.append(
            f'<circle class="st" style="animation-delay:{i * 1.5}s" cx="{cx}" cy="{cy}" r="{r}" fill="{WHITE}" stroke="{INK}" stroke-opacity=".25" stroke-width="1.5"/>'
        )
    # quvur (aviatsiya chiziqlari bilan)
    b.append(
        f'<path d="M196 {GROUND}V64h24V{GROUND}" fill="{LINE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    for y in (64, 92):
        b.append(
            f'<rect x="196" y="{y}" width="24" height="14" fill="{SIGNAL}" stroke="{INK}" stroke-width="1.5"/>'
        )
    b.append(f'<circle class="bl" cx="208" cy="58" r="3.5" fill="{TEAL_B}" stroke="{INK}"/>')
    # sex binosi (arrasimon tom)
    roof = "M36 200l34-30v30l34-30v30l34-30v30l34-30v30"
    b.append(
        f'<path d="M36 {GROUND}V200h136V{GROUND}" fill="{ASOFT}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(f'<path d="{roof}" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>')
    for row in range(2):
        for col in range(5):
            x, y = 48 + col * 24, 218 + row * 30
            b.append(
                f'<rect x="{x}" y="{y}" width="14" height="18" rx="1" fill="{WHITE}" stroke="{INK}" stroke-width="1.2"/>'
            )
    b.append(
        f'<rect x="88" y="282" width="32" height="36" fill="{INK2}" stroke="{INK}" stroke-width="1.5"/>'
    )
    # kolonnalar
    for x, w, top in ((240, 34, 84), (288, 26, 132)):
        b.append(
            f'<path d="M{x} {GROUND}V{top + w / 2}a{w / 2} {w / 2} 0 0 1 {w} 0V{GROUND}" fill="{ASOFT}" stroke="{INK}" stroke-width="1.5"/>'
        )
        for y in range(int(top + 40), GROUND - 10, 44):
            b.append(f'<path d="M{x - 6} {y}h{w + 12}" stroke="{INK}" stroke-width="2.5"/>')
    # estakada
    b.append(pipe("M172 236H340", width=5))
    b.append(pipe("M172 252H340", width=5, color=TEAL_B))
    b.append(
        f'<path class="ds" d="M176 252H336" stroke="{WHITE}" stroke-width="2" stroke-dasharray="4 8"/>'
    )
    # rezervuarlar
    b.append(
        f'<path d="M340 {GROUND}V238a32 10 0 0 1 64 0V{GROUND}" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(f'<path d="M340 262h64M340 290h64" stroke="{INK}" stroke-opacity=".25"/>')
    b.append(f'<path d="M418 {GROUND}l8-46M458 {GROUND}l-8-46" stroke="{INK}" stroke-width="2"/>')
    b.append(
        f'<circle cx="438" cy="252" r="30" fill="{TEAL_S}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(f'<path d="M408 252h60" stroke="{INK}" stroke-opacity=".3"/>')
    return svg("".join(b), "Sanoat korxonasining tashqi ko'rinishi")


def team():
    b = [grid(), ground()]
    b.append(
        f'<path d="M60 {GROUND}V250h60v-30h50v30h40V{GROUND}" fill="{PAPER}" stroke="{INK}" stroke-opacity=".2" stroke-width="1.5"/>'
    )
    b.append(
        f'<path d="M300 {GROUND}V230h40v-40h30v40h50V{GROUND}" fill="{PAPER}" stroke="{INK}" stroke-opacity=".2" stroke-width="1.5"/>'
    )
    b.append(
        person(
            128,
            GROUND,
            shirt=ACCENT,
            helmet=True,
            vest=True,
            arm_l="M112 202 C104 222 104 236 112 246",
        )
    )
    b.append(
        f'<rect x="100" y="236" width="20" height="26" rx="2" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        person(
            202,
            GROUND,
            shirt=WHITE,
            helmet=False,
            vest=False,
            skin=SKIN2,
            arm_r="M218 202 C228 220 228 232 222 242",
        )
    )
    b.append(
        f'<rect x="212" y="232" width="22" height="30" rx="2" fill="{ASOFT}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(text_lines(217, 241, [12, 9, 12], gap=6, color=ACCENT, width=1.5))
    b.append(person(276, GROUND, shirt=SIGNAL, helmet=True, vest=False, skin=SKIN2))
    b.append(
        person(
            350,
            GROUND,
            shirt=INK2,
            helmet=False,
            vest=False,
            hair="#5a4636",
            arm_r="M366 202 C376 214 376 226 370 236",
        )
    )
    b.append(
        f'<rect x="358" y="226" width="26" height="34" rx="2" fill="{SIGNAL}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        f'<path d="M364 236h14M364 243h10" stroke="{INK}" stroke-width="1.5" stroke-opacity=".6"/>'
    )
    return svg("".join(b), "Mutaxassislar jamoasi")


def gauge_dial():
    cx, cy, r = 240, 300, 200
    b = []
    start, end = math.pi, 0
    for i in range(41):
        a = start + (end - start) * i / 40
        major = i % 5 == 0
        r0, r1 = r, r - (20 if major else 10)
        b.append(
            f'<path d="M{cx + r0 * math.cos(a):.1f} {cy - r0 * math.sin(a):.1f}L{cx + r1 * math.cos(a):.1f} {cy - r1 * math.sin(a):.1f}" '
            f'stroke="{INK}" stroke-opacity="{0.55 if major else 0.3}" stroke-width="{2 if major else 1.2}"/>'
        )
        if major:
            rt = r - 36
            b.append(
                f'<text x="{cx + rt * math.cos(a):.1f}" y="{cy - rt * math.sin(a) + 5:.1f}" text-anchor="middle" '
                f'font-family="Inter, Arial, sans-serif" font-size="14" font-weight="600" fill="{INK}" fill-opacity=".55">{i // 5 * 10}</text>'
            )

    def arc(a0, a1, rr, color, width):
        x0, y0 = cx + rr * math.cos(a0), cy - rr * math.sin(a0)
        x1, y1 = cx + rr * math.cos(a1), cy - rr * math.sin(a1)
        return f'<path d="M{x0:.1f} {y0:.1f}A{rr} {rr} 0 0 1 {x1:.1f} {y1:.1f}" stroke="{color}" stroke-width="{width}"/>'

    b.insert(0, arc(math.pi, math.pi * 0.35, r + 10, "url(#navy)", 6))
    b.insert(1, arc(math.pi * 0.35, math.pi * 0.15, r + 10, SIGNAL, 6))
    b.insert(2, arc(math.pi * 0.15, 0, r + 10, DANGER, 6))
    a = math.pi * 0.42
    b.append(
        anim(
            "nd",
            f'<path d="M{cx} {cy}L{cx + (r - 50) * math.cos(a):.1f} {cy - (r - 50) * math.sin(a):.1f}" stroke="{INK}" stroke-width="4"/>',
            origin=(cx, cy),
        )
    )
    b.append(
        f'<circle cx="{cx}" cy="{cy}" r="12" fill="{INK}"/><circle cx="{cx}" cy="{cy}" r="4" fill="{SIGNAL}"/>'
    )
    return svg("".join(b), "O'lchov asbobi shkalasi")


def qualification():
    """Malaka oshirish: o'sish zinapoyasi, sertifikat ushlagan xodim, kitoblar va kurs kartochkasi."""
    b = [grid(), ground()]
    s = f'stroke="{INK}" stroke-width="1.5"'
    # o'sish zinapoyasi (uch daraja)
    for i, (h, color) in enumerate(((60, ASOFT), (110, SIGNAL), (160, "url(#navy)"))):
        x = 262 + i * 60
        b.append(f'<rect x="{x}" y="{GROUND - h}" width="60" height="{h}" fill="{color}" {s}/>')
        b.append(
            f'<text x="{x + 30}" y="{GROUND - h + 30}" text-anchor="middle" font-family="Inter, Arial, sans-serif" '
            f'font-size="18" font-weight="700" fill="{WHITE if i == 2 else INK}">{i + 1}</text>'
        )
    # yuqori pog'onada medal
    mx, my = 412, GROUND - 160 - 34
    b.append('<g class="fl">')
    b.append(
        f'<path d="M{mx - 8} {my + 10}l-6 22 8-4 6 7 4-22M{mx + 8} {my + 10}l6 22-8-4-6 7-4-22" fill="{SIGNAL}" {s}/>'
    )
    b.append(f'<circle cx="{mx}" cy="{my}" r="16" fill="{SIGNAL}" {s}/>')
    b.append(f'<circle cx="{mx}" cy="{my}" r="9" fill="{WHITE}" {s} stroke-opacity=".6"/>')
    b.append(f'<path d="M{mx - 4} {my}l3 3 5-6" stroke="{TEAL_D}" stroke-width="2"/>')
    b.append("</g>")
    # o'sish o'qi
    b.append(
        f'<path class="ds" d="M262 120C300 116 340 96 372 66" stroke="{SIGNAL}" stroke-width="3" stroke-dasharray="6 6"/>'
    )
    b.append(f'<path d="M360 64l14-2-2 14" stroke="{ACCENT}" stroke-width="3"/>')
    # kitoblar
    for i, (w, color) in enumerate(((84, ACCENT), (76, SIGNAL), (80, ABRIGHT), (70, LINE))):
        y = GROUND - 14 - i * 14
        x = 44 + (i % 2) * 6
        b.append(f'<rect x="{x}" y="{y}" width="{w}" height="14" rx="2" fill="{color}" {s}/>')
        b.append(
            f'<path d="M{x + 8} {y + 7}h{w - 26}" stroke="{WHITE}" stroke-opacity=".7" stroke-width="2"/>'
        )
    # xodim: ikki qo'lida sertifikat
    b.append(
        person(
            196,
            GROUND,
            shirt=ACCENT,
            helmet=False,
            vest=False,
            arm_l="M180 202 C176 214 178 222 186 226",
            arm_r="M212 202 C218 214 216 222 208 226",
        )
    )
    b.append(f'<path d="M196 192l-5 12h10z" fill="{WHITE}" {s}/>')
    b.append(f'<rect x="166" y="212" width="60" height="42" rx="3" fill="{WHITE}" {s}/>')
    b.append(f'<path d="M176 222h40" stroke="{ACCENT}" stroke-width="3"/>')
    b.append(text_lines(176, 231, [32, 26], gap=6, color=LINE, width=3))
    b.append(qr(206, 236, 14, modules=11, seed=3))
    # bitiruvchi shapkasi (boshida)
    b.append(f'<path d="M170 152l26-10 26 10-26 10z" fill="{INK}" {s}/>')
    b.append(f'<path d="M184 157v7c6 3 18 3 24 0v-7" fill="{INK2}" {s}/>')
    b.append(
        f'<path d="M222 152v14" stroke="{SIGNAL}" stroke-width="2"/><circle cx="222" cy="168" r="3" fill="{SIGNAL}"/>'
    )
    # kurs kartochkasi
    b.append('<g class="fl2">')
    b.append(f'<rect x="40" y="48" width="150" height="86" rx="10" fill="{WHITE}" {s}/>')
    b.append(f'<rect x="54" y="62" width="26" height="26" rx="6" fill="{ASOFT}"/>')
    b.append(
        f'<path d="M58 72l9-4 9 4-9 4z" fill="{ACCENT}"/><path d="M62 74v5c3 2 7 2 10 0v-5" stroke="{ACCENT}" stroke-width="1.5"/>'
    )
    b.append(text_lines(90, 68, [70, 48], gap=10, color=LINE, width=4))
    b.append(
        f'<path d="M54 110h122" stroke="{ASOFT}" stroke-width="6"/><path class="gr" d="M54 110h92" stroke="{SIGNAL}" stroke-width="6"/>'
    )
    b.append(
        f'<text x="176" y="126" text-anchor="end" font-family="Inter, Arial, sans-serif" font-size="11" '
        f'font-weight="600" fill="{ACCENT}">75%</text>'
    )
    b.append("</g>")
    return svg("".join(b), "Xodimlar malakasini oshirish va qayta tayyorlash")


def document_audit():
    """Auditor lupa bilan hujjatni tekshirmoqda: stenddagi dalolatnoma, papkalar, nazorat ro'yxati."""
    b = [grid(), ground()]
    s = f'stroke="{INK}" stroke-width="1.5"'
    # stend va hujjat
    b.append(
        f'<path d="M266 248l-12 {GROUND - 248}M414 248l12 {GROUND - 248}" stroke="{INK}" stroke-width="3"/>'
    )
    b.append(f'<rect x="244" y="40" width="192" height="212" rx="6" fill="{LINE}" {s}/>')
    b.append(f'<path d="M258 54H404L422 72V238H258Z" fill="{WHITE}" {s}/>')
    b.append(f'<path d="M404 54V72H422" fill="{LINE}" {s}/>')
    b.append(f'<path d="M272 72h68" stroke="{ACCENT}" stroke-width="5"/>')
    b.append(text_lines(272, 94, [128, 112, 136, 96, 120, 104], gap=13, color=LINE, width=4))
    # jadval
    b.append(
        f'<rect x="272" y="176" width="136" height="30" fill="{ASOFT}" {s} stroke-opacity=".5"/>'
    )
    b.append(f'<path d="M272 191h136M318 176v30M364 176v30" stroke="{INK}" stroke-opacity=".35"/>')
    # imzo va muhr
    b.append(f'<path d="M274 226c8-8 12 4 20-4s10 2 16-2" stroke="{INK}" stroke-width="1.5"/>')
    b.append(f'<path d="M274 230h44" stroke="{INK}" stroke-opacity=".35"/>')
    b.append(
        f'<circle cx="388" cy="222" r="13" stroke="{ACCENT}" stroke-width="2"/>'
        f'<circle cx="388" cy="222" r="8" stroke="{ACCENT}" stroke-opacity=".6"/>'
    )
    # papkalar (yerda)
    for i, color in enumerate((ACCENT, ABRIGHT, LINE, SIGNAL)):
        y = GROUND - 16 - i * 16
        b.append(
            f'<rect x="{44 + i % 2 * 6}" y="{y}" width="78" height="16" rx="2" fill="{color}" {s}/>'
        )
        b.append(
            f'<rect x="{96 + i % 2 * 6}" y="{y + 5}" width="16" height="6" rx="1" fill="{WHITE}" {s}/>'
        )
    # nazorat ro'yxati kartochkasi
    b.append('<g class="fl">')
    b.append(f'<rect x="40" y="48" width="140" height="92" rx="10" fill="{WHITE}" {s}/>')
    b.append(f'<path d="M54 64h52" stroke="{LINE}" stroke-width="4"/>')
    for i, (color, done) in enumerate(((SIGNAL, True), (SIGNAL, True), (ACCENT, False))):
        y = 84 + i * 20
        if done:
            b.append(
                f'<circle cx="60" cy="{y}" r="7" fill="{color}"/>'
                f'<path d="M56.5 {y}l2.5 2.5 4.5-5" stroke="{WHITE}" stroke-width="1.8"/>'
            )
        else:
            b.append(
                f'<circle class="bl" cx="60" cy="{y}" r="6" stroke="{color}" stroke-width="2"/>'
            )
        b.append(f'<path d="M74 {y}h{[84, 70, 78][i]}" stroke="{LINE}" stroke-width="4"/>')
    b.append("</g>")
    # auditor: o'ng qo'lida lupa, chap qo'lida papka
    b.append(
        person(
            190,
            GROUND,
            shirt=ACCENT,
            helmet=False,
            vest=False,
            arm_r="M206 202 C222 196 236 180 246 164",
            arm_l="M174 202 C164 222 164 238 170 250",
        )
    )
    b.append(f'<path d="M190 192l-5 12h10z" fill="{WHITE}" {s}/>')  # yoqa
    b.append(f'<rect x="154" y="240" width="24" height="30" rx="2" fill="{SIGNAL}" {s}/>')
    b.append(f'<path d="M160 248h12M160 255h9" stroke="{INK}" stroke-opacity=".5"/>')
    # lupa: dasta, gardish va kattalashgan matn
    cx, cy, r = 284, 120, 26
    b.append('<g class="sw" style="transform-origin:248px 162px">')
    b.append(f'<path d="M248 162L266 140" stroke="{INK}" stroke-width="8"/>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{WHITE}" fill-opacity=".92"/>')
    b.append(
        f'<path d="M{cx - 14} {cy - 12}h26M{cx - 19} {cy}h36M{cx - 15} {cy + 12}h24" stroke="{INK}" stroke-opacity=".65" stroke-width="5"/>'
    )
    b.append(f'<path d="M{cx - 15} {cy + 12}h12" stroke="{ACCENT}" stroke-width="5"/>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="{INK}" stroke-width="5"/>')
    b.append(f'<path d="M{cx - 14} {cy - 16}a18 18 0 0 1 10-6" stroke="{WHITE}" stroke-width="3"/>')
    b.append("</g>")
    return svg("".join(b), "Auditor lupa bilan hujjatlarni tekshirmoqda")


def boiler():
    """Gorizontal qozon: o'txona, mo'ri, manometr, suv sathi shishasi va inspektor."""
    b = [grid(), ground()]
    # poydevor
    b.append(
        f'<rect x="60" y="296" width="280" height="22" fill="{LINE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    # qozon korpusi
    b.append(
        f'<rect x="72" y="170" width="256" height="126" rx="20" fill="{ASOFT}" stroke="{INK}" stroke-width="1.5"/>'
        f'<path d="M124 170v126M276 170v126" stroke="{INK}" stroke-opacity=".3" stroke-width="1.5"/>'
        f'<path d="M86 186v40" stroke="{WHITE}" stroke-width="3" stroke-opacity=".8"/>'
    )
    # o'txona eshigi va olov
    b.append(f'<circle cx="98" cy="252" r="22" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>')
    b.append(
        f'<path d="M98 268c-10 0-14-8-10-16 2 4 5 5 6 2-1-6 2-12 8-15-1 6 3 8 5 12 3 7-1 17-9 17z" '
        f'fill="url(#flame)" stroke="{INK}" stroke-width="1.5" class="fz"/>'
    )
    # gorelka quvuri
    b.append(pipe("M30 252H74", width=6))
    # mo'ri
    b.append(
        f'<rect x="282" y="58" width="26" height="112" fill="{LINE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        f'<rect x="278" y="52" width="34" height="8" rx="1" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        f'<path class="st" d="M290 42c-6-6 4-10-2-16" stroke="{INK}" stroke-opacity=".35" stroke-width="1.5"/>'
        f'<path class="st" style="animation-delay:1.6s" d="M300 40c-6-6 4-10-2-16" stroke="{INK}" stroke-opacity=".35" stroke-width="1.5"/>'
        f'<circle class="st" style="animation-delay:.8s" cx="296" cy="30" r="7" fill="{WHITE}" stroke="{INK}" stroke-opacity=".2"/>'
    )
    # suv sathi shishasi
    b.append(
        f'<rect x="196" y="190" width="14" height="60" rx="3" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(f'<rect class="fl" x="199" y="218" width="8" height="29" fill="{SIGNAL}"/>')
    b.append(f'<path d="M192 210h22M192 234h22" stroke="{DANGER}" stroke-width="1.5"/>')
    # manometr va saqlash klapani
    b.append(pipe("M160 170V132", width=5))
    b.append(gauge(160, 104, 28, value=0.5))
    b.append(f'<path d="M236 170v-22h14v22" fill="{LINE}" stroke="{INK}" stroke-width="1.5"/>')
    b.append(
        f'<path d="M230 148h26M234 140h18v8h-18z" fill="{SIGNAL}" stroke="{INK}" stroke-width="1.5"/>'
    )
    # inspektor planshet bilan
    b.append(
        person(
            400,
            GROUND,
            arm_l=f"M384 {GROUND - 116} L366 {GROUND - 92} L376 {GROUND - 78}",
            arm_r=f"M416 {GROUND - 116} L426 {GROUND - 76}",
        )
    )
    b.append(
        f'<rect x="352" y="{GROUND - 108}" width="30" height="40" rx="2" fill="{WHITE}" stroke="{INK}" stroke-width="1.5" '
        f'transform="rotate(-12 367 {GROUND - 88})"/>'
    )
    b.append(
        f'<path class="bl" d="M360 {GROUND - 96}l5 5 9-11" stroke="{TEAL_D}" stroke-width="2.5" transform="rotate(-12 367 {GROUND - 88})"/>'
    )
    return svg("".join(b), "Bug' qozoni, mo'ri, manometr va inspektor")


def crane():
    """Minorali kran: panjarali ustun, strela, qarshi yuk, ilmoqda sinov yuki va inspektor."""
    b = [grid(), ground()]
    mast_x, mast_w, top = 150, 28, 70
    # poydevor
    b.append(
        f'<rect x="{mast_x - 24}" y="{GROUND - 16}" width="{mast_w + 48}" height="16" fill="{LINE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    # ustun (panjara)
    b.append(
        f'<rect x="{mast_x}" y="{top}" width="{mast_w}" height="{GROUND - 16 - top}" fill="none" stroke="{INK}" stroke-width="1.5"/>'
    )
    zig = []
    y, left = top, True
    while y < GROUND - 16:
        ny = min(y + 22, GROUND - 16)
        x0, x1 = (mast_x, mast_x + mast_w) if left else (mast_x + mast_w, mast_x)
        zig.append(f"M{x0} {y}L{x1} {ny}")
        y, left = ny, not left
    b.append(f'<path d="{"".join(zig)}" stroke="{SIGNAL}" stroke-width="2"/>')
    # kabina
    b.append(
        f'<rect x="{mast_x + mast_w}" y="{top + 8}" width="24" height="22" rx="2" fill="{ASOFT}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        f'<rect x="{mast_x + mast_w + 6}" y="{top + 13}" width="12" height="9" fill="{WHITE}" stroke="{INK}" stroke-width="1"/>'
    )
    # strela va qarshi strela
    jib_y = top - 14
    b.append(
        f'<rect x="60" y="{jib_y}" width="380" height="14" fill="none" stroke="{INK}" stroke-width="1.5"/>'
    )
    jz = "".join(
        f"M{x} {jib_y + 14}L{x + 10} {jib_y}L{x + 20} {jib_y + 14}" for x in range(60, 440, 20)
    )
    b.append(f'<path d="{jz}" stroke="{SIGNAL}" stroke-width="1.5"/>')
    # cho'qqi va arqonlar
    b.append(
        f'<path d="M{mast_x} {jib_y}L{mast_x + mast_w / 2} {jib_y - 36}L{mast_x + mast_w} {jib_y}" fill="none" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(
        f'<path d="M{mast_x + mast_w / 2} {jib_y - 36}L430 {jib_y}M{mast_x + mast_w / 2} {jib_y - 36}L70 {jib_y}" stroke="{INK}" stroke-opacity=".5"/>'
    )
    # qarshi yuk
    b.append(
        f'<rect x="64" y="{jib_y + 14}" width="40" height="26" fill="{INK2}" stroke="{INK}" stroke-width="1.5"/>'
    )
    # aravacha, tros, ilmoq
    hx = 350
    b.append(
        f'<rect x="{hx - 10}" y="{jib_y + 14}" width="20" height="8" fill="{WHITE}" stroke="{INK}" stroke-width="1.5"/>'
    )
    load_top = 214
    b.append(f'<g class="sw" style="transform-origin:{hx}px {jib_y + 22}px">')
    b.append(
        f'<path d="M{hx - 3} {jib_y + 22}V{load_top - 30}M{hx + 3} {jib_y + 22}V{load_top - 30}" stroke="{INK}" stroke-width="1.2"/>'
    )
    b.append(
        f'<rect x="{hx - 9}" y="{load_top - 32}" width="18" height="12" rx="2" fill="{SIGNAL}" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(f'<path d="M{hx} {load_top - 20}v6a6 6 0 1 1-6 6" stroke="{INK}" stroke-width="2.5"/>')
    b.append(
        f'<path d="M{hx} {load_top - 8}L{hx - 30} {load_top}M{hx} {load_top - 8}L{hx + 30} {load_top}" stroke="{INK}" stroke-width="1.2"/>'
    )
    # sinov yuki
    b.append(
        f'<rect x="{hx - 36}" y="{load_top}" width="72" height="44" rx="3" fill="url(#navy)" stroke="{INK}" stroke-width="1.5"/>'
    )
    b.append(f'<path d="M{hx - 36} {load_top + 14}h72" stroke="{ACCENT_D}" stroke-width="1.5"/>')
    b.append(
        f'<rect x="{hx - 16}" y="{load_top + 20}" width="32" height="16" rx="2" fill="{WHITE}" stroke="{INK}" stroke-width="1"/>'
    )
    b.append(text_lines(hx - 11, load_top + 25, [22, 14], gap=6, color=INK, width=1.5))
    b.append("</g>")
    # balandlik o'lchovi
    b.append(
        f'<path d="M{hx + 52} {load_top + 44}V{GROUND}M{hx + 46} {load_top + 44}h12M{hx + 46} {GROUND}h12" stroke="{SIGNAL}" stroke-width="1.5" stroke-dasharray="3 3" class="ds"/>'
    )
    # inspektor
    b.append(person(250, GROUND, arm_r=f"M266 {GROUND - 116} L292 {GROUND - 148}"))
    return svg("".join(b), "Minorali kran, sinov yuki va inspektor")


DRAWINGS = {
    "inspector-column": inspector_column,
    "pressure-vessel": pressure_vessel,
    "classroom": classroom,
    "certificate-qr": certificate_qr,
    "factory": factory,
    "team": team,
    "gauge-dial": gauge_dial,
    "document-audit": document_audit,
    "qualification": qualification,
    "boiler": boiler,
    "crane": crane,
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in DRAWINGS.items():
        (OUT / f"{name}.svg").write_text(fn(), encoding="utf-8", newline="\n")
    print(f"{len(DRAWINGS)} ta illyustratsiya yaratildi: {OUT}")


if __name__ == "__main__":
    main()
