"""Turns the drawing into room.svg (plays on the profile) and inside.svg (you can touch things)."""
import math, os, random, sys
import numpy as np
from draw import *


def paths(img, on, step=6):
    """Rectangles of equal colour, one <path> per colour."""
    q = np.clip(np.round(img * 255 / step) * step, 0, 255).astype(int)
    code = np.where(on, q[..., 0] << 16 | q[..., 1] << 8 | q[..., 2], -1)
    by, live = {}, {}
    for y in range(H + 1):
        runs = {}
        if y < H:
            r = code[y]; cut = np.flatnonzero(np.diff(r)) + 1
            runs = {(a, b - a, r[a]): y for a, b in zip([0, *cut], [*cut, W]) if r[a] >= 0}
        # a run that repeats on the next row grows into a taller rectangle
        for k in [k for k in live if k not in runs]:
            by.setdefault(k[2], []).append((live.pop(k), k[0], k[1], y))
        for k in runs:
            live.setdefault(k, y)
    out = []
    for c, rects in by.items():
        d, px, py = [], 0, 0
        for y, x, w, end in sorted(rects):
            d.append(f"m{x - px} {y - py}h{w}v{end - y}h-{w}"); px, py = x, end
        h = f"{c:06x}"; h = h[::2] if h[0] == h[1] and h[2] == h[3] and h[4] == h[5] else h
        out.append(f'<path fill="#{h}" d="{"".join(d).replace(" -", "-")}"/>')
    return "".join(out)


def bits(m, c):
    return paths(np.ones((H, W, 3)) * hexc(c), m, step=1)


def lit(L, step=6):
    """A layer in the dark, then each light added on top."""
    s = paths(L.base(), L.on, 3)
    for k in LIGHTS:
        add = L.light(k); on = (np.round(add * 255 / step) > 0).any(-1)
        if on.any():
            s += f'<g class="{k} add">{paths(add, on, step)}</g>'
    return s


def box(x, y, w, h, c, extra=""): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"{extra}/>'


def outside():
    rnd = random.Random(2); s = ""
    for day in (False, True):
        s += '<g class="day">' if day else "<g>"
        s += paths(sky(day), rect(123, 9, 158, 87), 4)
        far, fw = skyline(3, 84, 12, 30, 7, 14); near, nw = skyline(8, 92, 8, 26, 9, 18)
        clip = rect(123, 9, 158, 87)
        s += bits(far & clip, "#a0608c" if day else "#1c1440")
        if not day:
            for i, c in enumerate(("#b8924e", "#a87840", "#5f86b8")):
                m = np.zeros((H, W), bool)
                for x, y in fw[i::3]: m[y, x] = True
                s += bits(m & clip & far, c)
        # the late train
        t = "".join(box(k * 23, 0, 22, 6, "#e8e6ff" if not day else "#ffe8d8") + "".join(box(k * 23 + 2 + j * 4, 1, 3, 3, "#ffc860" if not day else "#9a6a90") for j in range(5)) + box(k * 23, 5, 22, 1, "#d8527c") for k in range(4))
        s += f'<g transform="translate(0 70)"><g class="train">{t}</g></g>' + box(123, 76, 158, 2, "#0a0820" if not day else "#4a2c5c")
        s += "".join(box(x, 78, 2, 12, "#0a0820" if not day else "#4a2c5c") for x in range(132, 284, 26))
        near = near & (Y > 77) | near & (skyline(8, 92, 8, 26, 9, 18)[0] & (Y > 77))
        s += bits(near & clip, "#5c3a6c" if day else "#0e0a26")
        for i, c in enumerate(("#ffd27a", "#ffb05a", "#8ac0ff", "#ffe6b0")):
            m = np.zeros((H, W), bool)
            for x, y in nw[i::4][::4 if day else 1]: m[y, x] = True
            m &= clip & near
            s += f'<g class="tw" style="animation-delay:-{i * 2.3}s">{bits(m, c)}</g>' if i == 1 and not day else bits(m, c)
        s += "</g>"
    for i, (n, c, ln, sp) in enumerate(((46, "#5b62a8", 3, 1.1), (30, "#8f98dc", 5, .8), (12, "#d8deff", 6, .6))):
        d = "".join(f"M{x} {y}h1v{ln // 2}h-1v{ln - ln // 2}h-1v-{ln - ln // 2}h1z" for x, y in ((rnd.randrange(124, 284), rnd.randrange(0, 96)) for _ in range(n)))
        s += f'<g class="nite"><g class="rain" style="animation-duration:{sp}s"><path fill="{c}" d="{d}"/><path transform="translate(24 -96)" fill="{c}" d="{d}"/><path transform="translate(-24 96)" fill="{c}" d="{d}"/></g></g>'
    return s


GROW = {}


def grow(at):
    """Appears part way through a loop and stays until everything clears together."""
    n = round(at * 100, 1); return GROW.setdefault(n, f"g{len(GROW)}")


def growing():
    return "".join(f"@keyframes {c}{{0%{{opacity:0}}{n}%,96%{{opacity:1}}96.1%,100%{{opacity:0}}}}.{c}{{animation:{c} 16s steps(1) 2s infinite backwards}}" if n else f".{c}{{opacity:1}}" for n, c in GROW.items())


