"""static/illustrations/*.svg ni yaratadi: Microsoft Fluent Emoji 3D figuralaridan yig'ilgan jonli sahnalar.

Figuralar: scripts/fluent/*.webp (Microsoft Fluent Emoji, MIT litsenziya: scripts/fluent/LICENSE).
Har bir sahna 480x360: ikki rangli fon (logo ko'ki + to'q sariq), 3D figuralar, kichik ma'lumot
kartochkalari va CSS animatsiyalar (suzish, chayqalish, aylanish, "nafas olish"). Rasmlar SVG ichiga
data-URI bo'lib joylanadi, shuning uchun <img> ichida ham ko'rinadi va harakatlanadi.
"Harakatni kamaytirish" yoqilgan bo'lsa animatsiya to'xtaydi.

    python scripts/draw_illustrations.py
"""

import base64
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "static" / "illustrations"
ASSETS = Path(__file__).resolve().parent / "fluent"

INK = "#16223A"
ACCENT = "#244579"
ACCENT_D = "#1B3560"
ASOFT = "#E7EDF6"
LINE = "#D6DDE8"
WHITE = "#FFFFFF"
# Ikkinchi brend rangi: to'q sariq (frontend/main.css dagi --color-signal bilan bir xil)
WARM = "#F97316"
WARM_D = "#C2410C"
WARM_S = "#FFEDD5"
WARM_B = "#FDBA74"
OK = "#2E7D4F"
DANGER = "#B3261E"

W, H = 480, 360
GROUND = 318
FONT = 'font-family="Inter, Arial, sans-serif"'

STYLE = """<style>
@media (prefers-reduced-motion: no-preference) {
.fl{animation:fl 6s ease-in-out infinite}
.fl2{animation:fl 7.5s ease-in-out -2.5s infinite}
.fl3{animation:fl 5s ease-in-out -1.2s infinite}
.br{animation:br 4.2s ease-in-out infinite;transform-box:fill-box;transform-origin:50% 100%}
.nd{animation:nd 3.4s ease-in-out infinite}
.sw{animation:sw 4s ease-in-out infinite}
.bl{animation:bl 2.4s ease-in-out infinite}
.sc{animation:sc 2.8s ease-in-out infinite}
.sp{animation:sp 10s linear infinite;transform-box:fill-box;transform-origin:center}
.pp{animation:pp 3s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
.fz{animation:fz 1.1s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:50% 100%}
.tw{animation:tw 3s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
.ds{animation:ds 1.4s linear infinite}
.gr{animation:gr 4s ease-in-out infinite;transform-box:fill-box;transform-origin:0 50%}
.sh{animation:sh 6s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
}
@keyframes fl{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}
@keyframes br{0%,100%{transform:scale(1,1)}50%{transform:scale(1.012,.985)}}
@keyframes nd{0%,100%{transform:rotate(-16deg)}45%{transform:rotate(12deg)}60%{transform:rotate(7deg)}}
@keyframes sw{0%,100%{transform:rotate(-5deg)}50%{transform:rotate(5deg)}}
@keyframes bl{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes sc{0%,100%{transform:translateY(-18px)}50%{transform:translateY(20px)}}
@keyframes sp{to{transform:rotate(360deg)}}
@keyframes pp{0%,100%{transform:scale(1)}50%{transform:scale(1.1)}}
@keyframes fz{from{transform:scale(.94,.92)}to{transform:scale(1.04,1.08)}}
@keyframes tw{0%,100%{transform:scale(.4);opacity:0}50%{transform:scale(1);opacity:1}}
@keyframes ds{to{stroke-dashoffset:-24}}
@keyframes gr{0%,100%{transform:scaleX(.55)}50%{transform:scaleX(1)}}
@keyframes sh{0%,100%{transform:scaleX(1);opacity:.16}50%{transform:scaleX(.86);opacity:.1}}
</style>"""

