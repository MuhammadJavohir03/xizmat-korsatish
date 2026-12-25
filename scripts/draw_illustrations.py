"""static/illustrations/*.svg ni yaratadi: izometrik uslubdagi jonli sahnalar.

Uslub: izometrik "orolcha" (platforma) ustida uskuna va odamlar, ikki rang (logo ko'ki + to'q sariq),
kontursiz yuzalar, uch xil yorug'lik soyasi. SVG ichida <style> yoki style="" yo'q (sayt CSP'si ruxsat
bermaydi): animatsiyalar frontend/illustrations.css da, SVG faqat klasslar beradi.

Rasm sahifaga ichki (inline) joylanadi ({% illustration %} tegi), shuning uchun kursorni "sezadi":
- tinch holatda sekin harakat (nafas olish, tebranish, tutun);
- kursor kartochkaga borganda sahna o'ynaydi (kran yukni tushiradi, inspektor tekshiradi, keyin
  "boshlaymizmi?" degandek qo'l cho'zadi va pufakchada belgi chiqadi);
- telefonda rasm ekranga chiqqanda bir marta o'ynaydi (static/js/app.js).

Aylanadigan qismlarda ko'rinmas "o'q" doirasi bor (i-pivot): CSS transform-origin: center shu doira
markaziga (yelka, strelka o'qi) to'g'ri keladi.

    python scripts/draw_illustrations.py
"""

import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "static" / "illustrations"

W, H = 480, 360
FONT = 'font-family="Inter, Arial, sans-serif"'

INK = "#16223A"
WHITE = "#FFFFFF"
SKIN = "#E8B793"
SKIN_D = "#C98F6B"
HAIR = "#2B2A33"
OK = "#22A06B"
DANGER = "#D93B30"
NAVY = "#244579"
ORANGE = "#F97316"

# Yuzalar: (tepa, chap-old, o'ng-old) — yorug'lik chap tepadan
PAL = {
    "navy": ("#4A7BC4", "#2D579A", "#1E3D70"),
    "orange": ("#FDBA74", "#F97316", "#D9590B"),
    "light": ("#FFFFFF", "#E6ECF5", "#CCD7E6"),
    "steel": ("#EDF2F8", "#C9D5E4", "#AEBDD1"),
    "dark": ("#3B4A66", "#22304A", "#16223A"),
    "floor": ("#F4F7FB", "#DCE4EF", "#C6D2E2"),
    "wood": ("#E9C9A0", "#C99A66", "#A97B4C"),
}

C, S = math.cos(math.radians(30)), 0.5
OX, OY = 240, 196


def P(x, y, z=0.0):
    """Dunyo koordinatasi -> ekran (izometrik)."""
    return OX + (x - y) * C, OY + (x + y) * S - z


def pts(points):
    return " ".join(f"{a:.1f},{b:.1f}" for a, b in points)


def poly(points3d, fill, cls=""):
    c = f' class="{cls}"' if cls else ""
    return f'<polygon{c} points="{pts(P(*p) for p in points3d)}" fill="{fill}"/>'


def box(x, y, z, w, d, h, pal="light", cls=""):
    top, left, right = PAL[pal] if isinstance(pal, str) else pal
    out = (
        poly([(x, y + d, z), (x + w, y + d, z), (x + w, y + d, z + h), (x, y + d, z + h)], left)
        + poly([(x + w, y, z), (x + w, y + d, z), (x + w, y + d, z + h), (x + w, y, z + h)], right)
        + poly([(x, y, z + h), (x + w, y, z + h), (x + w, y + d, z + h), (x, y + d, z + h)], top)
    )
    return f'<g class="{cls}">{out}</g>' if cls else out


def windows(x, y, z, w, d, h, side, cols, rows, fill="#9FC1EE", margin=0.18):
    """Yuzadagi derazalar (parallelogrammlar)."""
    out = []
    for c in range(cols):
        for r in range(rows):
            u0 = (c + margin) / cols
            u1 = (c + 1 - margin) / cols
            v0 = z + h * (r + margin) / rows
            v1 = z + h * (r + 1 - margin) / rows
            if side == "left":
                quad = [
                    (x + w * u0, y + d, v0),
                    (x + w * u1, y + d, v0),
                    (x + w * u1, y + d, v1),
                    (x + w * u0, y + d, v1),
                ]
            else:
                quad = [
                    (x + w, y + d * u0, v0),
                    (x + w, y + d * u1, v0),
                    (x + w, y + d * u1, v1),
                    (x + w, y + d * u0, v1),
                ]
            out.append(poly(quad, fill))
    return "".join(out)


ER, EY = math.sqrt(2) * C, math.sqrt(2) * S  # yer tekisligidagi doira -> ellips


def cyl(cx, cy, z, r, h, pal="steel", cls="", rings=()):
    """Tik silindr (rezervuar, kolonna, mo'ri)."""
    top, _left, right = PAL[pal]
    px, py = P(cx, cy, z)
    rx, ry = r * ER, r * EY
    body = (
        f'<path d="M{px - rx:.1f} {py:.1f}V{py - h:.1f}A{rx:.1f} {ry:.1f} 0 0 0 {px + rx:.1f} {py - h:.1f}'
        f'V{py:.1f}A{rx:.1f} {ry:.1f} 0 0 1 {px - rx:.1f} {py:.1f}z" fill="url(#g{pal})"/>'
    )
    for rz in rings:
        body += (
            f'<path d="M{px - rx:.1f} {py - rz:.1f}A{rx:.1f} {ry:.1f} 0 0 0 {px + rx:.1f} {py - rz:.1f}" '
            f'stroke="{right}" stroke-width="2" stroke-opacity=".7"/>'
        )
    body += f'<ellipse cx="{px:.1f}" cy="{py - h:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{top}"/>'
    return f'<g class="{cls}">{body}</g>' if cls else body


def _hull(points):
    points = sorted(set(points))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in points:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(points):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def hcyl(x0, x1, cy, cz, r, pal="steel"):
    """X o'qi bo'ylab yotgan silindr (bosim idishi): korpus va old qopqoq."""
    _top, left, right = PAL[pal]
    ring = [(r * math.cos(t), r * math.sin(t)) for t in (i * math.pi / 24 for i in range(48))]
    a = [P(x0, cy + u, cz + v) for u, v in ring]
    b = [P(x1, cy + u, cz + v) for u, v in ring]
    hull = _hull([(round(p[0], 1), round(p[1], 1)) for p in a + b])
    out = f'<polygon points="{pts(hull)}" fill="url(#h{pal})"/>'
    out += f'<polygon points="{pts(b)}" fill="{right}"/>'
    inner = [P(x1, cy + u * 0.72, cz + v * 0.72) for u, v in ring]
    out += f'<polygon points="{pts(inner)}" fill="{left}" fill-opacity=".55"/>'
    hl0, hl1 = P(x0 + 6, cy - r * 0.15, cz + r * 0.8), P(x1 - 6, cy - r * 0.15, cz + r * 0.8)
    out += (
        f'<path d="M{hl0[0]:.1f} {hl0[1]:.1f}L{hl1[0]:.1f} {hl1[1]:.1f}" stroke="{WHITE}" '
        f'stroke-width="4" stroke-opacity=".6"/>'
    )
    return out


