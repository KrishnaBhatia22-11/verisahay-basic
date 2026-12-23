"""Draws all VeriSahay pictures as SVG files in app/web/art. Original drawings, made of simple shapes.

Run: .\\.venv\\Scripts\\python.exe scripts\\draw_art.py
Red is never used here: on the page, red is only for 112.
"""

from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "app" / "web" / "art"

INK, PAPER, WHITE = "#1a1a1a", "#fff8e7", "#ffffff"
YELLOW, SKY, GREEN = "#ffd23f", "#6ec6f0", "#6cbf4b"
DEEP_GREEN, DEEP_SKY, PALE_SKY, PALE_GREEN = "#3d8b34", "#2f8fc4", "#c9ecfb", "#d3ecc0"
SAND, GREY, DARK, NAVY = "#f6dc9c", "#c9c5bb", "#8d897f", "#2b4a6b"
SKIN_A, SKIN_B, SKIN_C = "#c68a5b", "#a66a3f", "#dca273"
HAIR, HAIR_GREY = "#2a211c", "#bdb8ae"


def shape(tag, fill, width=4, **attributes):
    values = " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in attributes.items())
    stroke = f' stroke="{INK}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"' if width else ""
    return f'<{tag} fill="{fill}"{stroke} {values}/>'


def path(d, fill="none", width=4):
    return shape("path", fill, width, d=d)


def rect(x, y, w, h, fill, width=4, rx=0):
    return shape("rect", fill, width, x=x, y=y, width_=w, height=h, rx=rx).replace("width-=", "width=")


def circle(x, y, r, fill, width=4):
    return shape("circle", fill, width, cx=x, cy=y, r=r)


def limb(points, colour, size):
    """A thick line with a black outline: arms, legs and bodies."""
    d = "M" + "L".join(f"{x} {y}" for x, y in points)
    base = f'fill="none" stroke-linecap="round" stroke-linejoin="round" d="{d}"'
    return f'<path {base} stroke="{INK}" stroke-width="{size + 7}"/><path {base} stroke="{colour}" stroke-width="{size}"/>'


def group(content, x=0, y=0, scale=1, flip=False, rotate=0):
    sx = -scale if flip else scale
    return f'<g transform="translate({x} {y}) rotate({rotate}) scale({sx} {scale})">{content}</g>'


def part(name, content):
    """A piece that style.css can move when the drawing is inside the page."""
    return f'<g class="{name}">{content}</g>'


def dots(name, colour, gap=11, radius=2.4):
    """A halftone pattern, as in printed comics."""
    half = gap / 2
    return (
        f'<pattern id="{name}" width="{gap}" height="{gap}" patternUnits="userSpaceOnUse">'
        f'<circle cx="{half / 2}" cy="{half / 2}" r="{radius}" fill="{colour}"/>'
        f'<circle cx="{half * 1.5}" cy="{half * 1.5}" r="{radius}" fill="{colour}"/></pattern>'
    )


# ---------- Bob ----------


def bob_head(mood="happy"):
    """Bob in a 100 x 100 box."""
    face = "#12304a"
    light = "#e9fbff"
    parts = [
        path("M50 17V9", width=5), circle(50, 8, 6, YELLOW),
        rect(3, 44, 14, 26, YELLOW, rx=6), rect(83, 44, 14, 26, YELLOW, rx=6),
        circle(50, 56, 37, SKY, 5),
        f'<path d="M22 72A33 33 0 0 0 78 72A37 37 0 0 1 22 72Z" fill="{DEEP_SKY}"/>',
        path("M30 33Q36 26 45 25", width=0).replace('fill="none"', f'fill="none" stroke="{WHITE}" stroke-width="5" stroke-linecap="round"'),
        rect(22, 39, 56, 35, face, rx=16),
    ]
    line = f'fill="none" stroke="{light}" stroke-width="4" stroke-linecap="round"'
    if mood == "happy":
        parts += [part("look", part("lids", f'<ellipse cx="38" cy="53" rx="5" ry="6" fill="{light}"/><ellipse cx="62" cy="53" rx="5" ry="6" fill="{light}"/>')),
                  f'<path {line} d="M41 64Q50 71 59 64"/>']
    elif mood == "listening":
        parts += [f'<circle cx="38" cy="54" r="7" fill="{light}"/><circle cx="62" cy="54" r="7" fill="{light}"/>',
                  f'<circle cx="40" cy="53" r="3" fill="{face}"/><circle cx="64" cy="53" r="3" fill="{face}"/>',
                  f'<path {line} d="M46 67H54"/>']
    elif mood == "checking":
        parts += [f'<path {line} d="M31 54H43"/>', f'<circle cx="62" cy="54" r="6" fill="{light}"/><circle cx="63" cy="55" r="2.6" fill="{face}"/>',
                  f'<path {line} d="M44 67Q50 64 56 67"/>',
                  circle(64, 54, 15, "none", 5), limb([(75, 66), (86, 80)], YELLOW, 5)]
    else:  # reassuring
        parts += [f'<path {line} d="M31 55Q38 46 45 55M55 55Q62 46 69 55"/>', f'<path {line} d="M39 63Q50 73 61 63"/>']
    return "".join(parts)