DEFS = (
    "<defs>"
    f'<radialGradient id="blob" cx="50%" cy="45%" r="60%"><stop offset="0" stop-color="{WARM_S}"/>'
    f'<stop offset=".5" stop-color="{ASOFT}" stop-opacity=".95"/><stop offset="1" stop-color="{ASOFT}" stop-opacity="0"/></radialGradient>'
    f'<radialGradient id="sun" cx="40%" cy="35%" r="70%"><stop offset="0" stop-color="{WARM_B}" stop-opacity=".55"/>'
    f'<stop offset="1" stop-color="{WARM_S}" stop-opacity=".2"/></radialGradient>'
    f'<radialGradient id="halo" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".95"/>'
    f'<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></radialGradient>'
    f'<linearGradient id="floor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#D9E3F0"/><stop offset="1" stop-color="#D9E3F0" stop-opacity="0"/></linearGradient>'
    f'<linearGradient id="navy" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3A6BB5"/><stop offset="1" stop-color="{ACCENT_D}"/></linearGradient>'
    f'<linearGradient id="warm" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{WARM_B}"/><stop offset="1" stop-color="{WARM}"/></linearGradient>'
    '<filter id="sh" x="-20%" y="-20%" width="140%" height="160%">'
    '<feDropShadow dx="0" dy="8" stdDeviation="8" flood-color="#244579" flood-opacity=".2"/></filter>'
    "</defs>"
)

_cache: dict[str, str] = {}


def asset(name: str) -> str:
    if name not in _cache:
        data = (ASSETS / f"{name}.webp").read_bytes()
        _cache[name] = "data:image/webp;base64," + base64.b64encode(data).decode()
    return _cache[name]


def fig(name, x, y, size, cls="", delay=0.0, origin=None, shadow=True, flip=False):
    """3D figura. (x, y): pastki o'rta nuqta (oyoq/taglik). cls: animatsiya klassi."""
    left, top = x - size / 2, y - size
    style = []
    if delay:
        style.append(f"animation-delay:{delay}s")
    if origin:
        style.append(f"transform-origin:{origin[0]}px {origin[1]}px")
    st = f' style="{";".join(style)}"' if style else ""
    img = (
        f'<image href="{asset(name)}" x="{left:.0f}" y="{top:.0f}" width="{size}" height="{size}"/>'
    )
    if flip:
        img = f'<g transform="translate({2 * x:.0f} 0) scale(-1 1)">{img}</g>'
    out = ""
    if shadow:
        out += (
            f'<ellipse class="sh" cx="{x}" cy="{y + 2}" rx="{size * 0.32:.0f}" ry="{max(4, size * 0.04):.0f}" '
            f'fill="{INK}" fill-opacity=".16"{st if cls else ""}/>'
        )
    return out + (f'<g class="{cls}"{st}>{img}</g>' if cls else img)


def sparkle(x, y, r=6, delay=0.0, color=WARM):
    d = f"M{x} {y - r}Q{x} {y} {x + r} {y}Q{x} {y} {x} {y + r}Q{x} {y} {x - r} {y}Q{x} {y} {x} {y - r}z"
    return f'<path class="tw" style="animation-delay:{delay}s" d="{d}" fill="{color}"/>'


def card(x, y, w, h, body, cls="fl", delay=0.0):
    """Oq ma'lumot kartochkasi (soya bilan), sekin suzadi."""
    st = f' style="animation-delay:{delay}s"' if delay else ""
    return (
        f'<g class="{cls}"{st}><rect filter="url(#sh)" x="{x}" y="{y}" width="{w}" height="{h}" rx="12" '
        f'fill="{WHITE}"/>{body}</g>'
    )


def check(cx, cy, r=8, color=OK):
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}"/>'
        f'<path d="M{cx - r * 0.45:.1f} {cy}l{r * 0.32:.1f} {r * 0.32:.1f} {r * 0.58:.1f}-{r * 0.65:.1f}" '
        f'stroke="{WHITE}" stroke-width="{r * 0.24:.1f}"/>'
    )


def bars(x, y, widths, gap=10, color=LINE, width=4):
    return "".join(
        f'<path d="M{x} {y + i * gap}h{w}" stroke="{color}" stroke-width="{width}"/>'
        for i, w in enumerate(widths)
    )