def platform(half=128, thick=14):
    """Sahna orolchasi: ostida yumshoq soya."""
    sx, sy = P(0, 0, -thick)
    return (
        f'<ellipse cx="{sx:.1f}" cy="{sy + 22:.1f}" rx="{half * 1.75:.0f}" ry="{half * 0.5:.0f}" fill="url(#shadow)"/>'
        + box(-half, -half, -thick, 2 * half, 2 * half, thick, "floor")
    )


def line3(a, b, color, width=2.0):
    pa, pb = P(*a), P(*b)
    return f'<path d="M{pa[0]:.1f} {pa[1]:.1f}L{pb[0]:.1f} {pb[1]:.1f}" stroke="{color}" stroke-width="{width}"/>'


def pivot(x, y, r):
    """Ko'rinmas doira: transform-origin: center shu nuqtaga tushishi uchun."""
    return f'<circle class="i-pivot" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="none"/>'


# --- Odam ------------------------------------------------------------------------------------------
OUTFITS = {
    # ko'ylak, shim, jilet (yoki None), kaska rangi (yoki None)
    "worker": ("#2D579A", "#1E2F4F", ORANGE, ORANGE),
    "engineer": ("#5B8BD0", "#22304A", None, WHITE),
    "mechanic": ("#2D579A", "#2D579A", None, None),
    "office": ("#2D3E5C", "#22304A", None, None),
    "teacher": ("#F97316", "#2D3E5C", None, None),
    "casual": ("#4A7BC4", "#2D3E5C", None, None),
}


def _shade(color):
    return {
        "#2D579A": "#22477F",
        "#F2F5FA": "#D7DFEA",
        "#2D3E5C": "#22304A",
        "#F97316": "#D9590B",
        "#4A7BC4": "#3A66A8",
        WHITE: "#D7DFEA",
    }.get(color, color)


HOLD = {
    "tablet": lambda x, y: (
        f'<rect x="{x - 2:.1f}" y="{y - 14:.1f}" width="13" height="17" rx="2" fill="{INK}"/>'
        f'<rect x="{x - 0.5:.1f}" y="{y - 12.5:.1f}" width="10" height="13" rx="1" fill="#9FC1EE"/>'
        f'<path d="M{x + 1.5:.1f} {y - 9:.1f}h6M{x + 1.5:.1f} {y - 6:.1f}h4" stroke="{WHITE}" stroke-width="1.2"/>'
    ),
    "clipboard": lambda x, y: (
        f'<rect x="{x - 2:.1f}" y="{y - 15:.1f}" width="13" height="17" rx="2" fill="#C99A66"/>'
        f'<rect x="{x:.1f}" y="{y - 12:.1f}" width="9" height="12" fill="{WHITE}"/>'
        f'<path d="M{x + 1.5:.1f} {y - 9:.1f}h6M{x + 1.5:.1f} {y - 6:.1f}h5M{x + 1.5:.1f} {y - 3:.1f}h6" '
        f'stroke="#9AA8BC" stroke-width="1"/>'
    ),
    "phone": lambda x, y: (
        f'<rect x="{x - 1:.1f}" y="{y - 13:.1f}" width="8" height="14" rx="2" fill="{INK}"/>'
        f'<rect x="{x:.1f}" y="{y - 11.5:.1f}" width="6" height="10" rx="1" fill="#9FC1EE"/>'
    ),
    "device": lambda x, y: (
        f'<rect x="{x - 2:.1f}" y="{y - 6:.1f}" width="11" height="9" rx="2" fill="{INK}"/>'
        f'<rect x="{x:.1f}" y="{y - 4.5:.1f}" width="6" height="4" fill="#FDBA74"/>'
        f'<path d="M{x + 9:.1f} {y - 1:.1f}h7" stroke="{INK}" stroke-width="2"/>'
        f'<circle class="i-probe" cx="{x + 17:.1f}" cy="{y - 1:.1f}" r="2.2" fill="{ORANGE}"/>'
    ),
    "wrench": lambda x, y: (
        f'<path d="M{x:.1f} {y:.1f}l12-12" stroke="#AEBDD1" stroke-width="3.5"/>'
        f'<circle cx="{x + 13:.1f}" cy="{y - 13:.1f}" r="4" stroke="#AEBDD1" stroke-width="3"/>'
    ),
    "magnifier": lambda x, y: (
        f'<path d="M{x:.1f} {y:.1f}l8-8" stroke="{INK}" stroke-width="3.5"/>'
        f'<circle cx="{x + 13:.1f}" cy="{y - 13:.1f}" r="7.5" fill="#CFE2FA" fill-opacity=".85" '
        f'stroke="{INK}" stroke-width="2.5"/>'
    ),
    "diploma": lambda x, y: (
        f'<rect x="{x - 2:.1f}" y="{y - 12:.1f}" width="16" height="12" rx="1.5" fill="{WHITE}"/>'
        f'<path d="M{x + 1:.1f} {y - 8:.1f}h9M{x + 1:.1f} {y - 5:.1f}h6" stroke="#9AA8BC" stroke-width="1"/>'
        f'<circle cx="{x + 11:.1f}" cy="{y - 3:.1f}" r="2.4" fill="{ORANGE}"/>'
    ),
}


def _arm(sx, sy, angle, bend, color, hold, length=(14, 13)):
    a = math.radians(angle)
    ex, ey = sx + length[0] * math.sin(a), sy + length[0] * math.cos(a)
    b = math.radians(angle + bend)
    hx, hy = ex + length[1] * math.sin(b), ey + length[1] * math.cos(b)
    out = (
        f'<path d="M{sx} {sy}L{ex:.1f} {ey:.1f}L{hx:.1f} {hy:.1f}" stroke="{color}" stroke-width="6.5"/>'
        f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="3.3" fill="{SKIN}"/>'
    )
    if hold:
        out += HOLD[hold](hx, hy)
    return pivot(sx, sy, 30) + out