def bob(x, y, scale=1.0, mood="happy", left=None, right=None, feet=True):
    """Bob with arms. x, y is the middle of his feet. Hand positions are relative to his 100-unit body."""
    parts = []
    if feet:
        parts += [limb([(38, 90), (38, 104)], DEEP_SKY, 8), limb([(62, 90), (62, 104)], DEEP_SKY, 8),
                  shape("ellipse", YELLOW, 4, cx=34, cy=108, rx=12, ry=6), shape("ellipse", YELLOW, 4, cx=66, cy=108, rx=12, ry=6)]
    for hand, shoulder in ((left, (18, 74)), (right, (82, 74))):
        if hand:
            arm = limb([shoulder, *hand], DEEP_SKY, 8) + circle(*hand[-1], 7, YELLOW)
            parts.append(part("wave", arm) if hand is left else arm)
    return group("".join(parts) + bob_head(mood), x - 50 * scale, y - 114 * scale, scale)


# ---------- People ----------


def person(head, neck, hip, arms, legs, skin, shirt, trousers, hair="short", hair_colour=HAIR, smile=True, face=0, size=30, front_arm=True):
    """arms and legs are lists of points from the body outwards. face moves the eyes left or right."""
    x, y = head
    r = 21
    back_arm = limb([neck, *arms[0]], shirt, 13) + circle(*arms[0][-1], 7.5, skin)
    parts = []
    if hair == "long":
        parts.append(path(f"M{x - r - 3} {y - 2}Q{x - r - 6} {y + 34} {x - 12} {y + 36}H{x + 12}Q{x + r + 6} {y + 34} {x + r + 3} {y - 2}Z", hair_colour))
    parts.append(back_arm)
    for leg in legs:
        parts.append(limb([hip, *leg], trousers, 15))
        fx, fy = leg[-1]
        parts.append(path(f"M{fx - 9} {fy + 3}h{18 + face / 2}q6 0 6 8h-{24 + face / 2}z" if face >= 0 else f"M{fx + 9} {fy + 3}h-{18 - face / 2}q-6 0 -6 8h{24 - face / 2}z", INK, 2))
    parts.append(limb([neck, hip], shirt, size))
    parts.append(limb([(neck[0], neck[1] - 10), (x, y + 10)], skin, 9))
    if hair == "bun":
        parts.append(circle(x - (18 if face >= 0 else -18), y - 14, 10, hair_colour))
    parts.append(circle(x, y, r, skin))
    top = f"M{x - r - 1} {y + 1}Q{x - r - 3} {y - r - 7} {x} {y - r - 6}Q{x + r + 3} {y - r - 7} {x + r + 1} {y + 1}Q{x + 12} {y - 9} {x} {y - 10}Q{x - 12} {y - 9} {x - r - 1} {y + 1}Z"
    parts.append(path(top, hair_colour))
    for side in (-7, 7):
        parts.append(f'<circle cx="{x + side + face / 2}" cy="{y + 3}" r="2.6" fill="{INK}"/>')
    mouth = f"M{x - 6 + face / 2} {y + 10}q6 {6 if smile else 1} 12 0"
    parts.append(path(mouth, width=3))
    if front_arm and len(arms) > 1:
        parts.append(limb([neck, *arms[1]], shirt, 13) + circle(*arms[1][-1], 7.5, skin))
    return "".join(parts)