def backdrop(sun=(360, 118), dots=(352, 26)):
    """Fon: yumshoq dog', to'q sariq "quyosh", nuqtali naqsh va pol."""
    dx, dy = dots
    pts = "".join(
        f'<circle cx="{x}" cy="{y}" r="1.6"/>'
        for x in range(dx, dx + 100, 14)
        for y in range(dy, dy + 70, 14)
    )
    return (
        f'<ellipse cx="{W / 2}" cy="{H / 2 - 10}" rx="{W / 2 - 10}" ry="{H / 2 - 20}" fill="url(#blob)"/>'
        f'<circle cx="{sun[0]}" cy="{sun[1]}" r="86" fill="url(#sun)"/>'
        f'<g fill="{ACCENT}" fill-opacity=".14">{pts}</g>'
        f'<rect x="16" y="{GROUND}" width="{W - 32}" height="{H - GROUND - 8}" rx="14" fill="url(#floor)"/>'
        f'<path d="M24 {GROUND}H{W - 24}" stroke="#B9C8DC" stroke-width="2.5"/>'
        f'<path d="M54 {GROUND + 14}h40M144 {GROUND + 14}h18M{W - 114} {GROUND + 14}h50" stroke="#C9D6E7" stroke-width="3"/>'
    )


def svg(body: str, title: str, sparkles=((52, 40, 0), (440, 70, 1.2), (420, 250, 2.1))) -> str:
    deco = "".join(sparkle(x, y, 6, d) for x, y, d in sparkles)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'fill="none" stroke-linejoin="round" stroke-linecap="round">\n'
        f"<title>{title}</title>\n{STYLE}\n{DEFS}\n{body}\n{deco}\n</svg>\n"
    )


def gauge(cx, cy, r, value=0.6):
    """Manometr (vektor): oq yuz, ko'k/to'q sariq/qizil zona, tebranuvchi strelka."""
    start, end = math.radians(225), math.radians(-45)

    def arc(a0, a1, rr, color, width):
        x0, y0 = cx + rr * math.cos(a0), cy - rr * math.sin(a0)
        x1, y1 = cx + rr * math.cos(a1), cy - rr * math.sin(a1)
        large = 1 if abs(a0 - a1) > math.pi else 0
        return f'<path d="M{x0:.1f} {y0:.1f}A{rr} {rr} 0 {large} 1 {x1:.1f} {y1:.1f}" stroke="{color}" stroke-width="{width}"/>'

    span = end - start
    parts = [
        f'<circle filter="url(#sh)" cx="{cx}" cy="{cy}" r="{r + 6}" fill="url(#navy)"/>',
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{WHITE}"/>',
        arc(start, start + span * 0.6, r - 6, ACCENT, 4),
        arc(start + span * 0.6, start + span * 0.85, r - 6, WARM, 4),
        arc(start + span * 0.85, end, r - 6, DANGER, 4),
    ]
    for i in range(9):
        a = start + span * i / 8
        r0, r1 = r - 11, r - (17 if i % 2 == 0 else 14)
        parts.append(
            f'<path d="M{cx + r0 * math.cos(a):.1f} {cy - r0 * math.sin(a):.1f}L{cx + r1 * math.cos(a):.1f} {cy - r1 * math.sin(a):.1f}" '
            f'stroke="{INK}" stroke-opacity=".55" stroke-width="1.5"/>'
        )
    a = start + span * value
    parts.append(
        f'<g class="nd" style="transform-origin:{cx}px {cy}px"><path d="M{cx} {cy}L{cx + (r - 16) * math.cos(a):.1f} '
        f'{cy - (r - 16) * math.sin(a):.1f}" stroke="{INK}" stroke-width="3"/></g>'
        f'<circle cx="{cx}" cy="{cy}" r="4.5" fill="{WARM}"/>'
    )
    return "".join(parts)


def qr(x, y, size, modules=21, seed=7, color=INK):
    """QR ko'rinishidagi naqsh (haqiqiy kod emas)."""
    rnd = random.Random(seed)  # noqa: S311 - faqat bezak naqshi
    m = size / modules
    reserved = {
        (fx + i, fy + j)
        for fx, fy in ((0, 0), (modules - 7, 0), (0, modules - 7))
        for i in range(-1, 8)
        for j in range(-1, 8)
    }
    cells = [
        f"M{x + i * m:.1f} {y + j * m:.1f}h{m:.1f}v{m:.1f}h-{m:.1f}z"
        for i in range(modules)
        for j in range(modules)
        if (i, j) not in reserved and rnd.random() < 0.48
    ]
    out = f'<rect x="{x - m:.1f}" y="{y - m:.1f}" width="{size + 2 * m:.1f}" height="{size + 2 * m:.1f}" rx="3" fill="{WHITE}"/>'
    out += f'<path d="{"".join(cells)}" fill="{color}"/>'
    for fx, fy in ((0, 0), (modules - 7, 0), (0, modules - 7)):
        out += (
            f'<rect x="{x + fx * m:.1f}" y="{y + fy * m:.1f}" width="{7 * m:.1f}" height="{7 * m:.1f}" rx="2" fill="{color}"/>'
            f'<rect x="{x + (fx + 1) * m:.1f}" y="{y + (fy + 1) * m:.1f}" width="{5 * m:.1f}" height="{5 * m:.1f}" fill="{WHITE}"/>'
            f'<rect x="{x + (fx + 2) * m:.1f}" y="{y + (fy + 2) * m:.1f}" width="{3 * m:.1f}" height="{3 * m:.1f}" fill="{color}"/>'
        )
    return out