def person(
    wx,
    wy,
    wz=0,
    *,
    outfit="worker",
    facing=1,
    hold_l=None,
    hold_r=None,
    arm_l=12,
    arm_r=18,
    bend_l=-25,
    bend_r=-30,
    cls="",
    hair=HAIR,
    long_hair=False,
):
    """Izometrik sahnadagi odam (3/4 ko'rinish). facing=1 o'ngga, -1 chapga qaraydi.

    Animatsiya qismlari: i-person (butun tana), i-body (nafas), i-head, i-arm-l (orqa qo'l), i-arm-r (old qo'l).
    """
    shirt, pants, vest, hat = OUTFITS[outfit]
    sx, sy = P(wx, wy, wz)
    p = [
        f'<ellipse cx="0" cy="1" rx="15" ry="4.5" fill="{INK}" fill-opacity=".18"/>',
        f'<rect x="-7" y="-36" width="6.5" height="34" rx="3" fill="{pants}"/>',
        f'<rect x="1" y="-36" width="6.5" height="34" rx="3" fill="{pants}"/>',
        f'<ellipse cx="-3.5" cy="-1.5" rx="5" ry="2.6" fill="{INK}"/>',
        f'<ellipse cx="6" cy="-0.5" rx="5" ry="2.6" fill="{INK}"/>',
        f'<g class="i-arm-l">{_arm(-6, -57, arm_l, bend_l, _shade(shirt), hold_l)}</g>',
    ]
    body = f'<rect x="-10" y="-63" width="20" height="31" rx="8" fill="{shirt}"/>'
    if outfit == "office":
        body += f'<path d="M-3 -63l3 8 3-8z" fill="{WHITE}"/><path d="M0 -56v14" stroke="{ORANGE}" stroke-width="2"/>'
    if outfit == "engineer":
        body += '<path d="M-10 -40h20" stroke="#C9D5E4" stroke-width="1.5"/>'
    if outfit == "mechanic":
        body += '<rect x="-6" y="-56" width="12" height="9" rx="2" fill="#4A7BC4"/>'
    if vest:
        body += (
            f'<path d="M-10 -58q0-5 4-5l6 10 6-10q4 0 4 5v24h-20z" fill="{vest}"/>'
            '<path d="M-10 -44h20M-10 -39h20" stroke="#FFE3C7" stroke-width="2"/>'
        )
    head = (
        f'<rect x="-2.5" y="-68" width="5" height="6" rx="2" fill="{SKIN_D}"/>'
        f'<circle cx="1" cy="-75" r="8.5" fill="{SKIN}"/>'
        f'<circle cx="8.5" cy="-74" r="2" fill="{SKIN}"/>'
    )
    if hat:
        head += (
            f'<path d="M-8.5 -77a9.5 9.5 0 0 1 19 0z" fill="{hat}"/>'
            f'<rect x="-10" y="-78.5" width="23" height="3.5" rx="1.75" fill="{_shade(hat)}"/>'
            f'<path d="M-3 -84a6 6 0 0 1 4-2" stroke="{WHITE}" stroke-opacity=".7" stroke-width="1.6"/>'
        )
    else:
        head += (
            f'<path d="M-7.5 -73a8.5 8.5 0 0 1 17 -4c-4-3-10-3-13 1-1 1-2 2-4 3z" fill="{hair}"/>'
        )
        if long_hair:
            head += f'<path d="M-7.5 -76q-2 10 1 16 3-2 4-6-3-4-1-10z" fill="{hair}"/>'
    p.append(f'<g class="i-body"><g class="i-head">{pivot(0, -66, 14)}{head}</g>{body}</g>')
    p.append(f'<g class="i-arm-r">{_arm(6, -57, arm_r, bend_r, shirt, hold_r)}</g>')
    c = f"i-person {cls}".strip()
    return f'<g class="{c}"><g transform="translate({sx:.1f} {sy:.1f}) scale({facing} 1)">{"".join(p)}</g></g>'


def seated(wx, wy, wz, outfit="casual", cls="", hair=HAIR, long_hair=False):
    """Partada o'tirgan tinglovchi (orqadan): tana, bosh va ko'tariladigan qo'l (i-hand)."""
    shirt = OUTFITS[outfit][0]
    sx, sy = P(wx, wy, wz)
    hand = (
        pivot(7, -26, 22)
        + f'<path d="M7 -26L10 -40L11 -50" stroke="{_shade(shirt)}" stroke-width="6"/>'
        f'<circle cx="11" cy="-51" r="3.2" fill="{SKIN}"/>'
    )
    body = (
        f'<rect x="-10" y="-30" width="20" height="26" rx="8" fill="{shirt}"/>'
        f'<circle cx="0" cy="-38" r="8" fill="{SKIN}"/>'
        f'<path d="M-8 -37a8 8 0 0 1 16 -2c-3-4-10-4-13 0z" fill="{hair}"/>'
    )
    if long_hair:
        body += f'<path d="M-8 -39q-1 9 2 14 3-2 3-6-3-3-1-8z" fill="{hair}"/>'
    return (
        f'<g class="i-person {cls}"><g transform="translate({sx:.1f} {sy:.1f})">'
        f'<g class="i-hand">{hand}</g><g class="i-body">{body}</g></g></g>'
    )


def bubble(x, y, kind="check"):
    """Gap pufakchasi: kursor borganda chiqadi (i-bubble). kind: check | play | dots."""
    x, y = round(x), round(y)
    icon = {
        "check": f'<circle cx="{x + 17}" cy="{y + 12}" r="7.5" fill="{OK}"/>'
        f'<path d="M{x + 13.5} {y + 12}l2.5 2.5 5-5.5" stroke="{WHITE}" stroke-width="2"/>',
        "play": f'<circle cx="{x + 17}" cy="{y + 12}" r="7.5" fill="{ORANGE}"/>'
        f'<path d="M{x + 15} {y + 8.5}l5.5 3.5-5.5 3.5z" fill="{WHITE}"/>',
        "dots": "".join(
            f'<circle cx="{x + 10 + i * 7}" cy="{y + 12}" r="2.4" fill="{NAVY}"/>' for i in range(3)
        ),
    }[kind]
    return (
        f'<g class="i-bubble"><path d="M{x + 6} {y}h22a6 6 0 0 1 6 6v12a6 6 0 0 1-6 6h-14l-7 6 1-6h-2'
        f'a6 6 0 0 1-6-6v-12a6 6 0 0 1 6-6z" fill="{WHITE}" filter="url(#lift)"/>{icon}</g>'
    )