def phone(x, y, rotate=0, scale=1.0):
    return group(rect(-7, -13, 14, 26, NAVY, 3, 3) + rect(-4, -9, 8, 16, PALE_SKY, 0), x, y, scale, rotate=rotate)


def tree(x, y, scale=1.0):
    leaves = "M0 -120C-30 -128 -52 -104 -44 -84C-66 -72 -56 -38 -30 -42C-18 -26 18 -26 28 -42C58 -38 66 -72 44 -84C52 -104 30 -128 0 -120Z"
    return group(rect(-8, -50, 16, 50, "#a9713f") + path(leaves, GREEN) + f'<path d="{leaves}" fill="url(#leaf)"/>', x, y, scale)


def cloud(x, y, scale=1.0):
    return group(path("M-46 14Q-62 12 -56 -4Q-50 -16 -34 -12Q-26 -32 -4 -26Q14 -38 28 -18Q54 -22 54 0Q56 14 40 14Z", WHITE), x, y, scale)


def sun(x, y, r, with_rays=True):
    rays = "".join(f'<path d="M0 -{r + 10}V-{r + 24}" transform="rotate({a})" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>' for a in range(0, 360, 30))
    return group((rays if with_rays else "") + circle(0, 0, r, YELLOW), x, y)


def plant(x, y, scale=1.0):
    return group(
        path("M0 -24Q-22 -40 -20 -62Q-2 -54 0 -30Q2 -62 22 -66Q26 -40 0 -24Z", GREEN) + path("M-18 -26H18L13 0H-13Z", YELLOW), x, y, scale)


PATTERNS = {
    "sky": dots("sky", "#a9def5"), "leaf": dots("leaf", "#58a83a", 10, 2), "sand": dots("sand", "#eecb7a"),
    "yellow": dots("yellow", "#f2bb1d"), "wall": dots("wall", "#b7dfa0"), "grey": dots("grey", "#b5b0a4"),
}


def svg(width, height, content, clip=None):
    inner = content
    extra = ""
    if clip:
        # A slightly uneven frame, as if drawn by hand.
        extra = f'<clipPath id="frame"><path d="{clip}"/></clipPath>'
        inner = f'<g clip-path="url(#frame)">{content}</g>' + path(clip, width=8)
    used = "".join(pattern for name, pattern in PATTERNS.items() if f"url(#{name})" in content)
    defs = f"<defs>{used}{extra}</defs>" if used or extra else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
            f"{defs}{inner}</svg>\n")


def fill(x, y, w, h, colour, pattern=None):
    out = rect(x, y, w, h, colour, 0)
    return out + (rect(x, y, w, h, f"url(#{pattern})", 0) if pattern else "")


# ---------- Panels, 400 x 290 ----------


def road():
    ambulance = (
        path("M0 0H92L118 32H128V72H0Z", WHITE) + path("M88 10H94L112 33H88Z", PALE_SKY, 3) + rect(0, 42, 128, 11, GREEN, 3)
        + path("M34 12h12v9h9v12h-9v9h-12v-9h-9v-12h9z", GREEN, 3) + rect(62, -11, 20, 11, SKY, 3, 3)
        + circle(28, 74, 15, NAVY) + circle(28, 74, 5, WHITE, 3) + circle(100, 74, 15, NAVY) + circle(100, 74, 5, WHITE, 3))
    seated = person((282, 150), (282, 186), (284, 222), [[(262, 208), (244, 204)], [(298, 210), (312, 224)]],
                    [[(316, 224), (318, 256)], [(306, 230), (302, 260)]], SKIN_B, YELLOW, NAVY, face=-8)
    helper = person((206, 112), (208, 148), (196, 196), [[(226, 172), (240, 200)], [(230, 164), (262, 184)]],
                    [[(186, 226), (184, 256)], [(212, 224), (214, 256)]], SKIN_C, GREEN, INK, hair="bun", face=8)
    return (fill(0, 0, 400, 180, PALE_SKY, "sky") + sun(338, 56, 20) + cloud(190, 50, 0.7) + fill(0, 176, 400, 114, GREY, "grey")
            + path("M0 176H400") + path("M10 268H60M96 268H146", width=6).replace(INK, WHITE)
            + part("arrive", group(ambulance, 26, 124, 1.05))
            + path("M226 238H350V262H226Z", SAND) + seated + helper + bob(357, 264, 0.52, "reassuring", left=[(2, 62), (-8, 44)]))