def readout(x, y, value, unit, label_w=48, delay=0.0):
    """O'lchov natijasi kartochkasi: "12,4 mm" va o'sib-kamayuvchi chiziq."""
    body = (
        f'<path d="M{x + 14} {y + 18}h{label_w}" stroke="{LINE}" stroke-width="4"/>'
        f'<text x="{x + 14}" y="{y + 50}" {FONT} font-size="24" font-weight="800" fill="{INK}">{value}</text>'
        f'<text x="{x + 14 + len(value) * 13 + 6}" y="{y + 50}" {FONT} font-size="12" font-weight="700" fill="{ACCENT}">{unit}</text>'
        f'<path d="M{x + 14} {y + 62}h112" stroke="{ASOFT}" stroke-width="5"/>'
        f'<path class="gr" d="M{x + 14} {y + 62}h80" stroke="{WARM}" stroke-width="5"/>'
        + check(x + 124, y + 20, 8)
    )
    return card(x, y, 140, 78, body, delay=delay)


def checklist(x, y, rows=(True, True, False), delay=0.0):
    body = bars(x + 14, y + 18, [52], color=LINE, width=4)
    for i, done in enumerate(rows):
        cy = y + 38 + i * 20
        if done:
            body += check(x + 21, cy, 7)
        else:
            body += f'<circle class="bl" cx="{x + 21}" cy="{cy}" r="6" stroke="{WARM}" stroke-width="2"/>'
        body += f'<path d="M{x + 36} {cy}h{[84, 70, 78][i]}" stroke="{LINE}" stroke-width="4"/>'
    return card(x, y, 140, 38 + len(rows) * 20, body, delay=delay)


# --- Sahnalar ------------------------------------------------------------------------------------
def inspector_column():
    b = [backdrop()]
    b.append(fig("oil-drum", 392, GROUND, 150, cls="br", delay=-1))
    b.append(fig("ladder", 300, GROUND, 120, shadow=False))
    b.append(
        f'<path class="ds" d="M196 150L250 206" stroke="{WARM}" stroke-width="2" stroke-dasharray="4 5"/>'
    )
    b.append(fig("man-construction-worker", 180, GROUND, 190, cls="br"))
    b.append(
        fig("magnifying-glass-tilted-left", 268, 238, 70, cls="sw", origin=(268, 238), shadow=False)
    )
    b.append(readout(36, 54, "12,4", "mm"))
    b.append(fig("check-mark-button", 430, 150, 46, cls="pp", shadow=False))
    return svg("".join(b), "Inspektor uskunani o'lchov asbobi bilan tekshirmoqda")


def pressure_vessel():
    b = [backdrop(sun=(330, 120))]
    b.append(fig("oil-drum", 150, GROUND, 170, cls="br"))
    b.append(fig("fire-extinguisher", 300, GROUND, 150, cls="br", delay=-1.5))
    b.append(
        '<path d="M150 160V118" stroke="#9FB1C9" stroke-width="9"/><path d="M150 160V118" stroke="#E6ECF4" stroke-width="5"/>'
    )
    b.append(f'<g class="fl3">{gauge(150, 86, 34, 0.55)}</g>')
    b.append(
        f'<path class="ds" d="M210 286C250 286 250 300 262 300" stroke="{WARM}" stroke-width="3" stroke-dasharray="5 7"/>'
    )
    b.append(fig("thermometer", 404, 230, 74, cls="fl2", shadow=False))
    b.append(fig("check-mark-button", 400, 300, 40, cls="pp", shadow=False))
    return svg("".join(b), "Bosim ostida ishlaydigan idish, manometr va ballon")