def gauge(cx, cy, r, value=0.35):
    """Manometr: oq yuz, zonalar, i-needle strelkasi (o'qi markazda)."""
    start, end = math.radians(225), math.radians(-45)
    span = end - start

    def arc(a0, a1, rr, color, width):
        x0, y0 = cx + rr * math.cos(a0), cy - rr * math.sin(a0)
        x1, y1 = cx + rr * math.cos(a1), cy - rr * math.sin(a1)
        large = 1 if abs(a1 - a0) > math.pi else 0
        return (
            f'<path d="M{x0:.1f} {y0:.1f}A{rr} {rr} 0 {large} 1 {x1:.1f} {y1:.1f}" '
            f'stroke="{color}" stroke-width="{width}"/>'
        )

    a = start + span * value
    needle = pivot(cx, cy, r) + (
        f'<path d="M{cx:.1f} {cy:.1f}L{cx + (r - 5) * math.cos(a):.1f} {cy - (r - 5) * math.sin(a):.1f}" '
        f'stroke="{INK}" stroke-width="2.2"/>'
    )
    return (
        f'<g class="i-gauge"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r + 3}" fill="{NAVY}"/>'
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{WHITE}"/>'
        + arc(start, start + span * 0.6, r - 3, "#4A7BC4", 2.5)
        + arc(start + span * 0.6, start + span * 0.85, r - 3, ORANGE, 2.5)
        + arc(start + span * 0.85, end, r - 3, DANGER, 2.5)
        + f'<g class="i-needle">{needle}</g><circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.4" fill="{ORANGE}"/></g>'
    )


def qr(x, y, size, modules=17, seed=7, color=INK):
    rnd = random.Random(seed)  # noqa: S311 - bezak naqshi
    m = size / modules
    reserved = {
        (fx + i, fy + j)
        for fx, fy in ((0, 0), (modules - 7, 0), (0, modules - 7))
        for i in range(-1, 8)
        for j in range(-1, 8)
    }
    cells = "".join(
        f"M{x + i * m:.1f} {y + j * m:.1f}h{m:.1f}v{m:.1f}h-{m:.1f}z"
        for i in range(modules)
        for j in range(modules)
        if (i, j) not in reserved and rnd.random() < 0.5
    )
    out = (
        f'<rect x="{x - m:.1f}" y="{y - m:.1f}" width="{size + 2 * m:.1f}" height="{size + 2 * m:.1f}" fill="{WHITE}"/>'
        f'<path d="{cells}" fill="{color}"/>'
    )
    for fx, fy in ((0, 0), (modules - 7, 0), (0, modules - 7)):
        for k, fill in ((0, color), (1, WHITE), (2, color)):
            out += (
                f'<rect x="{x + (fx + k) * m:.1f}" y="{y + (fy + k) * m:.1f}" width="{(7 - 2 * k) * m:.1f}" '
                f'height="{(7 - 2 * k) * m:.1f}" fill="{fill}"/>'
            )
    return out


def cone(wx, wy, h=16):
    px, py = P(wx, wy)
    return (
        f'<ellipse cx="{px:.1f}" cy="{py:.1f}" rx="7" ry="3.5" fill="#D9590B"/>'
        f'<path d="M{px - 5:.1f} {py:.1f}L{px:.1f} {py - h:.1f}L{px + 5:.1f} {py:.1f}z" fill="{ORANGE}"/>'
        f'<path d="M{px - 3:.1f} {py - h * 0.4:.1f}h6" stroke="{WHITE}" stroke-width="2"/>'
    )


def plant(wx, wy):
    px, py = P(wx, wy)
    return (
        f'<g class="i-leaf">{pivot(px, py - 12, 2)}'
        f'<path d="M{px:.1f} {py - 12:.1f}c-10-6-12-18-6-24 4 6 6 14 6 24z" fill="#2D579A"/>'
        f'<path d="M{px:.1f} {py - 12:.1f}c8-8 16-10 20-6-6 4-12 6-20 6z" fill="#4A7BC4"/></g>'
        f'<path d="M{px - 6:.1f} {py - 12:.1f}h12l-2 12h-8z" fill="{ORANGE}"/>'
    )


DEFS = (
    "<defs>"
    + "".join(
        f'<linearGradient id="g{name}" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{c[0]}"/><stop offset=".45" stop-color="{c[1]}"/>'
        f'<stop offset="1" stop-color="{c[2]}"/></linearGradient>'
        f'<linearGradient id="h{name}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{c[0]}"/><stop offset=".55" stop-color="{c[1]}"/>'
        f'<stop offset="1" stop-color="{c[2]}"/></linearGradient>'
        for name, c in PAL.items()
    )
    + '<radialGradient id="shadow"><stop offset="0" stop-color="#244579" stop-opacity=".22"/>'
    '<stop offset="1" stop-color="#244579" stop-opacity="0"/></radialGradient>'
    '<radialGradient id="glow"><stop offset="0" stop-color="#FDBA74" stop-opacity=".9"/>'
    '<stop offset="1" stop-color="#FDBA74" stop-opacity="0"/></radialGradient>'
    '<filter id="lift" x="-30%" y="-30%" width="160%" height="180%">'
    '<feDropShadow dx="0" dy="3" stdDeviation="3" flood-color="#244579" flood-opacity=".25"/></filter>'
    "</defs>"
)


def svg(name, body, title):
    """SVG: <style> yo'q, faqat klasslar. Ildizdagi i-scene klassi CSS'ga sahna nomini beradi.

    Bitta sahifada bir nechta rasm bo'lsa id'lar to'qnashmasligi uchun har biriga sahna nomi qo'shiladi.
    """
    doc = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" class="i-scene i-{name}" '
        f'fill="none" stroke-linecap="round" stroke-linejoin="round" role="img">'
        f"<title>{title}</title>{DEFS}"
        f'<g transform="translate(240 192) scale(.84) translate(-240 -196)">{body}</g></svg>\n'
    )
    for ident in [
        *(f"g{n}" for n in PAL),
        *(f"h{n}" for n in PAL),
        "shadow",
        "glow",
        "lift",
        "crane-clip",
    ]:
        doc = doc.replace(f'id="{ident}"', f'id="{name}-{ident}"').replace(
            f"url(#{ident})", f"url(#{name}-{ident})"
        )
    return doc


def sparkles(*points):
    return "".join(
        f'<path class="i-spark i-spark{i % 3}" d="M{x} {y - 6}Q{x} {y} {x + 6} {y}Q{x} {y} {x} {y + 6}'
        f'Q{x} {y} {x - 6} {y}Q{x} {y} {x} {y - 6}z" fill="{ORANGE}"/>'
        for i, (x, y) in enumerate(points)
    )


def _at(wx, wy, dx, dy):
    x, y = P(wx, wy, 0)
    return x + dx, y + dy