def medical():
    lying = (path("M150 206Q152 176 184 176H330Q352 178 352 206V232H150Z", SKY) + rect(130, 226, 236, 22, "#c98d52") + path("M142 248V276M354 248V276", width=8)
             + path("M112 160Q112 146 126 146H150Q162 148 162 162V226H112Z", WHITE))
    resting = person((158, 160), (188, 188), (236, 196), [[(200, 200), (204, 206)]], [], SKIN_B, WHITE, NAVY, hair="short", hair_colour=HAIR_GREY, face=6, front_arm=False, size=24)
    blanket = path("M196 194Q250 178 352 196V232H190Q188 206 196 194Z", GREEN) + path("M196 194Q250 178 352 196V232H190Q188 206 196 194Z", "url(#leaf)", 0)
    carer = person((256, 92), (258, 130), (272, 186), [[(236, 158), (238, 200)], [(296, 142), (282, 102)]],
                   [], SKIN_C, YELLOW, NAVY, hair="long", face=-8)
    window = rect(28, 34, 92, 84, PALE_SKY) + sun(98, 58, 13, False) + path("M74 34V118M28 78H120", width=3) + rect(20, 116, 108, 10, WHITE)
    return (fill(0, 0, 400, 236, PALE_GREEN, "wall") + fill(0, 236, 400, 54, SAND) + path("M0 236H400") + window
            + rect(320, 150, 72, 8, "#c98d52") + path("M330 158V236M378 158V236", width=6)
            + lying + resting + carer + blanket + limb([(206, 198), (234, 204)], WHITE, 11) + circle(240, 204, 7, SKIN_B) + circle(248, 199, 7, SKIN_C) + part("ring", phone(281, 92, 12)) + circle(284, 103, 6, SKIN_C, 3)
            + part("rings", path("M298 74Q306 84 303 97M308 66Q320 82 315 103"))
            + bob(351, 151, 0.56, "reassuring"))


def violence():
    door = (path("M232 60H350V256H232Z", YELLOW) + path("M232 60H350V256H232Z", "url(#yellow)", 0) + part("leaf", path("M350 60L386 80V268L350 256Z", WHITE) + circle(360, 168, 4, YELLOW, 3))
            + path("M214 60H366L354 32H226Z", GREEN) + path("M252 32L246 60M290 32V60M328 32L334 60", width=3))
    first = person((132, 108), (134, 146), (136, 194), [[(108, 166), (100, 192)], [(160, 164), (176, 160)]],
                   [[(122, 226), (108, 256)], [(152, 224), (160, 256)]], SKIN_B, SKY, NAVY, hair="long", face=10)
    second = person((198, 100), (196, 138), (194, 192), [[(168, 150), (140, 150)], [(222, 166), (240, 176)]],
                    [[(182, 226), (172, 256)], [(212, 224), (222, 256)]], SKIN_C, WHITE, DEEP_GREEN, hair="bun", face=10)
    return (fill(0, 0, 400, 200, PALE_SKY, "sky") + cloud(80, 52, 0.8) + rect(204, 12, 210, 246, SAND) + rect(206, 14, 206, 242, "url(#sand)", 0)
            + door + tree(36, 214, 0.9) + fill(0, 200, 204, 60, PALE_GREEN) + path("M0 200H204") + fill(0, 256, 400, 34, PALE_GREEN) + path("M204 256H400") + path("M232 258L196 288H372L350 258Z", YELLOW, 3)
            + '<g class="closed-door" opacity="0">' + path("M232 60H350V256H232Z", WHITE) + path("M250 82H332V142H250ZM250 162H332V236H250Z", width=3) + circle(244, 160, 4, YELLOW, 3) + "</g>"
            + first + second + bob(306, 252, 0.72, "happy", left=[(4, 62), (-6, 40)], right=[(98, 86)]))