def boiler():
    """Qozon: ko'k korpus, o'txona oynasida olov, mo'ri va tutun, manometr, mexanik."""
    b = [backdrop(sun=(120, 110), dots=(40, 30))]
    body = (
        f'<rect x="206" y="70" width="30" height="110" rx="6" fill="#B4C3D6"/>'
        f'<rect x="200" y="62" width="42" height="12" rx="4" fill="{ACCENT_D}"/>'
        f'<rect filter="url(#sh)" x="56" y="170" width="236" height="140" rx="28" fill="url(#navy)"/>'
        f'<path d="M86 186v40" stroke="{WHITE}" stroke-opacity=".35" stroke-width="6"/>'
        f'<rect x="56" y="300" width="236" height="16" rx="6" fill="{ACCENT_D}"/>'
        f'<circle cx="126" cy="246" r="38" fill="{INK}"/><circle cx="126" cy="246" r="31" fill="url(#warm)" fill-opacity=".35"/>'
        f'<rect x="214" y="200" width="16" height="64" rx="6" fill="{WHITE}" fill-opacity=".9"/>'
        f'<rect class="fl" x="218" y="226" width="8" height="34" rx="3" fill="{WARM}"/>'
    )
    b.append(body)
    b.append(fig("fire", 126, 274, 56, cls="fz", shadow=False))
    b.append(
        "".join(
            f'<circle class="fl" style="animation-delay:{i * 1.5}s" cx="{216 + i * 14}" cy="{46 - i * 10}" r="{8 + i * 3}" '
            f'fill="{WHITE}" fill-opacity=".9"/>'
            for i in range(3)
        )
    )
    b.append('<path d="M150 170V140" stroke="#9FB1C9" stroke-width="8"/>')
    b.append(f'<g class="fl3">{gauge(150, 112, 28, 0.5)}</g>')
    b.append(fig("man-mechanic", 386, GROUND, 180, cls="br", delay=-2))
    b.append(fig("clipboard", 318, 300, 60, cls="fl2", shadow=False))
    return svg(
        "".join(b),
        "Bug' qozoni, o'txona, manometr va mexanik",
        sparkles=((440, 40, 0), (36, 150, 1.4), (300, 40, 2.2)),
    )


def crane():
    b = [backdrop(sun=(370, 110))]
    b.append(fig("building-construction", 170, GROUND, 260))
    tag = (
        f'<text x="384" y="94" {FONT} font-size="11" font-weight="700" fill="{ACCENT}">SINOV YUKI</text>'
        f'<text x="384" y="122" {FONT} font-size="24" font-weight="800" fill="{INK}">5 t</text>'
        f'<path d="M384 136h70" stroke="{ASOFT}" stroke-width="5"/><path class="gr" d="M384 136h52" stroke="{WARM}" stroke-width="5"/>'
    )
    b.append(card(370, 74, 98, 76, tag, cls="fl3"))
    b.append(fig("man-construction-worker", 400, GROUND, 150, cls="br", delay=-1))
    b.append(fig("warning", 300, GROUND, 56, cls="pp"))
    return svg("".join(b), "Kran, sinov yuki va inspektor")


def classroom():
    b = [backdrop(sun=(390, 100))]
    board = (
        f'<rect filter="url(#sh)" x="150" y="34" width="300" height="150" rx="14" fill="{WHITE}"/>'
        f'<path d="M172 60h90" stroke="{ACCENT}" stroke-width="6"/>'
        + bars(172, 84, [140, 112, 128], gap=16, color=LINE, width=5)
        + check(400, 70, 9)
        + check(400, 100, 9)
        + f'<circle class="bl" cx="400" cy="130" r="8" stroke="{WARM}" stroke-width="2.5"/>'
    )
    b.append(board)
    b.append(fig("light-bulb", 330, 168, 56, cls="fl2", shadow=False))
    b.append(fig("man-teacher", 96, GROUND, 190, cls="br"))
    b.append(fig("woman-student", 250, GROUND, 120, cls="br", delay=-1.2))
    b.append(fig("man-student", 350, GROUND, 120, cls="br", delay=-2.4))
    b.append(fig("books", 440, GROUND, 64))
    return svg("".join(b), "O'quv xonasida mehnat muhofazasi bo'yicha dars")