# --- Sahnalar --------------------------------------------------------------------------------------
def crane():
    b = [platform()]
    mx, my = -95, -40
    b.append(box(mx - 20, my - 20, 0, 52, 52, 10, "dark"))
    b.append(box(mx, my, 10, 14, 14, 120, "orange"))
    for z in range(16, 112, 18):
        b.append(line3((mx, my + 14, z), (mx + 14, my + 14, z + 18), "#FFE3C7", 1.5))
        b.append(line3((mx + 14, my, z), (mx + 14, my + 14, z + 18), "#FFE3C7", 1.5))
    b.append(box(mx + 14, my - 4, 104, 18, 20, 18, "light"))
    b.append(windows(mx + 14, my - 4, 104, 18, 20, 18, "right", 1, 1))
    b.append(box(mx - 50, my + 3, 130, 220, 8, 8, "orange"))
    b.append(box(mx - 48, my - 6, 112, 26, 24, 18, "navy"))
    apex = (mx + 7, my + 7, 166)
    b.append(box(mx + 3, my + 3, 138, 8, 8, 28, "orange"))
    b.append(line3(apex, (mx + 165, my + 7, 138), INK, 1.2))
    b.append(line3(apex, (mx - 45, my + 7, 138), INK, 1.2))
    # aravacha va ilmoqli yuk (kursor borganda tushadi)
    tx = 60
    b.append(box(tx - 6, my - 2, 124, 12, 18, 6, "dark"))
    top = P(tx, my + 7, 124)
    clip = f'<clipPath id="crane-clip"><rect x="0" y="{top[1]:.1f}" width="{W}" height="{H}"/></clipPath>'
    load_z = 84
    lp = P(tx, my + 7, load_z)
    label = P(tx + 16, my + 23, load_z - 44)
    hang = (
        f'<path d="M{top[0]:.1f} {top[1] - 200:.1f}V{lp[1] + 4:.1f}" stroke="{INK}" stroke-width="1.6"/>'
        f'<path d="M{lp[0]:.1f} {lp[1] + 4:.1f}v6a5 5 0 1 1-5 5" stroke="{INK}" stroke-width="2.4"/>'
        + line3((tx, my + 7, load_z - 14), (tx - 14, my - 7, load_z - 26), INK, 1.2)
        + line3((tx, my + 7, load_z - 14), (tx + 14, my + 21, load_z - 26), INK, 1.2)
        + box(tx - 16, my - 9, load_z - 58, 32, 32, 32, "navy")
        + f'<text x="{label[0] - 15:.1f}" y="{label[1] + 2:.1f}" {FONT} font-size="10" font-weight="800" '
        f'fill="{WHITE}">5 t</text>'
    )
    b.append(f'{clip}<g clip-path="url(#crane-clip)"><g class="i-load">{hang}</g></g>')
    b.append(cone(-10, 70))
    b.append(cone(10, 92))
    b.append(box(-70, 50, 0, 34, 16, 14, "wood"))
    b.append(
        person(
            86, 40, outfit="worker", facing=-1, hold_l="tablet", arm_l=40, bend_l=-70, cls="i-p1"
        )
    )
    b.append(bubble(*_at(86, 40, -54, -118), "play"))
    b.append(sparkles((420, 70), (70, 60), (440, 250)))
    return svg("crane", "".join(b), "Kran sinov yukini tushiradi, inspektor tekshiradi")


def pressure_vessel():
    b = [platform()]
    for x in (-70, 10):
        b.append(box(x, -40, 0, 18, 46, 28, "navy"))
    b.append(hcyl(-100, 60, -17, 58, 34, "steel"))
    b.append(cyl(-30, -17, 90, 4, 22, "steel"))
    gx, gy = P(-30, -17, 128)
    b.append(gauge(gx, gy, 15, 0.3))
    b.append(box(60, -22, 50, 50, 10, 10, "steel"))
    b.append(box(100, -22, 0, 10, 10, 60, "steel"))
    vx, vy = P(105, -17, 74)
    wheel = (
        pivot(vx, vy, 11)
        + f'<circle cx="{vx:.1f}" cy="{vy:.1f}" r="10" stroke="{ORANGE}" stroke-width="3"/>'
        + f'<path d="M{vx - 10:.1f} {vy:.1f}h20M{vx:.1f} {vy - 10:.1f}v20" stroke="{ORANGE}" stroke-width="2"/>'
    )
    b.append(f'<g class="i-wheel">{wheel}</g>')
    b.append(plant(-110, 90))
    b.append(
        person(
            40, 70, outfit="engineer", facing=-1, hold_l="tablet", arm_l=40, bend_l=-70, cls="i-p1"
        )
    )
    b.append(bubble(*_at(40, 70, -52, -118), "check"))
    b.append(sparkles((60, 70), (420, 90), (430, 240)))
    return svg(
        "pressure-vessel", "".join(b), "Bosim idishi: inspektor manometr va klapanni tekshiradi"
    )


def boiler():
    b = [platform()]
    b.append(box(-110, -70, 0, 120, 80, 70, "navy"))
    b.append(box(-110, -70, 70, 120, 80, 6, "dark"))
    fx, fy = P(-50, 10, 30)
    b.append(
        f'<ellipse cx="{fx:.1f}" cy="{fy:.1f}" rx="26" ry="22" fill="url(#glow)" class="i-glow"/>'
    )
    b.append(f'<ellipse cx="{fx:.1f}" cy="{fy:.1f}" rx="18" ry="15" fill="{INK}"/>')
    flame = (
        pivot(fx, fy + 12, 1)
        + f'<path d="M{fx:.1f} {fy + 12:.1f}c-12 0-15-10-9-18 1 5 4 6 5 3-1-7 3-13 9-16-1 7 4 9 6 14 '
        f'3 8-2 17-11 17z" fill="{ORANGE}"/>'
        f'<path d="M{fx:.1f} {fy + 12:.1f}c-5 0-7-5-4-9 1 3 3 3 3 1 0-4 2-6 4-7 0 4 3 5 3 8 1 4-2 7-6 7z" '
        f'fill="#FDE68A"/>'
    )
    b.append(f'<g class="i-flame">{flame}</g>')
    b.append(cyl(-20, -50, 76, 11, 70, "steel", rings=(25, 48)))
    sx, sy = P(-20, -50, 152)
    b.append(
        "".join(
            f'<circle class="i-smoke i-smoke{i}" cx="{sx + i * 6:.1f}" cy="{sy - 6 - i * 8:.1f}" '
            f'r="{7 + i * 2}" fill="#E6ECF5"/>'
            for i in range(3)
        )
    )
    gx, gy = P(-80, -30, 100)
    b.append(cyl(-80, -30, 76, 3, 12, "steel"))
    b.append(gauge(gx, gy - 4, 14, 0.3))
    b.append(box(40, -90, 0, 30, 30, 22, "orange"))
    b.append(
        person(
            70, 50, outfit="mechanic", facing=-1, hold_r="wrench", arm_r=60, bend_r=-60, cls="i-p1"
        )
    )
    b.append(bubble(*_at(70, 50, -52, -118), "play"))
    b.append(sparkles((70, 70), (420, 80), (440, 250)))
    return svg("boiler", "".join(b), "Qozon: mexanik ishga tushiradi, olov va bosim ko'tariladi")