def home():
    door = (rect(136, 50, 124, 206, NAVY) + rect(148, 62, 100, 194, "#fff0c2") + path("M136 50L92 70V270L136 256Z", GREEN) + path("M126 78L104 88V150L126 144ZM126 166L104 172V240L126 232Z", width=3)
            + circle(102, 164, 4, YELLOW, 3))
    neighbour = person((200, 112), (200, 150), (200, 200), [[(172, 176), (166, 204)], [(228, 172), (258, 156)]],
                       [[(190, 226), (188, 250)], [(210, 226), (214, 250)]], SKIN_C, YELLOW, DEEP_SKY, hair="bun", hair_colour=HAIR_GREY, face=8, front_arm=False)
    neighbour += part("greet", limb([(200, 150), (228, 172), (258, 156)], YELLOW, 13) + circle(258, 156, 7.5, SKIN_C))
    return (fill(0, 0, 400, 256, "#fbe6b6") + fill(0, 256, 400, 34, GREY) + path("M0 256H400") + rect(290, 72, 74, 74, PALE_SKY) + path("M327 72V146M290 109H364", width=3) + rect(282, 144, 90, 10, WHITE)
            + door + neighbour + path("M130 262H266L278 280H118Z", GREEN, 3) + plant(60, 262, 1.1) + bob(326, 264, 0.6, "reassuring", left=[(6, 62), (-6, 46)], right=[(98, 86)]))


def cyber():
    big_phone = (rect(136, 22, 128, 246, NAVY, 6, 18) + rect(148, 44, 104, 196, WHITE, 4, 6) + rect(149, 45, 102, 194, "url(#sky)", 0, 6) + circle(200, 254, 5, WHITE, 3))
    shackle = "M176 140V112Q176 86 200 86T224 112V140"
    lock = part("shackle", path(shackle, width=20) + path(shackle, width=11).replace(INK, GREY)) + rect(162, 132, 76, 62, YELLOW, 5, 8) + circle(200, 156, 8, INK, 0) + path("M200 158V174", width=8)
    woman = person((66, 98), (72, 136), (66, 192), [[(96, 154), (132, 144)], [(100, 172), (152, 168)]],
                   [[(56, 226), (50, 256)], [(80, 224), (86, 256)]], SKIN_B, GREEN, NAVY, hair="long", face=10)
    return (fill(0, 0, 400, 256, "#ffe48a", "yellow") + fill(0, 256, 400, 34, WHITE) + path("M0 256H400") + big_phone + lock + woman
            + bob(328, 262, 1.0, "happy", left=[(2, 66), (-34, 54)], right=[(100, 88)]))


# ---------- How Bob helps, 300 x 220 ----------


def tell():
    speech = path("M112 26H270Q284 26 284 40V84Q284 98 270 98H150L122 118L128 98H112Q98 98 98 84V40Q98 26 112 26Z", WHITE)
    lines = path("M118 48H262M118 64H262M118 80H214", width=5)
    human = person((58, 104), (58, 142), (58, 214), [[(34, 170), (36, 200)], [(84, 164), (96, 144)]], [], SKIN_C, YELLOW, NAVY, face=8)
    return fill(0, 0, 300, 220, PALE_SKY, "sky") + speech + lines + human + phone(100, 134, 10, 1.1) + bob(222, 206, 0.76, "listening", left=[(6, 88)], right=[(98, 62), (92, 50)])


def check():
    def card(x, rotate):
        return group(rect(-34, -46, 68, 92, WHITE, 4, 5) + path("M-22 -28H22M-22 -14H22", width=4) + circle(0, 16, 19, GREEN) + path("M-9 16L-2 24L11 7", width=6).replace(INK, WHITE), x, 74, 1, rotate=rotate)

    return fill(0, 0, 300, 220, "#ffe48a", "yellow") + card(52, -7) + card(248, 7) + bob(150, 206, 1.2, "checking", left=[(0, 62), (-14, 50)], right=[(102, 88)])


def steps():
    board = rect(118, 24, 160, 172, WHITE, 5, 6)
    rows = "".join(circle(144, y, 12, YELLOW) + path(f"M168 {y - 6}H258M168 {y + 8}H{end}", width=5) for y, end in ((56, 236), (108, 250), (160, 206)))
    human = person((58, 96), (58, 134), (58, 214), [[(36, 166), (34, 198)], [(88, 150), (118, 134)]], [], SKIN_B, SKY, NAVY, hair="bun", face=8)
    return fill(0, 0, 300, 220, PALE_GREEN, "wall") + board + rows + human + bob(256, 206, 0.5, "reassuring")


# ---------- Cover street, 1200 x 560 ----------