def certificate_qr():
    b = [backdrop(sun=(110, 110), dots=(36, 30))]
    sheet = (
        f'<rect filter="url(#sh)" x="56" y="40" width="210" height="270" rx="14" fill="{WHITE}"/>'
        f'<rect x="68" y="52" width="186" height="246" rx="8" stroke="{ACCENT}" stroke-width="1.2" stroke-dasharray="2 3"/>'
        f'<path d="M100 92h122" stroke="{INK}" stroke-width="6"/><path d="M118 108h86" stroke="{WARM}" stroke-width="4"/>'
        + bars(84, 132, [154, 126, 146, 110], gap=14)
        + f'<path d="M86 262c10-14 18 6 26-4s10-12 18 2" stroke="{INK}" stroke-width="1.5"/>'
        + qr(196, 240, 48, seed=11)
    )
    b.append(f'<g class="fl2">{sheet}</g>')
    b.append(fig("rosette", 110, 250, 70, cls="sw", origin=(110, 190), shadow=False))
    screen = (
        fig("mobile-phone", 350, GROUND, 230, shadow=False)
        + f'<rect x="282" y="120" width="122" height="170" rx="12" fill="{WHITE}"/>'
        + qr(311, 140, 60, seed=11)
        + f'<path d="M298 150v-10h10M374 140h10v10M384 206v10h-10M308 216h-10v-10" stroke="{ACCENT}" stroke-width="3"/>'
        + f'<g class="sc" style="transform-origin:0 0"><rect x="298" y="174" width="86" height="4" rx="2" fill="{WARM}"/></g>'
        + f'<rect x="298" y="232" width="86" height="40" rx="10" fill="{WARM_S}"/>'
        + check(316, 252, 10)
        + f'<path d="M332 246h40M332 258h28" stroke="{WARM_D}" stroke-width="3" stroke-opacity=".7"/>'
    )
    b.append(
        f'<ellipse class="sh" cx="350" cy="{GROUND + 2}" rx="70" ry="8" fill="{INK}" fill-opacity=".16"/>'
    )
    b.append(f'<g class="fl3">{screen}</g>')
    b.append(fig("check-mark-button", 420, 140, 54, cls="pp", shadow=False))
    return svg("".join(b), "QR kodli sertifikat va uni telefonda tekshirish")


def factory():
    b = [backdrop(sun=(380, 110))]
    b.append(fig("factory", 180, GROUND, 230))
    b.append(
        "".join(
            f'<circle class="fl" style="animation-delay:{i * 1.4}s" cx="{150 + i * 22}" cy="{70 - i * 10}" r="{9 + i * 3}" '
            f'fill="{WHITE}" fill-opacity=".85"/>'
            for i in range(3)
        )
    )
    b.append(fig("articulated-lorry", 380, GROUND, 140, cls="br", delay=-1))
    b.append(fig("gear", 420, 150, 64, cls="sp", shadow=False))
    b.append(fig("nut-and-bolt", 360, 120, 40, cls="fl2", shadow=False))
    return svg("".join(b), "Sanoat korxonasi")


def team():
    b = [backdrop(sun=(240, 110), dots=(200, 24))]
    people = (
        ("woman-construction-worker", 90),
        ("man-office-worker", 190),
        ("man-mechanic", 290),
        ("woman-factory-worker", 390),
    )
    for i, (name, x) in enumerate(people):
        b.append(fig(name, x, GROUND, 150, cls="br", delay=-i * 1.1))
    b.append(fig("shield", 240, 96, 60, cls="fl", shadow=False))
    return svg("".join(b), "Mutaxassislar jamoasi")