def classroom():
    b = [platform()]
    bx, by = -110, -80
    b.append(box(bx, by, 0, 6, 6, 45, "dark"))
    b.append(box(bx + 150, by, 0, 6, 6, 45, "dark"))
    b.append(box(bx - 4, by, 40, 164, 4, 75, "light"))

    def pa(u, v):
        return P(bx + u, by + 4, 40 + v)

    lines = ""
    for i, w in enumerate((70, 56, 64)):
        a, c = pa(14, 46 - i * 14), pa(14 + w, 46 - i * 14)
        lines += f'<path d="M{a[0]:.1f} {a[1]:.1f}L{c[0]:.1f} {c[1]:.1f}" stroke="#9AA8BC" stroke-width="3"/>'
        t = pa(120, 46 - i * 14)
        lines += (
            f'<g class="i-tick i-tick{i}"><circle cx="{t[0]:.1f}" cy="{t[1]:.1f}" r="5.5" fill="{OK}"/>'
            f'<path d="M{t[0] - 2.5:.1f} {t[1]:.1f}l2 2 4-4" stroke="{WHITE}" stroke-width="1.6"/></g>'
        )
    h0, h1 = pa(14, 62), pa(60, 62)
    lines += f'<path d="M{h0[0]:.1f} {h0[1]:.1f}L{h1[0]:.1f} {h1[1]:.1f}" stroke="{NAVY}" stroke-width="5"/>'
    b.append(lines)
    b.append(
        person(-105, -10, outfit="teacher", facing=1, arm_r=150, bend_r=-10, cls="i-p1 i-pointer")
    )
    desks = (
        (-10, 10, "casual", False),
        (50, 10, "office", True),
        (-10, 70, "worker", False),
        (50, 70, "casual", True),
    )
    for i, (x, y, outfit, longh) in enumerate(desks):
        b.append(seated(x + 22, y - 4, 0, outfit, cls=f"i-s{i}", long_hair=longh))
        b.append(box(x, y, 0, 44, 22, 26, "wood"))
    b.append(plant(110, -100))
    b.append(bubble(*_at(-105, -10, 10, -122), "check"))
    b.append(sparkles((60, 60), (430, 70), (440, 250)))
    return svg(
        "classroom",
        "".join(b),
        "O'quv xonasi: o'qituvchi tushuntiradi, tinglovchilar qo'l ko'taradi",
    )


def certificate_qr():
    b = [platform()]
    b.append(box(-100, -60, 0, 8, 8, 30, "dark"))
    b.append(box(-30, -60, 0, 8, 8, 30, "dark"))
    b.append(box(-110, -60, 30, 100, 4, 128, "light"))

    def pa(u, v):
        return P(-110 + u, -56, 30 + v)

    cert = ""
    for i, w in enumerate((60, 46, 56, 40)):
        a, c = pa(14, 92 - i * 12), pa(14 + w, 92 - i * 12)
        cert += f'<path d="M{a[0]:.1f} {a[1]:.1f}L{c[0]:.1f} {c[1]:.1f}" stroke="#9AA8BC" stroke-width="2.5"/>'
    t0, t1 = pa(14, 112), pa(70, 112)
    cert += f'<path d="M{t0[0]:.1f} {t0[1]:.1f}L{t1[0]:.1f} {t1[1]:.1f}" stroke="{NAVY}" stroke-width="5"/>'
    q = pa(60, 14)
    cert += (
        f'<g transform="translate({q[0]:.1f} {q[1]:.1f}) skewY(-30)">{qr(0, -26, 26, seed=11)}</g>'
    )
    s = pa(22, 30)
    cert += (
        f'<circle cx="{s[0]:.1f}" cy="{s[1]:.1f}" r="9" fill="{ORANGE}"/>'
        f'<circle cx="{s[0]:.1f}" cy="{s[1]:.1f}" r="5" fill="#FDBA74"/>'
    )
    b.append(cert)
    ok = pa(92, 120)
    b.append(
        f'<g class="i-stamp">{pivot(ok[0], ok[1], 11)}<circle cx="{ok[0]:.1f}" cy="{ok[1]:.1f}" r="11" fill="{OK}"/>'
        f'<path d="M{ok[0] - 5:.1f} {ok[1]:.1f}l3.5 3.5 7-7.5" stroke="{WHITE}" stroke-width="2.4"/></g>'
    )
    ph = _at(50, 50, -22, -48)
    qc = pa(74, 28)
    b.append(
        f'<polygon class="i-beam" points="{ph[0]:.1f},{ph[1]:.1f} {qc[0] - 16:.1f},{qc[1] - 8:.1f} '
        f'{qc[0] + 14:.1f},{qc[1] + 10:.1f}" fill="{ORANGE}" fill-opacity=".28"/>'
    )
    b.append(
        person(
            50,
            50,
            outfit="office",
            facing=-1,
            hold_r="phone",
            arm_r=110,
            bend_r=-20,
            cls="i-p1 i-left",
        )
    )
    b.append(plant(100, -90))
    b.append(bubble(*_at(50, 50, 10, -122), "check"))
    b.append(sparkles((70, 60), (420, 80), (440, 240)))
    return svg("certificate-qr", "".join(b), "Sertifikatdagi QR kod telefonda tekshiriladi")


def inspector_column():
    b = [platform()]
    b.append(cyl(70, -80, 0, 22, 60, "navy", rings=(20, 40)))
    b.append(cyl(-50, -60, 0, 34, 150, "steel", rings=(40, 80, 120)))
    for x in (-14, -4):
        b.append(line3((x, -18, 0), (x, -18, 140), "#2D579A", 2))
    for z in range(12, 140, 14):
        b.append(line3((-14, -18, z), (-4, -18, z), "#2D579A", 1.6))
    b.append(box(-30, -40, 20, 70, 8, 8, "steel"))
    b.append(box(-110, 50, 0, 40, 30, 18, "orange"))
    card = (
        f'<rect x="300" y="40" width="128" height="70" rx="12" fill="{WHITE}" filter="url(#lift)"/>'
        '<path d="M314 58h42" stroke="#D6DDE8" stroke-width="4"/>'
        f'<text x="314" y="90" {FONT} font-size="22" font-weight="800" fill="{INK}">12,4</text>'
        f'<text x="368" y="90" {FONT} font-size="11" font-weight="700" fill="{NAVY}">mm</text>'
        '<path d="M314 100h100" stroke="#E7EDF6" stroke-width="4"/>'
        f'<path class="i-bar" d="M314 100h70" stroke="{ORANGE}" stroke-width="4"/>'
        f'<circle cx="412" cy="58" r="7" fill="{OK}"/><path d="M409 58l2 2 4-4" stroke="{WHITE}" stroke-width="1.6"/>'
    )
    b.append(f'<g class="i-card">{card}</g>')
    b.append(
        person(
            34,
            40,
            outfit="worker",
            facing=-1,
            hold_r="device",
            arm_r=80,
            bend_r=-25,
            hold_l="clipboard",
            arm_l=35,
            bend_l=-70,
            cls="i-p1 i-measure",
        )
    )
    b.append(bubble(*_at(34, 40, 10, -122), "play"))
    b.append(sparkles((60, 70), (440, 250), (60, 250)))
    return svg(
        "inspector-column", "".join(b), "Inspektor kolonnani o'lchov asbobi bilan tekshirmoqda"
    )