def street():
    """The part that stands still. The pieces that move are drawn below, one file each."""

    def shop(x, w, top, wall, awning, floors):
        windows = "".join(rect(x + 22 + i * 58, top + 26 + f * 70, 34, 42, PALE_SKY) for f in range(floors) for i in range(int((w - 24) // 58)))
        stripes = "".join(path(f"M{x + i * w / 6} 372H{x + (i + 1) * w / 6}V398Q{x + (i + 0.5) * w / 6} 412 {x + i * w / 6} 398Z", awning if i % 2 else WHITE) for i in range(6))
        return rect(x, top, w, 470 - top, wall) + rect(x - 8, top - 12, w + 16, 14, WHITE) + windows + rect(x + 16, 404, w * 0.45, 66, NAVY) + rect(x + w * 0.62, 400, w * 0.24, 70, WHITE) + stripes

    return (fill(0, 0, 1200, 470, SKY, "sky") + sun(1040, 92, 44)
            + shop(20, 270, 210, SAND, GREEN, 2) + shop(310, 200, 270, PALE_GREEN, YELLOW, 1) + shop(700, 230, 236, "#ffe9a8", SKY, 1) + shop(950, 240, 190, PALE_SKY, GREEN, 2)
            + fill(0, 470, 1200, 90, GREY, "grey") + path("M0 470H1200") + path("M40 536H140M220 536H320M400 536H500M700 536H800M880 536H980M1060 536H1160", width=8).replace(INK, WHITE))


def rickshaw():
    body = (path("M0 -78Q4 -100 30 -100H92Q112 -98 122 -62L132 -30V0H0Z", YELLOW) + path("M-2 -40H132V0H0Z", GREEN) + path("M20 -86H56V-42H20ZM68 -86H90Q100 -84 106 -62L110 -42H68Z", PALE_SKY)
                + circle(26, 4, 17, NAVY) + circle(26, 4, 5, WHITE, 3) + circle(112, 4, 17, NAVY) + circle(112, 4, 5, WHITE, 3) + circle(134, -26, 6, WHITE, 3))
    return group(body, 5, 106)


def walker():
    return group(person((330, 372), (330, 410), (330, 462), [[(310, 436), (304, 462)], [(352, 434), (370, 410)]], [[(320, 494), (312, 522)], [(342, 494), (350, 522)]], SKIN_B, WHITE, NAVY, face=8), -285, -338)


def lady():
    return group(person((880, 372), (880, 410), (880, 462), [[(858, 436), (840, 414)], [(900, 436), (904, 462)]], [[(870, 494), (866, 522)], [(892, 494), (896, 522)]], SKIN_C, GREEN, DEEP_SKY, hair="long", face=-8), -825, -338)


FRAMES = {
    "road": "M7 12L394 5L390 284L11 279Z", "medical": "M10 6L391 11L394 280L6 285Z", "violence": "M6 9L392 6L395 283L12 281Z",
    "home": "M11 7L393 10L389 285L7 280Z", "cyber": "M8 11L390 6L394 281L10 285Z",
    "tell": "M6 9L294 5L291 214L9 211Z", "check": "M8 5L292 9L294 211L6 215Z", "steps": "M7 8L293 6L290 215L10 210Z",
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    art = {f"bob-{mood}": svg(100, 100, bob_head(mood)) for mood in ("happy", "listening", "checking", "reassuring")}
    art["bob-hero"] = svg(150, 130, group(bob(75, 122, 1, "happy", left=[(-4, 50), (-10, 26)], right=[(104, 88), (92, 98)])))
    art["street"] = svg(1200, 560, street())
    art["cloud"] = svg(124, 56, cloud(64, 38))
    art["rickshaw"] = svg(152, 134, rickshaw())
    art["walker"] = svg(100, 196, walker())
    art["lady"] = svg(100, 196, lady())
    for draw in (road, medical, violence, home, cyber):
        art[draw.__name__] = svg(400, 290, draw(), FRAMES[draw.__name__])
    for draw in (tell, check, steps):
        art[draw.__name__] = svg(300, 220, draw(), FRAMES[draw.__name__])
    for name, text in art.items():
        (OUT / f"{name}.svg").write_text(text, encoding="utf-8", newline="\n")
    print(f"{len(art)} drawings in {OUT}")


if __name__ == "__main__":
    main()