def gauge_dial():
    cx, cy, r = 240, 300, 200
    b = [
        f'<ellipse cx="{W / 2}" cy="{H / 2}" rx="{W / 2 - 10}" ry="{H / 2 - 10}" fill="url(#blob)"/>'
    ]
    start, end = math.pi, 0

    def arc(a0, a1, rr, color, width):
        x0, y0 = cx + rr * math.cos(a0), cy - rr * math.sin(a0)
        x1, y1 = cx + rr * math.cos(a1), cy - rr * math.sin(a1)
        return f'<path d="M{x0:.1f} {y0:.1f}A{rr} {rr} 0 0 1 {x1:.1f} {y1:.1f}" stroke="{color}" stroke-width="{width}"/>'

    b.append(arc(math.pi, math.pi * 0.35, r + 10, "url(#navy)", 8))
    b.append(arc(math.pi * 0.35, math.pi * 0.15, r + 10, WARM, 8))
    b.append(arc(math.pi * 0.15, 0, r + 10, DANGER, 8))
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
                f'{FONT} font-size="14" font-weight="600" fill="{INK}" fill-opacity=".55">{i // 5 * 10}</text>'
            )
    a = math.pi * 0.42
    b.append(
        f'<g class="nd" style="transform-origin:{cx}px {cy}px"><path d="M{cx} {cy}L{cx + (r - 50) * math.cos(a):.1f} '
        f'{cy - (r - 50) * math.sin(a):.1f}" stroke="{INK}" stroke-width="5"/></g>'
        f'<circle cx="{cx}" cy="{cy}" r="13" fill="{INK}"/><circle cx="{cx}" cy="{cy}" r="5" fill="{WARM}"/>'
    )
    return svg("".join(b), "O'lchov asbobi shkalasi", sparkles=())


def qualification():
    b = [backdrop(sun=(380, 100))]
    steps = ((60, "#DCE5F1", INK), (110, "url(#warm)", WHITE), (160, "url(#navy)", WHITE))
    for i, (h, color, text) in enumerate(steps):
        x = 262 + i * 60
        b.append(
            f'<rect filter="url(#sh)" x="{x}" y="{GROUND - h}" width="56" height="{h}" rx="8" fill="{color}"/>'
            f'<text x="{x + 28}" y="{GROUND - h + 30}" text-anchor="middle" {FONT} font-size="18" font-weight="800" fill="{text}">{i + 1}</text>'
        )
    b.append(fig("trophy", 410, GROUND - 162, 70, cls="fl", shadow=False))
    b.append(
        f'<path class="ds" d="M262 140C300 136 330 116 356 86" stroke="{WARM}" stroke-width="3" stroke-dasharray="6 6"/>'
    )
    b.append(fig("woman-student", 170, GROUND, 190, cls="br"))
    b.append(fig("graduation-cap", 100, 140, 62, cls="fl2", shadow=False))
    b.append(fig("books", 60, GROUND, 74))
    course = (
        f'<rect x="54" y="62" width="26" height="26" rx="7" fill="{ASOFT}"/>'
        f'<path d="M58 72l9-4 9 4-9 4z" fill="{ACCENT}"/>'
        + bars(90, 68, [64, 44], gap=10)
        + f'<path d="M54 110h120" stroke="{ASOFT}" stroke-width="6"/>'
        f'<path class="gr" d="M54 110h92" stroke="{WARM}" stroke-width="6"/>'
        f'<text x="174" y="126" text-anchor="end" {FONT} font-size="11" font-weight="700" fill="{ACCENT}">75%</text>'
    )
    b.append(card(40, 48, 148, 88, course, cls="fl3"))
    return svg("".join(b), "Xodimlar malakasini oshirish va qayta tayyorlash")


def document_audit():
    b = [backdrop(sun=(370, 110))]
    doc = (
        f'<rect filter="url(#sh)" x="250" y="40" width="190" height="230" rx="14" fill="{WHITE}"/>'
        f'<path d="M272 70h70" stroke="{ACCENT}" stroke-width="6"/>'
        + bars(272, 94, [140, 120, 146, 100, 128], gap=14)
        + f'<rect x="272" y="170" width="146" height="34" rx="6" fill="{ASOFT}"/>'
        f'<path d="M272 187h146M320 170v34M370 170v34" stroke="#B9C8DC"/>'
        f'<path d="M274 236c8-8 12 4 20-4s10 2 16-2" stroke="{INK}" stroke-width="1.5"/>'
        f'<circle cx="400" cy="232" r="14" stroke="{WARM}" stroke-width="2.5"/>'
    )
    b.append(f'<g class="fl2">{doc}</g>')
    b.append(
        fig(
            "magnifying-glass-tilted-left", 300, 170, 100, cls="sw", origin=(330, 160), shadow=False
        )
    )
    b.append(fig("man-office-worker", 160, GROUND, 190, cls="br"))
    b.append(checklist(36, 52, delay=-1))
    b.append(fig("bar-chart", 440, GROUND, 56))
    return svg("".join(b), "Auditor lupa bilan hujjatlarni tekshirmoqda")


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