def factory():
    b = [platform()]
    for i, x in enumerate((20, 46)):
        b.append(cyl(x, -100, 0, 8, 125 - i * 18, "light", rings=(90 - i * 18, 102 - i * 18)))
        px, py = P(x, -100, 125 - i * 18)
        b.append(
            "".join(
                f'<circle class="i-smoke i-smoke{j}" cx="{px + j * 5:.1f}" cy="{py - 8 - j * 8:.1f}" '
                f'r="{6 + j * 2}" fill="#E6ECF5"/>'
                for j in range(3)
            )
        )
    b.append(box(-115, -110, 0, 120, 70, 60, "light"))
    b.append(windows(-115, -110, 0, 120, 70, 60, "left", 5, 2))
    b.append(windows(-115, -110, 0, 120, 70, 60, "right", 3, 2))
    for i in range(4):
        x = -115 + i * 30
        b.append(
            poly([(x, -110, 60), (x + 30, -110, 80), (x + 30, -40, 80), (x, -40, 60)], "#FFFFFF")
        )
        b.append(
            poly(
                [(x + 30, -110, 60), (x + 30, -40, 60), (x + 30, -40, 80), (x + 30, -110, 80)],
                "#9FC1EE",
            )
        )
        b.append(poly([(x, -40, 60), (x + 30, -40, 60), (x + 30, -40, 80)], "#CCD7E6"))
    gx, gy = P(-60, -40, 30)
    teeth = "".join(
        f'<rect x="{gx - 3:.1f}" y="{gy - 17:.1f}" width="6" height="7" rx="1" fill="{ORANGE}" '
        f'transform="rotate({k * 45} {gx:.1f} {gy:.1f})"/>'
        for k in range(8)
    )
    b.append(
        f'<g class="i-gear">{pivot(gx, gy, 16)}{teeth}<circle cx="{gx:.1f}" cy="{gy:.1f}" r="12" fill="{ORANGE}"/>'
        f'<circle cx="{gx:.1f}" cy="{gy:.1f}" r="5" fill="{WHITE}"/></g>'
    )
    b.append(box(-60, 0, 0, 150, 26, 16, "dark"))
    b.append(
        "".join(
            f'<g class="i-crate i-crate{i}">{box(-50 + i * 50, 5, 16, 18, 16, 16, "orange")}</g>'
            for i in range(3)
        )
    )
    truck = (
        box(50, 60, 6, 60, 26, 34, "light")
        + box(110, 62, 6, 22, 22, 24, "orange")
        + windows(110, 62, 6, 22, 22, 24, "right", 1, 1, margin=0.25)
    )
    for x in (62, 94, 122):
        wx, wy = P(x, 86, 6)
        truck += (
            f'<ellipse cx="{wx:.1f}" cy="{wy:.1f}" rx="6" ry="7" fill="{INK}"/>'
            f'<circle cx="{wx:.1f}" cy="{wy:.1f}" r="2.5" fill="#AEBDD1"/>'
        )
    b.append(f'<g class="i-truck">{truck}</g>')
    b.append(person(-80, 70, outfit="worker", facing=1, arm_r=25, cls="i-p1 i-waver"))
    b.append(bubble(*_at(-80, 70, 10, -122), "check"))
    b.append(sparkles((420, 70), (60, 70), (440, 250)))
    return svg("factory", "".join(b), "Sanoat korxonasi: konveyer, mo'rilar va yuk mashinasi")


def team():
    b = [platform()]
    b.append(box(-110, -110, 0, 60, 30, 70, "light"))
    b.append(windows(-110, -110, 0, 60, 30, 70, "left", 2, 3))
    b.append(cyl(80, -90, 0, 20, 70, "navy", rings=(25, 50)))
    people = (
        (-70, 20, "worker", "tablet", HAIR, False),
        (-25, 40, "office", None, "#6B4A2B", True),
        (20, 60, "mechanic", "wrench", HAIR, False),
        (65, 80, "engineer", "clipboard", "#3B2A20", True),
    )
    for i, (x, y, outfit, hold, hair, longh) in enumerate(people):
        b.append(
            person(
                x,
                y,
                outfit=outfit,
                facing=1 if i % 2 == 0 else -1,
                hold_l=hold,
                arm_l=30,
                bend_l=-60,
                cls=f"i-p{i + 1} i-waver",
                hair=hair,
                long_hair=longh,
            )
        )
    b.append(plant(-120, 90))
    b.append(bubble(*_at(65, 80, 10, -122), "check"))
    b.append(sparkles((60, 70), (430, 70), (440, 250)))
    return svg("team", "".join(b), "Mutaxassislar jamoasi")