def code():
    """Lines of code typed one word at a time."""
    rnd = random.Random(12); s = ""
    s += box(140, 86, 124, 5, "#1c2048") + "".join(box(143 + i * 4, 88, 2, 2, c) for i, c in enumerate(("#f0705a", "#f8c050", "#5fd8a8")))
    s += box(158, 87, 24, 4, "#2a3068") + box(161, 88, 14, 1, "#a8b4f0") + box(140, 91, 19, 44, "#161a3a") + box(231, 91, 1, 44, "#2a3068")
    for i in range(12):
        ind = [0, 3, 3, 5, 5, 3, 0, 3, 5, 5, 3, 0][i]
        s += box(142 + ind, 94 + i * 3 + i // 3, [9, 8, 10, 7, 9, 6, 11, 9, 7, 8, 5, 8][i], 1, "#e0e6ff" if i == 4 else "#4c56a0")
    pal = ["#f07aa8", "#7fe0e8", "#ffd890", "#b8a4ff", "#e8ecff", "#7fe0e8", "#8af0b8"]
    n = 0; T = 0
    for i, ind in enumerate((0, 4, 8, 8, 12, 12, 8, 4, 4, 0, 4, 8)):
        x, y = 167 + ind, 94 + i * 3 + i // 3 * 1
        s += box(162, y, 2, 1, "#39407c")
        for k in range(rnd.randrange(2, 5)):
            w = rnd.randrange(4, 14)
            if x + w > 229: break
            s += box(x, y, w, 1, pal[rnd.randrange(7)], f' class="{grow(T / 16)}"'); x += w + 2; T += .22; n += 1
        T += .1
    for i, h in enumerate((7, 11, 9, 14, 12, 18, 16, 21)):
        s += box(235 + i * 3.5, 116 - h, 2.5, h, "#6ff0e8" if i % 2 else "#8a6cff", f' class="bar" style="animation-delay:-{i * .7:.1f}s"')
    s += box(234, 117, 28, 1, "#4c56a0") + "".join(box(235, 121 + i * 3, w, 1, "#4c56a0") for i, w in enumerate((22, 15, 25, 18)))
    return s


def hello():
    s = box(140, 86, 124, 49, "#10142e")
    a, b = "Senior software engineer", "AI, blockchain, full-stack"
    s += bits(text(202 - width(a) // 2, 88, a), "#ffe6b8") + bits(text(202 - width(b) // 2, 95, b), "#7ff0ea")
    s += box(144, 107, 30, 1, "#4c56a0") + box(230, 107, 30, 1, "#4c56a0")
    for i in range(14):  # a quiet waveform either side of the head
        for x in (146 + i * 2, 231 + i * 2):
            h = 3 + round(5 * abs(math.sin(i * .9)) + 3 * abs(math.sin(i * 2.1)))
            s += box(x, 121 - h, 1, h * 2, "#8a6cff" if i % 3 else "#f07aa8", f' class="wave2" style="animation-delay:-{(i * 7 % 10) / 10:.1f}s"')
    return s


def small_screen():
    s = "".join(box(77, 108 + i * 7, 36, 1, "#1e2650") for i in range(4)) + box(76, 107, 1, 25, "#5a68b0") + box(76, 131, 38, 1, "#5a68b0")
    rnd = random.Random(3); y0 = 109
    for i in range(35):
        y = 109 + 19 * (1 - math.exp(-i / 9)) + rnd.choice([0, 0, 1, -1]) * (i > 2)
        s += box(78 + i, min(round(y), 129), 1, 2, "#ffc05a", f' class="{grow(i / 48)}"')
    return s + box(100, 107, 12, 1, "#7fe0e8") + box(105, 109, 7, 1, "#4c56a0")


def net():
    s = ""
    for i, (a, b) in enumerate(edges()):
        if i % 3 == 0 or i % 7 == 0:
            col = 0 if a[0] == 311 else 1 if a[0] == 331 else 2
            s += f'<g class="pu" style="animation-delay:{col * .4 + (i % 4) * 1.6:.1f}s">{bits(line(a, b), "#a070ff" if i % 2 else "#58d8f0")}</g>'
    for c, col in enumerate(nodes()):
        for j, (x, y) in enumerate(col):
            s += box(x - 2, y - 2, 5, 5, "#6a48e0") + box(x - 1, y - 1, 3, 3, "#c0a8ff") + box(x - 1, y - 1, 3, 3, "#ffffff", f' class="no" style="animation-delay:{c * .4 + j % 2 * 1.6:.1f}s"')
    return s


def spin(kind, frames=16):
    """A point cloud, really rotated, drawn once per frame."""
    s = ""; pts = []
    if kind == "s1":
        for i in range(56):
            y = 1 - 2 * (i + .5) / 56; r = math.sqrt(1 - y * y); t = i * 2.399963; pts.append((r * math.cos(t) * 10.5, y * 10.5, r * math.sin(t) * 10.5))
    else:
        for i in range(34):
            for h in (0, math.pi):
                t = i / 34 * math.pi * 3 + h; pts.append((9 * math.cos(t), 10.5 - i * .64, 9 * math.sin(t)))
            if i % 4 == 0:
                pts += [(f * 9 * math.cos(i / 34 * math.pi * 3), 10.5 - i * .64, f * 9 * math.sin(i / 34 * math.pi * 3)) for f in (-.6, -.2, .2, .6)]
    sym = math.pi if kind == "s2" else 2 * math.pi
    for f in range(frames):
        a = f / frames * sym; g = [np.zeros((H, W), bool) for _ in range(3)]
        for x, y, z in pts:
            X2, Z2 = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)
            g[0 if Z2 < -4 else 1 if Z2 < 5 else 2][int(round(69 + y * .98 + Z2 * .12)), int(round(340 + X2))] = True
        g[0] &= ~(g[1] | g[2]); g[1] &= ~g[2]
        s += f'<g class="fr" style="animation-delay:{f * .15 - 2.4:.2f}s">{bits(g[0], "#1f6a80")}{bits(g[1], "#40c8dc")}{bits(g[2], "#e0ffff")}</g>'
    return f'<g class="{kind}">{s}</g>'


def beam():
    m = poly((331, 81), (349, 81), (352, 62), (328, 62)) & (DITHER < .28)
    return f'<g opacity=".5">{bits(m, "#2a8ca8")}</g>'


def rack():
    s = ""; rnd = random.Random(6)
    for i in range(4):
        y = 107 + i * 11
        for k in range(5):
            s += box(40 + k * 3, y, 2, 1, rnd.choice(["#ffb84a", "#6ff0e8", "#6ff0e8", "#8af0a0"]), f' class="led" style="animation-duration:{rnd.choice([.7, 1.1, 1.7, 2.3])}s;animation-delay:-{rnd.random() * 2:.1f}s"')
        s += box(40, y + 2, rnd.choice([8, 11, 14]), 1, "#8a5cff")
    return s


def fans():
    s = ""
    for cx in (336, 357):
        for f in range(4):
            m = np.zeros((H, W), bool)
            for b in range(3):
                a = f / 4 * 2 * math.pi / 3 + b * 2 * math.pi / 3
                m |= line((cx, 177), (cx + 7 * math.cos(a), 177 + 7 * math.sin(a)), w=2)
            s += f'<g class="fan" style="animation-delay:{f * .08 - .32:.2f}s">{bits(m, "#7a58e8")}</g>'
        for i, c in enumerate(("#ff5ab0", "#8a5cff", "#40d0f0", "#8a5cff")):
            s += f'<g>{bits(arc(cx - 9, 168, cx + 9, 186, i * 90, i * 90 + 90), c)}</g>'
        s += box(cx - 1, 176, 3, 3, "#d8c8ff")
    return s


def flat(L, on, step=5):
    """The same layer with its lights already added up: far less for a browser to draw."""
    img = L.base()
    for k in on:
        img = img + L.light(k)
    return np.clip(img, 0, 1)


def frames(layers, on, names):
    """Draw what the frames share once, then only what moves."""
    im = [flat(L, on) for L in layers]; same = np.ones((H, W), bool)
    for a, L in zip(im[1:], layers[1:]):
        same &= (np.abs(a - im[0]).max(-1) < .004) & (L.on == layers[0].on)
    s = paths(im[0], layers[0].on & same, 5)
    return s + "".join(f'<g class="{n}">{paths(a, L.on & ~same, 5)}</g>' for a, L, n in zip(im, layers, names))


NIGHT = ("neon", "screen", "lamp", "holo", "tower"); DAY = ("neon", "screen", "holo", "tower", "dawn")


CURSOR = ["o..........", "oo.........", "owo........", "owwo.......", "owwwo......", "owwwwo.....", "owwwwwo....", "owwwwwwo...", "owwwwwwwo..", "owwwwwwwwo.", "owwwwwooooo", "owwowwo....", "owo.owwo...", "oo..owwo...", "o....owwo..", ".....oo...."]


def whole(layers, on):
    img, m = np.zeros((H, W, 3)), np.zeros((H, W), bool)
    for L in layers:
        img = np.where(L.on[..., None], flat(L, on), img); m |= L.on
    return img, m


def demo(R, bot, asleep, awake, P, Hd):
    """A cursor shows visitors that the room answers: it flicks the lamp, then wakes the cat."""
    lit_, m = whole((R, bot, asleep, P, Hd), NIGHT); dark, _ = whole((R, bot, asleep, P, Hd), [k for k in NIGHT if k != "lamp"])
    up, _ = whole((R, bot, awake, P, Hd), NIGHT)
    glass = rect(140, 86, 124, 49) & ~(P.on | Hd.on) | rect(74, 105, 42, 29) | rect(301, 11, 84, 42) | rect(325, 161, 42, 32) | rect(328, 58, 25, 24)
    s = "".join(f'<g class="{n}">{paths(im, m & ~glass & (np.abs(im - lit_).max(-1) > .012), 5)}</g>' for n, im in (("dark", dark), ("up", up)))
    pic = "".join(box(i, j, 1, 1, "#12101f" if ch == "o" else "#ffffff") for j, row in enumerate(CURSOR) for i, ch in enumerate(row) if ch != ".")
    ring = "".join(box(x, y, w, h, "#fff3c0") for x, y, w, h in ((-8, -1, 4, 1), (5, -1, 4, 1), (0, -9, 1, 4), (0, 4, 1, 4), (-6, -7, 2, 2), (5, -7, 2, 2), (-6, 4, 2, 2)))
    return s + f'<g class="cur"><g class="ring">{ring}</g>{pic}</g>'


def alone():
    """The profile picture: night and morning, plus the lights coming on one by one."""
    R, P, Hd, bot, happy = room(), person(), head(), robot(), robot(True)
    tails = ("tail0", "tail1", "tail2"); zzz = "".join(f'<g class="zz" style="animation-delay:{i * 1.2}s">{bits(text(336 + i * 3, 128, "Z"), "#fff0c8")}</g>' for i in range(3))
    asleep, awake = ([cat(k, sw) for sw in (-1, 0, 1)] for k in ("sleep", "awake"))
    back = lambda on, b: (lambda img: paths(img, R.on | b.on, 5))(np.where(b.on[..., None], flat(b, on), flat(R, on)))
    s = outside() + f'<g class="late">{back(NIGHT, bot)}</g><g class="day">{back(DAY, happy)}</g>'
    s += net() + f'{small_screen()}<g class="code">{code()}</g><g class="hello">{hello()}</g>' + rack() + fans() + beam() + spin("s1")
    s += "".join(f'<g class="steam" style="animation-delay:{i * 1.1}s">{box(286 + i * 2, 132, 1, 2, "#a8b0e8")}{box(287 + i * 2, 129, 1, 2, "#8088c0")}</g>' for i in range(3))
    s += f'<g class="late">{frames(asleep, NIGHT, tails)}<g class="zs">{zzz}</g>{paths(flat(P, NIGHT), P.on, 5)}<g class="nod">{paths(flat(Hd, NIGHT), Hd.on, 5)}</g></g>'
    s += f'<g class="day">{frames(awake, DAY, tails)}<g class="blink">{box(306, 130, 3, 2, "#d8884e")}{box(312, 130, 3, 2, "#d8884e")}</g>{paths(flat(P, DAY), P.on, 5)}<g class="nod">{paths(flat(Hd, DAY), Hd.on, 5)}</g></g>'
    s += demo(R, bot, asleep[1], awake[1], P, Hd)
    for i, on in enumerate(((), ("tower",), ("tower", "neon"), ("tower", "neon", "screen"))):
        img = flat(R, on); m = R.on.copy()
        for L in (bot, asleep[1], P, Hd):
            img = np.where(L.on[..., None], flat(L, on), img); m |= L.on
        s += f'<g class="boot b{i}">{paths(img, m, 5)}</g>'
    return s


def cats():
    s = ""
    for kind, cls in (("sleep", "asleep"), ("awake", "awake")):
        s += f'<g class="{cls}">'
        frames = (0, -1, 0, 1)
        whole = {sw: cat(kind, sw) for sw in (0, -1, 1)}
        for i, sw in enumerate((-1, 0, 1)):
            s += f'<g class="tail{i}">{lit(whole[sw])}</g>'
        if kind == "awake":
            C = whole[0]; s += f'<g class="blink">{box(306, 130, 3, 2, "#d8884e")}{box(312, 130, 3, 2, "#d8884e")}</g>'
        else:
            for i in range(3):
                s += f'<g class="zz" style="animation-delay:{i * 1.2}s">{bits(text(336 + i * 3, 128, "Z"), "#fff0c8")}</g>'
        s += "</g>"
    return s


def candles():
    """The side screen's other view."""
    s = "".join(box(77, 108 + i * 7, 36, 1, "#1e2650") for i in range(4)); rnd = random.Random(5); y = 126
    for i in range(9):
        up = i not in (2, 5); h = rnd.randrange(3, 7) if up else 3; top = y - h if up else y
        s += f'<g class="{grow(i / 24)}">{box(79 + i * 4, top - 2, 1, h + 4, "#5a68b0")}{box(78 + i * 4, top, 3, h, "#5fe0a0" if up else "#ff6a8a")}</g>'
        y = max(top if up else y + h, 113)
    return s


def flowers(at, c):
    F = Layer()
    for x, y in at:
        F.put(rect(x - 1, y, 3, 1) | rect(x, y - 1, 1, 3), c, flat=True, neon=1.4, holo=1.6); F.emit(rect(x, y, 1, 1), "base", "#ffe08a")
    return lit(F)


DUCK = ["...yyyy....", "..yykyyy...", "oooyyyyy...", "..yyyyyy..y", ".yyyyyyyyyy", ".yyyyyyyyyy"]
COIN = ["..ggggg..", ".gGGGGGg.", "gGGwGGGGg", "gGwGGGGGg", "gGwGGGGGg", "gGGGGGGGg"]
KITTEN = [".b.....b.", ".bb...bb.", ".bbbbbbb.", ".beybbey.", ".beybbey.", ".bbbpbbb."]


def drawer(i):
    """Slides out towards you, with something inside."""
    y = 158 + i * 12; D = Layer(z=8)
    D.put(rect(12, y, 58, 6), "#1a0e18", flat=True, every=.3)
    rows, pal, x = ((DUCK, dict(y="#ffd23c", k="#1a1020", o="#ff8a3c"), 34), (COIN, dict(g="#c8862c", G="#ffc84a", w="#fff4c0"), 36), (KITTEN, dict(b="#4a4468", e="#b8f27a", y="#17102a", p="#f08a90"), 36))[i]
    m, parts = art(x, y - 1, rows, pal, D, every=.8)
    for k, q in parts.items(): D.glow["base"][q] = hexc(pal[k]) * (.85 if i < 2 else 1)
    f = rect(11, y + 5, 60, 10); D.put(f, "#9a625a", flat=True, every=.8); D.put(rect(11, y + 5, 60, 1), "#d09080", every=1); D.put(rect(11, y + 14, 60, 1), "#50302f")
    D.put(rect(34, y + 9, 14, 2), "#e8b888", flat=True); D.put(rect(11, y + 15, 60, 1), "#160c14", flat=True, every=.2)
    for m, c in ((f, "#3c2632"), (rect(11, y + 5, 60, 1), "#7a4e58"), (rect(11, y + 14, 60, 1), "#24141e"), (rect(34, y + 9, 14, 2), "#b08860")): D.emit(m, "base", c)
    return lit(D)


def open_book():
    B = Layer(); B.put(rect(55, 63, 6, 23), "#1c1430", flat=True, every=.3)
    s = lit(B); b = box(49, 57, 19, 1, "#4a62b8") + box(48, 50, 1, 7, "#4a62b8") + box(68, 50, 1, 7, "#4a62b8")
    b += box(49, 49, 9, 8, "#e8dcf4") + box(59, 49, 9, 8, "#fff4ff") + box(58, 50, 1, 8, "#9a86b8")
    b += "".join(box(x, 51 + j * 2, w, 1, "#8a6cff") for x in (50, 60) for j, w in enumerate((7, 5, 6)))
    b += "".join(f'<g class="spark" style="animation-delay:-{k * .5}s">{box(x, y, 1, 1, "#7ff4f0")}</g>' for k, (x, y) in enumerate(((46, 54), (71, 52), (53, 60), (65, 61))))
    return s + f'<g class="float">{b}</g>'


NOTE = ["..nnn", "..n.n", "..n.n", "nnnnn", "nn.nn"]


def music():
    s = ""
    for x in (124, 268):
        ring = lambda r, c: bits(arc(x + 5.5 - r, 138.5 - r, x + 5.5 + r, 138.5 + r, 0, 360), c)
        s += f'<g class="thump">{box(x + 3, 136, 6, 6, "#ff7ac0")}{ring(5, "#8a5cff")}</g>' + box(x + 5, 130, 2, 2, "#7ff4f0")
        for k, c in enumerate(("#7fe0e8", "#ffd890", "#f07aa8")):
            s += f'<g class="note" style="animation-delay:-{k * 1.1 + (x > 200) * .5:.1f}s">' + "".join(box(x + 2 + k * 2 + i, 120 + j, 1, 1, c) for j, r in enumerate(NOTE) for i, ch in enumerate(r) if ch == "n") + "</g>"
    return s


def fireflies():
    at = ((280, 176), (288, 158), (299, 166), (308, 154), (313, 172), (276, 162), (295, 180), (304, 186))
    return "".join(f'<g class="fly" style="animation-delay:-{k * .7:.1f}s;animation-duration:{3 + k % 3}s">{box(x - 1, y, 3, 1, "#8a9a30")}{box(x, y - 1, 1, 3, "#8a9a30")}{box(x, y, 1, 1, "#faffb0")}</g>' for k, (x, y) in enumerate(at))


def hand(up):
    """Enrique waves without looking away from the screen."""
    A = Layer(z=26); dx = 4 if up else 0
    sleeve = poly((230, 152), (238, 160), (253, 146), (251 + dx // 2, 132), (244 + dx // 2, 132), (243, 143)); A.put(sleeve, "#6a59b0", 5); rim(A, sleeve, screen=1.8, neon=100.5, lamp=100.5)
    x = 247 + dx; A.put(rect(x - 3, 124, 7, 8), "#b87858", 3)
    for i, h in enumerate((3, 4, 4, 3)): A.put(rect(x - 3 + i * 2, 124 - h, 1, h), "#c88868", flat=True)
    A.put(rect(x - 5, 126, 2, 3), "#c88868", flat=True)
    skin = A.on & (Y < 132) & ~sleeve; A.emit(skin, "base", "#96604f"); A.emit(skin & ~sh(skin, 1, 0) | skin & ~sh(skin, 0, 1), "base", "#d09a88")
    return lit(A)


def art_():
    s = outside() + lit(room())
    s += f'<g class="books">{open_book()}</g><g class="vine">{flowers(((88, 66), (92, 60), (98, 58), (103, 63), (107, 69), (84, 72), (96, 67), (106, 80), (86, 84), (103, 92)), "#ff8ac8")}</g>'
    s += f'<g class="cactus">{flowers(((302, 65), (316, 62), (309, 60), (306, 68), (311, 72)), "#ff6aa8")}</g>'
    s += f'<g class="net">{net()}</g>'
    s += f'<g class="screen"><g class="plot">{small_screen()}</g><g class="market">{candles()}</g><g class="code">{code()}</g><g class="hello">{hello()}</g></g>'
    s += f'<g class="rack">{rack()}</g>' + "".join(f'<g class="{n}">{drawer(i)}</g>' for i, n in enumerate(("duck", "coin", "kitten"))) + f'<g class="music">{music()}</g><g class="flies">{fireflies()}</g>' + f'<g class="tower">{fans()}</g><g class="holo">{beam()}{spin("s1")}{spin("s2")}</g>'
    s += "".join(f'<g class="steam" style="animation-delay:{i * 1.1}s">{box(286 + i * 2, 132, 1, 2, "#a8b0e8")}{box(287 + i * 2, 129, 1, 2, "#8088c0")}</g>' for i in range(3))
    s += '<g class="hot">' + "".join(f'<g class="puff" style="animation-delay:-{i * .45:.2f}s">{box(284 + i * 3 % 8, 131, 2, 2, "#c8d0ff")}{box(285 + i * 3 % 8, 127, 2, 3, "#8890d0")}</g>' for i in range(6)) + "</g>"
    s += f'<g class="rest">{lit(robot())}</g><g class="wave">{lit(robot(True))}</g>'
    s += cats() + lit(person()) + f'<g class="nod">{lit(head())}</g><g class="hi"><g class="hand0">{hand(False)}</g><g class="hand1">{hand(True)}</g></g>'
    return s


COMMON = """
svg{background:#0b0918}
.add{mix-blend-mode:plus-lighter}
@keyframes rain{to{transform:translate(-24px,96px)}}.rain{animation:rain 1s steps(12) infinite}
@keyframes train{0%{transform:translateX(290px)}45%,100%{transform:translateX(20px)}}.train{animation:train 17s steps(270) 5s infinite backwards}
@keyframes tw{0%,60%{opacity:1}61%,100%{opacity:.25}}.tw{animation:tw 7s steps(1) infinite}
@keyframes bar{50%{transform:scaleY(.6)}}.bar{transform-box:fill-box;transform-origin:bottom;animation:bar 4s steps(5) infinite}
.wave2{transform-box:fill-box;transform-origin:center;animation:bar 1s steps(4) infinite}
@keyframes fr{0%{opacity:1}6.6%,100%{opacity:0}}.fr{opacity:0;animation:fr 2.4s steps(1) infinite}
@keyframes fan{0%{opacity:1}26%,100%{opacity:0}}.fan{opacity:0;animation:fan .32s steps(1) infinite}
@keyframes led{0%{opacity:1}50%,100%{opacity:.2}}.led{animation:led 1s steps(1) infinite}
@keyframes pu{0%{opacity:1}7%,100%{opacity:0}}.pu,.no{opacity:0;animation:pu 6.4s steps(1) infinite}.no{animation-duration:3.2s;animation-name:no}@keyframes no{0%{opacity:1}14%,100%{opacity:0}}
@keyframes steam{0%{opacity:0;transform:none}25%{opacity:.7}100%{opacity:0;transform:translateY(-8px)}}.steam{opacity:0;animation:steam 3.3s steps(8) infinite}
@keyframes zz{0%{opacity:0;transform:none}15%{opacity:1}100%{opacity:0;transform:translate(5px,-14px)}}.zz{opacity:0;animation:zz 3.6s steps(9) infinite}
@keyframes t0{0%,24.9%{opacity:1}25%,100%{opacity:0}}@keyframes t1{0%,24.9%{opacity:0}25%,49.9%{opacity:1}50%,74.9%{opacity:0}75%,100%{opacity:1}}@keyframes t2{0%,49.9%{opacity:0}50%,74.9%{opacity:1}75%,100%{opacity:0}}
.tail0,.tail2{opacity:0}.tail0{animation:t0 3.2s steps(1) infinite}.tail1{animation:t1 3.2s steps(1) infinite}.tail2{animation:t2 3.2s steps(1) infinite}
@keyframes blink{0%,94%{opacity:0}95%,100%{opacity:1}}.blink{animation:blink 4.3s steps(1) infinite}
@keyframes nod{0%{transform:none}50%,100%{transform:translateY(1px)}}.nod{animation:nod 1.5s steps(1) infinite}
@keyframes on{0%{opacity:0}100%{opacity:1}}
@keyframes flick{0%,20%,34%,58%{opacity:0}12%,28%,46%,70%,100%{opacity:1}}
.neon{animation:flick 1.1s steps(1) .9s backwards}.lamp{animation:on .01s 2.6s backwards}.screen{animation:on .01s 1.9s backwards}.tower{animation:on .01s .5s backwards}.holo{animation:flick .7s steps(1) 3s backwards}
"""
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}.fr:first-child,.fan:first-child{opacity:1}}"

# On the profile the room runs a 44 second day by itself.
def moments():
    p = lambda t: f"{t / 44 * 100:.2f}%"
    show = lambda n, a, b: f"@keyframes {n}{{0%{{visibility:hidden}}{p(a)}{{visibility:visible}}{p(b)},100%{{visibility:hidden}}}}.{n}{{visibility:hidden;animation:{n} 44s steps(1) infinite}}"
    spots_ = [(5.0, 262, 214), (6.3, 357, 108), (8.5, 357, 108), (9.4, 324, 138), (10.6, 324, 138), (12, 200, 196), (14, 200, 196)]
    walk = "".join(f"{p(t)}{{visibility:visible;transform:translate({x}px,{y}px)}}" for t, x, y in spots_)
    clicks = "".join(f"{p(t)}{{opacity:1}}{p(t + .3)}{{opacity:0}}" for t in (6.6, 8.0, 9.7, 12.3, 12.9, 13.5))
    return (show("dark", 6.6, 8.0) + show("up", 9.7, 15) + f"@keyframes zs{{0%{{opacity:1}}{p(9.7)}{{opacity:0}}{p(15)},100%{{opacity:1}}}}.zs{{animation:zs 44s steps(1) infinite}}" + f"@keyframes cur{{0%,{p(4.98)}{{visibility:hidden;transform:translate(262px,214px)}}{walk}{p(14.02)},100%{{visibility:hidden;transform:translate(200px,196px)}}}}"
            f".cur{{visibility:hidden;animation:cur 44s cubic-bezier(.4,0,.2,1) infinite}}@keyframes ring{{0%{{opacity:0}}{clicks}100%{{opacity:0}}}}.ring{{opacity:0;animation:ring 44s steps(1) infinite}}")


ALONE = """
@keyframes day{0%,56%{opacity:0;visibility:hidden}56.1%{opacity:0;visibility:visible}62%,92%{opacity:1;visibility:visible}97.9%{opacity:0;visibility:visible}98%,100%{opacity:0;visibility:hidden}}
@keyframes late{0%,62%{visibility:visible}62.1%,91.9%{visibility:hidden}92%,100%{visibility:visible}}
@keyframes nite{0%,56%{opacity:1;visibility:visible}60%{opacity:0;visibility:visible}60.1%,95%{opacity:0;visibility:hidden}97%,100%{opacity:1;visibility:visible}}
@keyframes hi{0%,34%{visibility:hidden}34.1%,56%{visibility:visible}56.1%,100%{visibility:hidden}}
.day{animation:day 44s steps(6) infinite}.late{animation:late 44s steps(1) infinite}.nite{animation:nite 44s steps(4) infinite}.hello{animation:hi 44s steps(1) infinite}
.boot{visibility:hidden}.b0{animation:b0 3s steps(1)}.b1{animation:b1 3s steps(1)}.b2{animation:b2 3s steps(1)}.b3{animation:b3 3s steps(1)}
@keyframes b0{0%,18%{visibility:visible}18.1%,100%{visibility:hidden}}
@keyframes b1{0%,18%{visibility:hidden}18.1%,32%{visibility:visible}32.1%,37%{visibility:hidden}37.1%,42%{visibility:visible}42.1%,46%{visibility:hidden}46.1%,52%{visibility:visible}52.1%,100%{visibility:hidden}}
@keyframes b2{0%,32%{visibility:hidden}32.1%,37%{visibility:visible}37.1%,42%{visibility:hidden}42.1%,46%{visibility:visible}46.1%,52%{visibility:hidden}52.1%,70%{visibility:visible}70.1%,100%{visibility:hidden}}
@keyframes b3{0%,70%{visibility:hidden}70.1%,100%{visibility:visible}}
"""


# id, name, then every place you can click it
SPOTS = [("neon", "Neon sign", (12, 16, 102, 30)), ("sky", "Weather", (125, 11, 154, 72)), ("mon", "Screen", (138, 84, 128, 56)), ("bulb", "Desk lamp", (341, 97, 50, 51)),
         ("kitty", "Cat", (297, 124, 44, 24)), ("bot", "Robot", (14, 64, 28, 22)), ("orb", "Hologram", (322, 57, 36, 31)), ("pc", "Computer", (322, 158, 48, 38)),
         ("wall", "Neural network", (298, 8, 90, 48)), ("rack", "Servers", (6, 100, 56, 48)), ("side", "Side screen", (72, 103, 46, 34)), ("mug", "Coffee", (283, 127, 14, 21)),
         ("vine", "Trailing plant", (82, 54, 30, 44)), ("cactus", "Cactus", (300, 58, 18, 30)), ("fern", "Floor plant", (272, 156, 46, 41)), ("books", "Books", (45, 60, 36, 26)),
         ("tunes", "Speakers", (123, 125, 14, 23), (267, 125, 14, 23)), ("me", "Enrique", (184, 101, 34, 40), (162, 141, 80, 54)),
         ("top", "Top drawer", (12, 157, 58, 12)), ("middle", "Middle drawer", (12, 169, 58, 12)), ("bottom", "Bottom drawer", (12, 181, 58, 13))]


def controls():
    # each switch is its own box: Safari misplaces positioned HTML inside SVG
    s = ""
    for i, n, *at in SPOTS:
        for k, (x, y, w, h) in enumerate(at):
            tag = f'label xmlns="http://www.w3.org/1999/xhtml" for="{i}"' if k else f'input xmlns="http://www.w3.org/1999/xhtml" type="checkbox" id="{i}" aria-label="{n}"'
            s += f'<foreignObject x="{x}" y="{y}" width="{w}" height="{h}"><{tag} title="{n}" style="width:{w}px;height:{h}px"/></foreignObject>'
    a, b = "Click around the room.", "Back to GitHub"
    s += f'<g class="hint">{bits(text(10, 201, a), "#c8b8f0")}</g>'
    return s + f'<a href="https://github.com/ejportega"><rect x="{386 - width(b)}" y="197" width="{width(b) + 8}" height="11" fill="#0000"/>{bits(text(390 - width(b), 201, b), "#7fe0e8")}</a>'


def touch():
    c = lambda i, sel, css: f":root:has(#{i}:checked) :is({sel}){{{css}}}"
    n = lambda i, sel, css: f":root:not(:has(#{i}:checked)) :is({sel}){{{css}}}"
    s = "a:hover path{fill:#fff}input,label{appearance:none;-webkit-appearance:none;display:block;box-sizing:border-box;margin:0;padding:0;border:0;background:none;outline:none;cursor:pointer;border-radius:2px;-webkit-tap-highlight-color:transparent}input:hover,label:hover,input:focus-visible{border:1px solid #ffffff70}"
    s += c("neon", ".neon", "visibility:hidden") + c("bulb", ".lamp", "visibility:hidden") + c("pc", ".tower", "visibility:hidden")
    s += ".day,.dawn,.nite{transition:opacity 1.6s steps(8)}" + n("sky", ".day,.dawn", "opacity:0") + c("sky", ".nite", "opacity:0")
    for i, off, on in (("mon", ".code", ".hello"), ("kitty", ".asleep", ".awake"), ("bot", ".rest", ".wave"), ("orb", ".s1", ".s2")):
        s += c(i, off, "visibility:hidden") + n(i, on, "visibility:hidden")
    s += c("side", ".plot", "visibility:hidden") + n("side", ".market", "visibility:hidden")
    for i, on in (("mug", ".hot"), ("vine", ".vine"), ("cactus", ".cactus"), ("fern", ".flies"), ("books", ".books"), ("tunes", ".music"), ("me", ".hi"), ("top", ".duck"), ("middle", ".coin"), ("bottom", ".kitten")):
        s += n(i, on, "visibility:hidden")
    s += "@keyframes fire{0%{opacity:1}45%,100%{opacity:0}}" + c("wall", ".net .pu,.net .no", "animation-name:fire;animation-duration:1.6s") + c("wall", ".net [fill='#6a48e0']", "fill:#c07818") + c("wall", ".net .pu path", "fill:#ffc850") + c("wall", ".net .no", "fill:#fff0a0")
    s += c("rack", ".rack .led", "animation-duration:.3s!important;fill:#6affa0") + c("rack", ".rack rect:not(.led)", "fill:#2fd080")
    s += "@keyframes float{50%{transform:translateY(-3px)}}.float{animation:float 3s steps(3) infinite}@keyframes spark{50%{opacity:0}}.spark{animation:spark 2s steps(1) infinite}"
    s += "@keyframes thump{0%{opacity:1}35%,100%{opacity:.35}}.thump{animation:thump .75s steps(3) infinite}@keyframes note{0%{opacity:0;transform:none}12%,70%{opacity:1}50%{transform:translate(4px,-18px)}100%{opacity:0;transform:translate(-1px,-36px)}}.note{animation:note 3.3s steps(9) infinite}"
    s += "@keyframes puff{0%{opacity:0;transform:none}20%{opacity:.8}100%{opacity:0;transform:translate(3px,-26px)}}.puff{animation:puff 2.7s steps(13) infinite}"
    s += "@keyframes fly{0%,100%{opacity:.15;transform:none}30%{opacity:1;transform:translate(4px,-5px)}65%{opacity:.7;transform:translate(-3px,-9px)}}.fly{animation:fly 4s steps(6) infinite}"
    s += "@keyframes hand{0%{opacity:1}50%,100%{opacity:0}}.hand0,.hand1{animation:hand .6s steps(1) infinite}.hand1{animation-delay:-.3s}@media (prefers-reduced-motion:reduce){.hand1{opacity:0}}"
    return s


def sound_switch():
    """The extra control the web page adds, since a picture on GitHub can't play sound."""
    x = 238; box_ = f'<foreignObject x="{x - 4}" y="197" width="58" height="11"><input xmlns="http://www.w3.org/1999/xhtml" type="checkbox" id="mute" aria-label="Mute sound" title="Mute sound" style="width:58px;height:11px"/></foreignObject>'
    word = lambda s, c: bits(text(x, 201, s), c)
    return f'<svg xmlns="http://www.w3.org/2000/svg"><g class="loud">{word("Sound on", "#ffd890")}</g><g class="quiet">{word("Sound off", "#8078b0")}</g>{box_}</svg>'


def page(body, style, extra=""):
    label = "A pixel-art room at night. Enrique codes at a desk with a cat, a robot and a rainy city outside. The screen says: Senior software engineer. AI, blockchain, full-stack."
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{label}" shape-rendering="crispEdges"><style>{(COMMON + growing() + style + STILL).strip()}</style>'
            f'<svg width="{W}" height="{H}">{body}</svg>{extra}</svg>')


def enter():
    """The neon button under the picture."""
    L = Layer(); L.put(np.ones((H, W), bool), "#6a5f9c"); L.a[:] = hexc("#6a4450"); h = 40
    for y in (0, 13, 26, 39): L.mul(rect(0, y, W, 1), .6)
    for y in range(3):
        for x in range(-(y * 17), W, 52): L.mul(rect(x, y * 13, 1, 13), .6)
    word = "Enter the room"; t0 = text(0, 0, word); w = width(word); t = np.zeros((H, W), bool); x0 = 200 - w; t[12:22, x0:x0 + w * 2] = np.repeat(np.repeat(t0[:5, :w], 2, 0), 2, 1)
    frame = rrect(x0 - 14, 5, w * 2 + 28, 30, 5); inner = rrect(x0 - 12, 7, w * 2 + 24, 26, 4); edge = frame & ~inner
    small = "Click anything. It all works."; sm = text(200 - width(small) // 2, 26, small)
    cut = Y < h; d = np.hypot(np.maximum(abs(X - 200) - w - 12, 0), np.maximum(abs(Y - 20) - 13, 0)); i = np.exp(-(d / 26) ** 2); q = np.floor(i * 9 + (DITHER - .5) * .8 + .5) / 9
    base = L.a * AMBIENT * .9; glow = np.clip(base + L.a * q[..., None] * hexc("#ff4fb4") * 1.0, 0, 1)
    halo = (sh(t, 1, 0) | sh(t, -1, 0) | sh(t, 0, 1) | sh(t, 0, -1)) & ~t
    s = paths(base, cut, 4) + f'<g class="glow">{paths(glow, cut & ~inner & (q > 0), 5)}</g>' + bits(inner, "#2a0f34") + bits(edge, "#ff4fb4") + f'<g class="glow">{bits(edge & ~erode(frame), "#ffd9f2")}</g>'
    s += bits(halo, "#e02f9c") + bits(t, "#fff4ff") + bits(sm, "#7ff0ea")
    arrow = lambda x, d: "".join(box(x + d * k, 13 + k, 2, 1, "#ffd890") + box(x + d * k, 21 - k, 2, 1, "#ffd890") for k in range(5))
    s += f'<g class="r">{arrow(x0 - 40, 1)}{arrow(x0 - 32, 1)}</g><g class="l">{arrow(x0 + w * 2 + 39, -1)}{arrow(x0 + w * 2 + 31, -1)}</g>'
    css = "@keyframes g{0%{opacity:1}50%,100%{opacity:.35}}.glow{animation:g 1.4s steps(1) infinite}@keyframes r{50%{transform:translateX(4px)}}@keyframes l{50%{transform:translateX(-4px)}}.r{animation:r .9s steps(2) infinite}.l{animation:l .9s steps(2) infinite}@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" role="img" aria-label="Enter the room. Click anything. It all works." shape-rendering="crispEdges"><style>{css}</style>{s}</svg>'


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    open(f"{out}/room.svg", "w").write(page(alone(), ALONE + moments()))
    open(f"{out}/enter.svg", "w").write(enter())
    open(f"{out}/inside.svg", "w").write(page(art_(), touch(), controls()).replace('role="img"', 'role="group"'))
    here = os.path.dirname(os.path.abspath(__file__))
    open(f"{out}/index.html", "w").write(open(f"{here}/page.html").read().replace("{{sound}}", sound_switch()))