def gauge_dial():
    cx, cy, r = 240, 300, 200
    b = ['<ellipse cx="240" cy="310" rx="230" ry="40" fill="url(#shadow)"/>']

    def arc(a0, a1, rr, color, width):
        x0, y0 = cx + rr * math.cos(a0), cy - rr * math.sin(a0)
        x1, y1 = cx + rr * math.cos(a1), cy - rr * math.sin(a1)
        return f'<path d="M{x0:.1f} {y0:.1f}A{rr} {rr} 0 0 1 {x1:.1f} {y1:.1f}" stroke="{color}" stroke-width="{width}"/>'

    b.append(arc(math.pi, math.pi * 0.35, r + 10, NAVY, 8))
    b.append(arc(math.pi * 0.35, math.pi * 0.15, r + 10, ORANGE, 8))
    b.append(arc(math.pi * 0.15, 0, r + 10, DANGER, 8))
    for i in range(41):
        a = math.pi - math.pi * i / 40
        major = i % 5 == 0
        r0, r1 = r, r - (20 if major else 10)
        b.append(
            f'<path d="M{cx + r0 * math.cos(a):.1f} {cy - r0 * math.sin(a):.1f}L{cx + r1 * math.cos(a):.1f} '
            f'{cy - r1 * math.sin(a):.1f}" stroke="{INK}" stroke-opacity="{0.55 if major else 0.3}" '
            f'stroke-width="{2 if major else 1.2}"/>'
        )
        if major:
            rt = r - 36
            b.append(
                f'<text x="{cx + rt * math.cos(a):.1f}" y="{cy - rt * math.sin(a) + 5:.1f}" text-anchor="middle" '
                f'{FONT} font-size="14" font-weight="600" fill="{INK}" fill-opacity=".55">{i // 5 * 10}</text>'
            )
    a = math.pi * 0.72
    needle = pivot(cx, cy, r - 40) + (
        f'<path d="M{cx} {cy}L{cx + (r - 50) * math.cos(a):.1f} {cy - (r - 50) * math.sin(a):.1f}" '
        f'stroke="{INK}" stroke-width="5"/>'
    )
    b.append(f'<g class="i-needle i-big">{needle}</g>')
    b.append(
        f'<circle cx="{cx}" cy="{cy}" r="13" fill="{INK}"/><circle cx="{cx}" cy="{cy}" r="5" fill="{ORANGE}"/>'
    )
    return svg("gauge-dial", "".join(b), "O'lchov asbobi shkalasi")


def qualification():
    b = [platform()]
    steps = ((-30, 30, "steel"), (10, 60, "orange"), (50, 90, "navy"))
    for i, (x, h, pal) in enumerate(steps):
        tx, ty = P(x + 20, 20, h - 20)
        num = (
            f'<text x="{tx - 4:.1f}" y="{ty:.1f}" {FONT} font-size="14" font-weight="800" '
            f'fill="{INK if pal == "steel" else WHITE}">{i + 1}</text>'
        )
        b.append(f'<g class="i-step i-step{i}">{box(x, -30, 0, 40, 50, h, pal)}{num}</g>')
    kx, ky = P(70, -5, 90)
    b.append(
        f'<g class="i-trophy"><path d="M{kx - 10:.1f} {ky - 30:.1f}h20v8a10 10 0 0 1-20 0z" fill="{ORANGE}"/>'
        f'<path d="M{kx - 10:.1f} {ky - 26:.1f}h-5a5 5 0 0 0 5 8M{kx + 10:.1f} {ky - 26:.1f}h5a5 5 0 0 1-5 8" '
        f'stroke="{ORANGE}" stroke-width="2.5"/>'
        f'<rect x="{kx - 3:.1f}" y="{ky - 13:.1f}" width="6" height="6" fill="#D9590B"/>'
        f'<rect x="{kx - 8:.1f}" y="{ky - 7:.1f}" width="16" height="5" rx="1.5" fill="{NAVY}"/></g>'
    )
    for i, pal in enumerate(("navy", "orange", "light")):
        b.append(box(-110, 40 - i * 2, i * 9, 40, 28, 9, pal))
    b.append(
        person(
            -60,
            50,
            outfit="office",
            facing=1,
            hold_r="diploma",
            arm_r=150,
            bend_r=-20,
            arm_l=10,
            cls="i-p1 i-grad",
            hair="#3B2A20",
            long_hair=True,
        )
    )
    gx, gy = P(-60, 50, 0)
    b.append(
        f'<g class="i-cap"><path d="M{gx - 12:.1f} {gy - 84:.1f}l13-5 13 5-13 5z" fill="{INK}"/>'
        f'<path d="M{gx + 13:.1f} {gy - 84:.1f}v8" stroke="{ORANGE}" stroke-width="1.6"/></g>'
    )
    b.append(
        f'<path class="i-trail" d="M150 200C200 160 250 140 300 110" stroke="{ORANGE}" stroke-width="3" '
        f'stroke-dasharray="6 7"/>'
    )
    b.append(sparkles((420, 70), (60, 70), (440, 250), (330, 50)))
    return svg("qualification", "".join(b), "Malaka oshirish: pog'onalar, diplom va kubok")


def document_audit():
    b = [platform()]
    b.append(box(10, -110, 0, 6, 6, 30, "dark"))
    b.append(box(90, -110, 0, 6, 6, 30, "dark"))
    b.append(box(0, -110, 30, 110, 4, 120, "light"))

    def pa(u, v):
        return P(u, -106, 30 + v)

    doc = ""
    for i, w in enumerate((70, 60, 76, 50, 66)):
        a, c = pa(14, 96 - i * 13), pa(14 + w, 96 - i * 13)
        doc += f'<path d="M{a[0]:.1f} {a[1]:.1f}L{c[0]:.1f} {c[1]:.1f}" stroke="#9AA8BC" stroke-width="2.5"/>'
        if i < 3:
            t = pa(98, 96 - i * 13)
            doc += (
                f'<g class="i-tick i-tick{i}"><circle cx="{t[0]:.1f}" cy="{t[1]:.1f}" r="5" fill="{OK}"/>'
                f'<path d="M{t[0] - 2.4:.1f} {t[1]:.1f}l2 2 4-4" stroke="{WHITE}" stroke-width="1.5"/></g>'
            )
    t0, t1 = pa(14, 110), pa(60, 110)
    doc += f'<path d="M{t0[0]:.1f} {t0[1]:.1f}L{t1[0]:.1f} {t1[1]:.1f}" stroke="{NAVY}" stroke-width="5"/>'
    b.append(doc)
    b.append(box(-110, -40, 0, 80, 50, 34, "wood"))
    b.append(box(-100, -30, 34, 40, 28, 3, "steel"))
    b.append(poly([(-100, -30, 37), (-60, -30, 37), (-60, -30, 64), (-100, -30, 64)], "#22304A"))
    b.append(poly([(-97, -30, 40), (-63, -30, 40), (-63, -30, 61), (-97, -30, 61)], "#9FC1EE"))
    for i, pal in enumerate(("orange", "navy", "light")):
        b.append(box(-62, -20 + i * 2, 34 + i * 6, 26, 20, 6, pal))
    b.append(
        person(
            70,
            30,
            outfit="office",
            facing=-1,
            hold_r="magnifier",
            arm_r=150,
            bend_r=-10,
            hold_l="clipboard",
            arm_l=35,
            bend_l=-70,
            cls="i-p1 i-auditor",
        )
    )
    b.append(plant(110, 70))
    b.append(bubble(*_at(70, 30, 10, -122), "check"))
    b.append(sparkles((60, 60), (430, 80), (440, 250)))
    return svg("document-audit", "".join(b), "Auditor lupa bilan hujjatlarni tekshirmoqda")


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
