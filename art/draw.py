"""Draws the room as albedo + lights, so every lamp can be switched on its own."""
import math, random
import numpy as np
from PIL import Image, ImageDraw

W, H = 400, 208
Y, X = np.mgrid[0:H, 0:W].astype(float)
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 + 1 / 32
DITHER = np.tile(BAYER, (H // 4 + 1, W // 4 + 1))[:H, :W]

# position (x, y, z towards the viewer), colour, strength, reach
LIGHTS = {
    "neon": ((62, 32, 14), (1.0, .22, .86), 1.15, 74),
    "screen": ((202, 108, 12), (.22, .42, 1.0), 1.0, 92),
    "lamp": ((357, 118, 16), (1.0, .60, .26), 1.5, 62),
    "holo": ((340, 68, 12), (.20, .85, .95), .75, 40),
    "tower": ((347, 176, 14), (.45, .28, 1.0), .7, 36),
    "dawn": ((202, 50, 5), (1.0, .60, .42), 1.55, 260),
}
AMBIENT = np.array([.20, .19, .36])


def hexc(c):
    return np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def mask(draw):
    im = Image.new("1", (W, H))
    draw(ImageDraw.Draw(im))
    return np.array(im)


def rect(x, y, w, h): return (X >= x) & (X < x + w) & (Y >= y) & (Y < y + h)
def poly(*p): return mask(lambda d: d.polygon(p, fill=1))
def ell(x0, y0, x1, y1): return mask(lambda d: d.ellipse((x0, y0, x1, y1), fill=1))
def line(*p, w=1): return mask(lambda d: d.line(p, fill=1, width=w))
def arc(x0, y0, x1, y1, a, b, w=1): return mask(lambda d: d.arc((x0, y0, x1, y1), a, b, fill=1, width=w))


def rrect(x, y, w, h, r=2):
    return mask(lambda d: d.rounded_rectangle((x, y, x + w - 1, y + h - 1), r, fill=1))


def sh(m, dx, dy):
    out = np.zeros_like(m)
    ys, xs = slice(max(dy, 0), H + min(dy, 0)), slice(max(dx, 0), W + min(dx, 0))
    yt, xt = slice(max(-dy, 0), H + min(-dy, 0)), slice(max(-dx, 0), W + min(-dx, 0))
    out[ys, xs] = m[yt, xt]
    return out


def erode(m): return m & sh(m, 1, 0) & sh(m, -1, 0) & sh(m, 0, 1) & sh(m, 0, -1)


def inflate(m, depth):
    """Pretend a flat shape is a pillow and return its surface normals."""
    h, cur = np.zeros((H, W)), m.copy()
    for i in range(depth):
        if not cur.any():
            break
        h += cur
        cur = erode(cur)
    h = np.sqrt(np.clip(h / depth, 0, 1) * (2 - np.clip(h / depth, 0, 1))) * depth
    for _ in range(2):
        p = np.pad(h, 1, mode="edge")
        h = (p[1:-1, 1:-1] * 2 + p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 6
    gy, gx = np.gradient(h)
    n = np.stack([-gx, -gy, np.full((H, W), .8)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def rim(L, m, **gain):
    """Edges that face a light catch it."""
    e = m & ~erode(m); e2 = erode(m) & ~erode(erode(m))
    for k, g in gain.items():
        lx, ly, _ = LIGHTS[k][0]
        for mm, f in ((e, g), (e2, 100 + (g - 100) * .4 if g >= 100 else g * .45)):
            facing = np.zeros((H, W), bool)
            facing |= mm & ~sh(m, 0, 2) & (g < 100)
            facing |= mm & ~sh(m, 2 if lx < X[m].mean() else -2, 0) if abs(lx - X[m].mean()) > 12 else mm & (~sh(m, 2, 0) | ~sh(m, -2, 0))
            L.gain[k][facing] = f


class Layer:
    """One depth of the picture: colour, surface direction, and its own glow."""

    def __init__(self, z=0):
        self.a = np.zeros((H, W, 3)); self.on = np.zeros((H, W), bool)
        self.n = np.zeros((H, W, 3)); self.n[..., 2] = 1
        self.gain = {k: np.ones((H, W)) for k in LIGHTS}
        self.glow = {k: np.zeros((H, W, 3)) for k in [*LIGHTS, "base"]}
        self.z = z
        self.strip = np.ones((H, W))

    def put(self, m, c, depth=0, flat=False, **gain):
        m = m & (Y >= 0)
        self.a[m] = hexc(c) if isinstance(c, str) else c
        self.on |= m
        for g in self.glow.values():
            g[m] = 0
        if depth:
            self.n[m] = inflate(m, depth)[m]
        elif flat:
            self.n[m] = (0, 0, 1)
        for k in LIGHTS:
            if depth or flat or k in gain:
                self.gain[k][m] = gain.get(k, gain.get("every", 1))
        return self

    def tint(self, m, c):
        self.a[m & self.on] = hexc(c); return self

    def mul(self, m, f):
        self.a[m & self.on] *= f; return self

    def emit(self, m, light, c):
        self.glow[light][m & self.on] = hexc(c); return self

    def dim(self, m, f, *lights):
        for k in lights or LIGHTS:
            self.gain[k][m] *= f
        return self

    def light(self, k):
        (lx, ly, lz), col, power, reach = LIGHTS[k]
        d = np.stack([lx - X, ly - Y, np.full((H, W), lz - self.z)], -1)
        r = np.linalg.norm(d, axis=-1)
        lam = np.clip((d / r[..., None] * self.n).sum(-1), 0, 1)
        wall = self.n[..., 2] > .999
        i = power * np.exp(-(r / reach) ** 2 * 1.4) * np.where(wall, .55 + .45 * np.clip(lam * 2, 0, 1), .34 + 1.35 * lam)
        g = self.gain[k]; i = np.where(g >= 100, g - 100, i * g)  # 100+ asks for an exact amount of light
        i = SHAPE[k](i, self) if k in SHAPE else i
        q = np.floor(i * 9 + (DITHER - .5) * .8 + .5) / 9
        out = self.a * q[..., None] * np.array(col)
        g = self.glow[k]
        out = np.where(g.any(-1, keepdims=True), g, out)
        return out * self.on[..., None]

    def base(self):
        out = self.a * AMBIENT * np.where(self.n[..., 2:] > .999, 1, 1.25)
        g = self.glow["base"]
        return np.where(g.any(-1, keepdims=True), g, out) * self.on[..., None]


def lampcone(i, layer):
    d = (Y - 116)
    inside = np.clip((np.where(d > 0, d, 0) * 1.25 + 9 - abs(X - 352)) / 7, 0, 1)
    return i * (.28 + .9 * inside * (d > -2)) if layer.z == 0 else i


def dawnshape(i, layer):
    if layer.z:
        return i
    # light falls from the window on to the floor and the side walls
    side = np.clip((abs(X - 202) - 84) / 90, 0, 1)
    return i * (.75 - .35 * side)


def strip(i, layer):
    if layer.z:
        return i
    under = np.where((Y >= 155) & (Y < 200), np.exp(-((Y - 155) / 17) ** 2) * .62 * np.clip(1.1 - abs(X - 200) / 420, 0, 1), 0)
    return i + under * layer.strip


SHAPE = {"lamp": lampcone, "dawn": dawnshape, "tower": strip}

FONT = {
    "A": "0110/1001/1111/1001/1001", "B": "1110/1001/1110/1001/1110", "C": "0111/1000/1000/1000/0111",
    "D": "1110/1001/1001/1001/1110", "E": "111/100/110/100/111", "F": "111/100/110/100/100",
    "G": "0111/1000/1011/1001/0111", "H": "1001/1001/1111/1001/1001", "I": "1/1/1/1/1",
    "J": "0011/0001/0001/1001/0110", "K": "1001/1010/1100/1010/1001", "L": "100/100/100/100/111",
    "M": "10001/11011/10101/10001/10001", "N": "1001/1101/1011/1001/1001", "O": "0110/1001/1001/1001/0110",
    "P": "1110/1001/1110/1000/1000", "Q": "0110/1001/1001/1011/0111", "R": "1110/1001/1110/1010/1001",
    "S": "0111/1000/0110/0001/1110", "T": "111/010/010/010/010", "U": "1001/1001/1001/1001/0110",
    "V": "10001/10001/01010/01010/00100", "W": "10001/10001/10101/11011/10001", "X": "101/101/010/101/101",
    "Y": "101/101/010/010/010", "Z": "1111/0010/0100/1000/1111", ".": "0/0/0/0/1", ",": "00/00/00/01/10",
    "'": "1/1/0/0/0", "!": "1/1/1/0/1", " ": "00/00/00/00/00", "3": "1110/0001/0110/0001/1110", "-": "000/000/111/000/000", ">": "100/010/001/010/100",
}


def text(x, y, s):
    m = np.zeros((H, W), bool)
    for ch in s.upper():
        rows = FONT[ch].split("/")
        for j, r in enumerate(rows):
            for i, b in enumerate(r):
                if b == "1":
                    m[y + j, x + i] = True
        x += len(rows[0]) + 1
    return m


def width(s): return sum(len(FONT[c].split("/")[0]) + 1 for c in s.upper()) - 1


def art(x, y, rows, pal, layer, depth=0, **gain):
    """Stamp a hand-drawn sprite; each letter is a colour."""
    whole = np.zeros((H, W), bool); parts = {}
    for j, r in enumerate(rows):
        for i, ch in enumerate(r):
            if ch not in " .":
                whole[y + j, x + i] = True
                parts.setdefault(ch, np.zeros((H, W), bool))[y + j, x + i] = True
    layer.put(whole, "#000000", depth=depth, flat=not depth, **gain)
    for ch, m in parts.items():
        layer.tint(m, pal[ch])
    return whole, parts


GLASS = rect(125, 11, 75, 83) | rect(204, 11, 75, 83)

# --------------------------------------------------------------- neon letters
GLYPH = {
    "E": [(0, 0, 9, 0), (0, 0, 0, 16), (0, 8, 7, 8), (0, 16, 9, 16)],
    "N": [(0, 0, 0, 16), (0, 1, 9, 15), (9, 0, 9, 16)],
    "R": [(0, 0, 0, 16), (0, 0, 7, 0), (7, 0, 9, 2), (9, 2, 9, 6), (9, 6, 7, 8), (7, 8, 0, 8), (4, 8, 9, 16)],
    "I": [(0, 0, 0, 16)],
    "Q": [(2, 0, 7, 0), (7, 0, 9, 2), (9, 2, 9, 14), (9, 14, 7, 16), (7, 16, 2, 16), (2, 16, 0, 14), (0, 14, 0, 2), (0, 2, 2, 0), (5, 11, 10, 17)],
    "U": [(0, 0, 0, 14), (0, 14, 2, 16), (2, 16, 7, 16), (7, 16, 9, 14), (9, 14, 9, 0)],
}


def sign(x, y, word):
    m = np.zeros((H, W), bool)
    for ch in word:
        for a, b, c, d in GLYPH[ch]:
            l = line((x + a, y + b), (x + c, y + d)); m |= l | sh(l, 1, 0)
        x += 6 if ch == "I" else 15
    return m


def bricks(L, rnd):
    """Rows of 7, bricks of 16, no two quite the same."""
    L.put(np.ones((H, W), bool), "#6a5f9c")
    row = (Y // 7).astype(int); bx = ((X + (row % 2) * 8) // 16).astype(int)
    tone = {}
    for r in range(40):
        for b in range(30):
            tone[r, b] = rnd.choice([1, 1, 1, 1, .94, 1.05, .88])
    T = np.vectorize(lambda r, b: tone[r, b], otypes=[float])(row, bx)
    L.a *= T[..., None]
    mortar = (Y % 7 == 6) | ((X + (row % 2) * 8) % 16 == 15)
    L.mul(mortar, .80)
    L.mul((Y % 7 == 0) & ~mortar, 1.06)


def room():
    rnd = random.Random(4)
    L = Layer()
    bricks(L, rnd)

    # window
    L.put(rect(119, 5, 166, 95), "#565a8c", flat=True)
    L.put(rect(119, 5, 166, 1), "#8d93c9"); L.put(rect(119, 5, 1, 95), "#7d83b8")
    L.put(rect(123, 9, 158, 87), "#2f3158"); L.put(rect(200, 9, 4, 87), "#565a8c"); L.put(rect(200, 9, 1, 87), "#8d93c9")
    L.put(rect(115, 96, 174, 5), "#777db6", flat=True); L.put(rect(115, 96, 174, 1), "#b4baf0"); L.put(rect(115, 100, 174, 1), "#4a4e80")
    L.dim(rect(117, 101, 170, 4), .55)
    L.on &= ~GLASS

    # neon sign
    s = sign(15, 20, "ENRIQUE")
    L.put(line((30, 0), (30, 17)) | line((94, 0), (94, 17)), "#25203f", flat=True)
    halo = (sh(s, 1, 0) | sh(s, -1, 0) | sh(s, 0, 1) | sh(s, 0, -1)) & ~s
    L.put(halo, "#5c3a70", flat=True); L.put(s, "#a08ab4", flat=True)
    L.emit(halo, "neon", "#e02f9c"); L.emit(s, "neon", "#ffd9f2")
    bar = rect(15, 42, 97, 2)
    L.put(bar, "#6a90a0", flat=True); L.emit(bar, "neon", "#5fe3e8"); L.emit(rect(15, 43, 97, 1), "neon", "#2f9fc4")

    # shelves
    for x0, x1, y in ((8, 114, 86), (296, 392, 88)):
        L.dim((X >= x0 + 2) & (X < x1 + 2) & (Y >= y + 4) & (Y < y + 9), .5, "neon", "holo", "dawn")
        L.put(rect(x0, y, x1 - x0, 4), "#a5674a", flat=True)
        L.put(rect(x0, y, x1 - x0, 1), "#dc9a6c"); L.put(rect(x0, y + 3, x1 - x0, 1), "#6a3c34")
        for i in range(14):
            xx = rnd.randrange(x0, x1 - 8); L.put(rect(xx, y + 1 + rnd.randrange(2), rnd.randrange(3, 9), 1), "#8d533e")
        for xx in (x0 + 10, x1 - 14):
            L.put(rect(xx, y + 4, 3, 4), "#4a2f38", flat=True)

    # books and frame on the left shelf
    x = 46
    for w, h, c, c2 in ((5, 21, "#c04a6a", "#f0a0a8"), (4, 18, "#e0a05a", "#ffe0a0"), (6, 23, "#4a62b8", "#a8c0ff"), (4, 20, "#3e9a92", "#a0f0dc"), (5, 17, "#8a5ac0", "#d8b0ff")):
        L.put(rect(x, 86 - h, w, h), c, flat=True, neon=.8)
        L.put(rect(x, 86 - h, 1, h), np.clip(hexc(c) * 1.35, 0, 1)); L.put(rect(x + w - 1, 86 - h, 1, h), hexc(c) * .6)
        L.put(rect(x + 1, 86 - h + 3, w - 2, 1) | rect(x + 1, 86 - 4, w - 2, 1), c2); x += w
    lean = poly((x + 2, 85), (x + 7, 67), (x + 11, 68), (x + 6, 85)); L.put(lean, "#c86a4a", 3)

    # trailing plant
    L.put(poly((88, 74), (104, 74), (102, 85), (90, 85)), "#c8623e", 5); L.put(rect(87, 73, 18, 3), "#e27f50", flat=True)
    leaves(L, 96, 74, rnd, [(-9, -8), (-4, -13), (2, -15), (7, -11), (11, -6), (-12, -2), (0, -7), (5, -5), (-6, -5)], 4)
    for vx, n in ((86, 26), (106, 34), (102, 20)):
        yy = 76
        for i in range(n // 4):
            vx += rnd.choice([-1, 0, 1]); L.put(rect(vx, yy, 1, 4), "#2f7a58", flat=True)
            L.put(ell(vx - 2 + (i % 2) * 2, yy, vx + 1 + (i % 2) * 2, yy + 2), ["#4aa872", "#3b8f66"][i % 2], 2); yy += 4

    # network on the wall
    L.put(rect(298, 8, 90, 48), "#5a4a90", flat=True); L.put(rect(298, 8, 90, 1), "#9a86e0"); L.put(rect(298, 55, 90, 1), "#3c3068")
    L.put(rect(301, 11, 84, 42), "#120e2a", flat=True, every=.25)
    L.dim((X >= 300) & (X < 391) & (Y >= 56) & (Y < 60), .6)
    for a, b in edges():
        L.emit(line(a, b) & rect(301, 11, 84, 42), "base", "#2c2468")

    # right shelf: projector, small things
    L.put(poly((326, 87), (330, 82), (350, 82), (354, 87)), "#5a628e", 3); L.put(rect(330, 81, 20, 2), "#8890c0", flat=True)
    L.emit(rect(332, 81, 16, 1), "holo", "#c8ffff"); L.emit(rect(329, 86, 22, 1), "holo", "#38c8d8")
    x = 366
    for w, h, c in ((5, 18, "#3f6ab0"), (4, 21, "#d8a04a"), (6, 16, "#b0486a")):
        L.put(rect(x, 88 - h, w, h), c, flat=True); L.put(rect(x, 88 - h, 1, h), np.clip(hexc(c) * 1.4, 0, 1)); L.put(rect(x + w - 1, 88 - h, 1, h), hexc(c) * .6)
        L.put(rect(x + 1, 88 - h + 3, w - 2, 1), "#ffe8c0"); x += w
    L.put(poly((302, 80), (316, 80), (314, 88), (304, 88)), "#c8623e", 4); L.put(rect(301, 79, 17, 2), "#e88a58", flat=True)
    for m in (rrect(306, 62, 7, 17, 3), rrect(301, 66, 3, 7, 1) | rect(301, 71, 6, 3), rrect(315, 63, 3, 8, 1) | rect(312, 69, 6, 3)):
        L.put(m, "#4fae78", 4)
    L.tint((rect(308, 64, 1, 14) | rect(310, 65, 1, 13)) & (Y % 3 > 0), "#a0f0b8"); L.put(rect(308, 60, 3, 2), "#ff8ab8", flat=True)

    # server rack
    L.put(rect(6, 100, 56, 48), "#3a3a66", flat=True); L.put(rect(6, 100, 56, 1), "#6a6aa8"); L.put(rect(61, 100, 1, 48), "#22223f"); L.put(rect(6, 100, 1, 48), "#5a5a92")
    for i in range(4):
        y = 104 + i * 11
        L.put(rect(10, y, 48, 9), "#1c1c38", flat=True, every=.7); L.put(rect(10, y, 48, 1), "#34345c")
        for k in range(8):
            L.put(rect(13 + k * 3, y + 3, 2, 4), "#0c0c1c", flat=True)

    # desk
    L.put(rect(0, 148, W, 7), "#a8694c", flat=True, screen=1.2, lamp=1.2); L.put(rect(0, 148, W, 1), "#e8a878", screen=1.7, lamp=1.5)
    L.put(rect(0, 153, W, 2), "#5a3430", every=.4)
    for i in range(60):
        L.put(rect(rnd.randrange(W), 149 + rnd.randrange(4), rnd.randrange(4, 18), 1), rnd.choice(["#94583f", "#b87858"]))
    L.put(rect(0, 155, W, 43), "#453c6a", flat=True); L.dim(rect(0, 155, W, 43), .35, "neon", "screen", "lamp", "holo", "dawn")
    for x in range(0, W, 26):
        L.mul(rect(x, 155, 1, 43), .75)
    L.dim(rect(0, 155, W, 5), .4)
    L.emit(rect(0, 155, W, 1), "tower", "#7a48e8")
    L.put(rect(0, 194, W, 4), "#5a4a7a", flat=True, every=.35); L.put(rect(0, 194, W, 1), "#7a68a0")
    # floor
    L.put(rect(0, 198, W, 10), "#6a4450", flat=True, every=.6)
    L.put(rect(0, 198, W, 1), "#3a2434")
    for x in range(-6, W, 34):
        L.mul(line((x + 8, 198), (x, 208)), .6)
    # drawers
    L.put(rect(10, 156, 62, 40), "#7a4a48", flat=True, every=.45); L.put(rect(71, 155, 1, 41), "#3a2428")
    for i in range(3):
        y = 158 + i * 12
        L.put(rect(13, y, 56, 10), "#8a5650", flat=True, every=.5); L.put(rect(13, y, 56, 1), "#b07868", every=.6); L.put(rect(13, y + 9, 56, 1), "#50302f")
        L.put(rect(35, y + 4, 12, 2), "#d8a878", flat=True, every=.7)

    # side screen
    monitor(L, 72, 103, 46, 34, 95)
    # main screen
    monitor(L, 138, 84, 128, 56, 202)
    L.put(rect(184, 144, 36, 4), "#2a2c4c", flat=True); L.put(rect(184, 144, 36, 1), "#5a5e90")

    # speakers
    for x in (124, 268):
        L.put(rrect(x, 126, 12, 22, 2), "#3c3c62", 3); L.put(ell(x + 2, 135, x + 9, 142), "#181830", flat=True); L.put(ell(x + 4, 137, x + 7, 140), "#5a5a88", 2); L.put(ell(x + 4, 129, x + 7, 132), "#181830", flat=True)

    # keyboard glow on the desk
    L.put(rect(168, 147, 68, 2), "#2a2a4a", flat=True)
    for i in range(16):
        L.emit(rect(170 + i * 4, 147, 3, 1), "screen", ["#e0508c", "#b060e0", "#6a78f0", "#40c0e0"][i // 4])

    # mug
    L.put(arc(290, 138, 297, 145, 270, 90, 2), "#7888d8", flat=True); L.put(rect(284, 136, 9, 12), "#7a8ae0", 5); L.put(rect(284, 136, 9, 1), "#2a1c28", flat=True); L.put(rect(286, 140, 4, 4), "#d8e0ff", flat=True)

    # desk lamp
    L.put(rrect(366, 144, 24, 4, 2), "#d8563a", 3)
    for a, b in (((377, 144), (386, 124)), ((386, 124), (366, 105))):
        l = line(a, b, w=2); L.put(l, "#e0633c", 2)
    L.put(ell(384, 122, 388, 126), "#f0a070", 2); L.put(ell(375, 142, 379, 146), "#f0a070", 2)
    head = poly((353, 100), (363, 100), (371, 114), (341, 114)); L.put(head, "#d84a38", 7, lamp=.7); L.put(rect(355, 97, 7, 4), "#a03430", 3)
    L.put(rect(341, 114, 31, 2), "#a08a70", flat=True); L.emit(rect(341, 114, 31, 2), "lamp", "#fff0c0")
    L.emit(rect(343, 113, 27, 1), "lamp", "#ffa860")

    # tower with fans
    L.put(rect(322, 158, 48, 38), "#38365e", flat=True, every=.5); L.put(rect(322, 158, 48, 1), "#7270b0"); L.put(rect(322, 158, 1, 38), "#5a589a")
    L.put(rect(325, 161, 42, 32), "#100e24", flat=True, every=.3, tower=1)
    for x in (336, 357):
        L.put(ell(x - 9, 168, x + 9, 186), "#242048", flat=True)
        ring = arc(x - 9, 168, x + 9, 186, 0, 360); L.put(ring, "#3a3668", flat=True)
    L.emit(rect(326, 191, 40, 1), "tower", "#b060ff")

    # floor plant
    leafplant(L, 292, 197)
    return L


def edges():
    cols = [(311, (20, 32, 44)), (331, (16, 26, 37, 48)), (353, (16, 26, 37, 48)), (374, (26, 38))]
    return [((x0, a), (x1, b)) for (x0, p), (x1, q) in zip(cols, cols[1:]) for a in p for b in q]


def nodes():
    return [[(311, y) for y in (20, 32, 44)], [(331, y) for y in (16, 26, 37, 48)], [(353, y) for y in (16, 26, 37, 48)], [(374, y) for y in (26, 38)]]


def monitor(L, x, y, w, h, cx):
    L.dim(rect(x + 2, y + h, w, 5), .7, "neon", "lamp")
    L.put(rect(cx - 5, y + h, 10, 148 - y - h), "#34365a", flat=True, every=.6)
    L.put(rrect(cx - 14, 145, 28, 3, 1), "#4a4c78", flat=True)
    L.put(rrect(x, y, w, h, 2), "#22233f", flat=True, every=.5); L.put(rect(x + 2, y, w - 4, 1), "#6a70a8", every=.8)
    L.put(rect(x + 2, y + 2, w - 4, h - 5), "#0a0b18", flat=True, every=.2)
    L.emit(rect(x + 2, y + 2, w - 4, h - 5), "screen", "#12142e")


def leaves(L, x, y, rnd, pts, r):
    for i, (dx, dy) in enumerate(pts):
        L.put(line((x, y), (x + dx, y + dy)), "#2f7a58", flat=True)
    for i, (dx, dy) in enumerate(pts):
        c = ["#3f9a6c", "#56b87e", "#348560"][i % 3]
        L.put(ell(x + dx - r, y + dy - r + 1, x + dx + r - 1, y + dy + r - 2), c, 3); L.tint(line((x + dx - r + 2, y + dy + 1), (x + dx + r - 3, y + dy - 1)), "#8ae0a0")


def leafplant(L, x, y):
    stems = [(-15, -28), (-8, -36), (2, -40), (11, -33), (17, -23), (-18, -16)]
    for dx, dy in stems:
        L.put(line((x, y - 12), (x + dx // 2, y + dy + 6), (x + dx, y + dy)), "#3a7a5c", flat=True, every=.5)
    for i, (dx, dy) in enumerate(stems):
        a, b = x + dx, y + dy; s = 1 if dx >= 0 else -1
        L.put(ell(a - 7, b - 4, a + 6, b + 5), ["#3f9a6c", "#4aac76", "#368a60"][i % 3], 4, every=.8)
        L.put(poly((a + s * 7, b - 1), (a + s * 7, b + 2), (a + s * 3, b + 1)) | rect(a - s * 1, b + 3, 2, 3), "#453c6a", flat=True, every=.35)
        L.tint(line((a - s * 5, b), (a + s * 5, b)), "#2a6a4c")
    L.put(poly((x - 10, y - 13), (x + 10, y - 13), (x + 8, y), (x - 8, y)), "#d8d0e8", 6, every=.7); L.put(rect(x - 11, y - 14, 22, 2), "#f0e8ff", flat=True, every=.7)


def person():
    P = Layer(z=26)
    cx = 202
    # hoodie
    body = poly((191, 141), (180, 145), (171, 150), (165, 158), (161, 171), (158, 186), (160, 192), (170, 196), (234, 196), (244, 192), (246, 186), (243, 171), (239, 158), (233, 150), (224, 145), (213, 141))
    P.put(body, "#5b4b9c", 9)
    rim(P, body, screen=2.4, neon=100.95, lamp=100.6)
    # sleeves fold away from the back
    for sx in (-1, 1):
        P.mul(line((cx + sx * 29, 160), (cx + sx * 30, 172), (cx + sx * 28, 186), w=1), .55)
        P.mul(line((cx + sx * 36, 168), (cx + sx * 32, 173)) | line((cx + sx * 39, 178), (cx + sx * 33, 181)), .75)
    # neck
    P.put(rect(196, 128, 13, 14), "#a86a4c", 5); P.mul(rect(196, 128, 13, 4), .7)
    # hood
    hood = poly((187, 141), (191, 137), (196, 138), (202, 141), (209, 138), (214, 137), (218, 141), (217, 148), (210, 155), (202, 158), (195, 155), (188, 148))
    P.put(hood, "#7464c0", 6); rim(P, hood, screen=1.8, neon=100.4, lamp=100.3)
    P.put(poly((194, 140), (202, 143), (211, 140), (208, 146), (202, 149), (197, 146)), "#352a66", 3)
    # chair
    chair = rrect(177, 161, 51, 37, 6); P.put(chair, "#34365e", 5); rim(P, chair, screen=1.4, neon=101.1, lamp=100.7)
    P.put(rrect(181, 165, 43, 29, 4), "#3c3e68", 3)
    for y in range(168, 192, 3):
        P.mul(rect(184, y, 37, 1), .72)
    P.put(rect(194, 161, 17, 3), "#d8527c", flat=True)
    P.put(rect(199, 197, 7, 9), "#24253f", 3)
    P.put(poly((176, 208), (182, 203), (222, 203), (228, 208)), "#2c2d4e", 3)
    for sx in (-1, 1):
        x = cx + sx * 38
        P.put(rrect(x - 7 + (sx < 0), 183, 13, 4, 1), "#34365c", 2)
        P.put(line((x, 187), (cx + sx * 24, 194), w=2), "#24253f", 2)
    return P


def head():
    P = Layer(z=26)
    # head: short hair, faded at the nape
    skull = (ell(188, 104, 216, 133) | poly((190, 118), (214, 118), (212, 131), (208, 135), (196, 135), (192, 131))) & (Y < 134)
    P.put(skull, "#4a3040", 11)
    P.tint(skull & (Y >= 128) & (DITHER < (Y - 126) / 7), "#7a4c42")
    P.tint(skull & (Y >= 132), "#8a5a48")
    for a, b in (((193, 112), (197, 107)), ((199, 106), (205, 106)), ((209, 109), (212, 114)), ((197, 113), (201, 110)), ((204, 111), (208, 114)), ((194, 119), (196, 116)), ((201, 117), (205, 118)), ((209, 119), (210, 122)), ((198, 123), (201, 124))):
        P.tint(line(a, b), "#6a4858")
    rim(P, skull, screen=1.9, neon=100.9, lamp=100.7)
    # headphones
    band = arc(186, 101, 218, 135, 188, 352, 3); P.put(band, "#e6e8fa", 2)
    P.put(arc(186, 101, 218, 135, 230, 310, 1), "#ffffff")
    for x, s in ((184, 1), (214, -1)):
        P.put(rrect(x, 113, 7, 15, 3), "#c8cdea", 4)
        P.put(rrect(x + (0 if s > 0 else 5), 116, 2, 9, 1), "#5a5f94", flat=True)
        P.emit(rect(x + (0 if s > 0 else 6), 118, 1, 5), "screen", "#6ff0ff")
    rim(P, P.on, neon=100.75, lamp=100.5, screen=2.4)
    return P


ROBOT = [
    "........r........",
    "........g........",
    "...wwwwwwwwwww...",
    "..wwwwwwwwwwwww..",
    "..wkkkkkkkkkkkw..",
    "sswkkkkkkkkkkkwss",
    "sswkkkkkkkkkkkwss",
    "sswkkkkkkkkkkkwss",
    "..wkkkkkkkkkkkw..",
    "..wwwwwwwwwwwww..",
    "...wwwwwwwwwww...",
    "......ggggg......",
    "...wwwwwwwwwww...",
    "..wwwwwwwwwwwww..",
    "..wwwwwoooowwww..",
    "..wwwwwoooowwww..",
    "..wwwwwwwwwwwww..",
    "...wwwwwwwwwww...",
    "....ggg...ggg....",
    "...sssss.sssss...",
]
RPAL = dict(w="#dfe0f6", g="#7a7ea8", s="#9aa0d0", k="#0c1226", o="#f0a848", r="#f05a6a")


def robot(happy=False):
    R = Layer()
    m, p = art(18, 66, ROBOT, RPAL, R, depth=5)
    R.n[p["k"]] = (0, 0, 1); R.dim(p["k"], .25)
    R.put(rect(22, 71, 1, 1), "#5a6a9a")
    R.emit(p["r"], "base", "#ff5a72")
    if happy:
        R.emit(line((23, 73), (24, 71), (26, 71), (27, 73)) | line((29, 73), (30, 71), (32, 71), (33, 73)), "base", "#7ff4f0")
        arm = line((34, 79), (38, 74), (38, 69), w=2)
        R.put(arm, "#9aa0d0", 2); R.put(ell(36, 65, 40, 69), "#dfe0f6", 2)
        R.put(line((18, 79), (16, 83), w=2), "#9aa0d0", 2)
    else:
        R.emit(rect(23, 71, 3, 4) | rect(30, 71, 3, 4), "base", "#5fe8ec")
        R.put(rect(17, 79, 2, 5) | rect(34, 79, 2, 5), "#9aa0d0", 2)
    return R


CATPAL = dict(o="#f0a264", d="#b8683a", l="#ffd8a8", w="#fff2e0", p="#f08a90", k="#2a1820", e="#a8f070", n="#d86a70")
CAT_SLEEP = [
    "...........................o.....o......",
    "...........................oo...oo......",
    ".........ooooooooo.........opo.opo......",
    "......ooooddoooddoooo......oooooooo.....",
    "....oooooddoooddoooddoo...oooododooo....",
    "...oooooodoooodoooodooooooooododoooo....",
    "..oooooooooooooooooooooooooooooooooooo..",
    "..ooooooooooooooooooooooooookkoookkooo..",
    ".oooooooooooooooooooooooooooowwnwwooo...",
    ".oooooooooooooooooooooooooooowwwwwooo...",
    ".ooooooooooooooooooooooooooooowwwooo....",
    ".oooooooooooolllllllllloooooooooooo.....",
    "..oooooooolllllllllllwwwwwwoowwwwww.....",
]
CAT_AWAKE = [
    "....o.......o...",
    "....oo.....oo...",
    "....opo...opo...",
    "....oppooopppo..",
    "....oooddddooo..",
    "...ooooodddooooo",
    "...oeekooookeeoo",
    "...oeekooookeeoo",
    "...ooooownwooooo",
    "....oowwkwkwwoo.",
    ".....owwwwwwwo..",
    "......oooooooo..",
    ".....oowwwwwoo..",
    "....ooowwwwwooo.",
    "...oodowwwwwodoo",
    "...ooooowwwooooo",
    "..oododowwwododo",
    "..ooooooowoooooo",
    "..oodoooowooodoo",
    "..oooooooooooooo",
    "..oolooooooooloo",
    "..oollooooollloo",
    "..ooowwwoowwwooo",
    "...oowwwoowwwoo.",
]


def cat(kind, swing=0):
    C = Layer(z=6)
    if kind == "sleep":
        t = [(301, 145), (299, 150), (299 + swing, 158), (298 + swing * 2, 164)]
        C.put(line(*t, w=3), "#e0925a", 2); C.tint(ell(296 + swing * 2, 161, 301 + swing * 2, 166), "#fff2e0")
        art(298, 135, CAT_SLEEP, CATPAL, C, depth=6)
    else:
        t = [(306, 145), (300, 149), (299 + swing, 157), (302 + swing * 2, 163)]
        C.put(line(*t, w=3), "#e0925a", 2); C.tint(ell(300 + swing * 2, 160, 305 + swing * 2, 165), "#fff2e0")
        _, p = art(303, 124, CAT_AWAKE, CATPAL, C, depth=6)
        C.emit(p["e"], "base", "#b8f27a"); C.emit(p["k"] & (Y < 133), "base", "#1a1018")
    return C


# ------------------------------------------------------------------ outside
def sky(dawn):
    rnd = random.Random(9)
    stops = ([(0, "#29345f"), (.35, "#5b4f8c"), (.6, "#c8688a"), (.78, "#ff9a6c"), (.92, "#ffd38a"), (1, "#ffe9b0")] if dawn
             else [(0, "#0b0a20"), (.35, "#15123a"), (.65, "#2c1c54"), (.85, "#552a6c"), (1, "#7c3a78")])
    t = np.clip((Y - 11) / 72, 0, 1); n = 14
    t = np.clip(np.floor(t * n + (DITHER - .5) * .9 + .5) / n, 0, 1)
    out = np.zeros((H, W, 3))
    for c in range(3):
        out[..., c] = np.interp(t, [s[0] for s in stops], [hexc(s[1])[c] for s in stops])
    if dawn:
        for rad, c in ((19, "#ffb478"), (15, "#ffd08a"), (11, "#fff0b8")):
            m = ell(238 - rad, 58 - rad, 238 + rad, 58 + rad); m &= DITHER < (.45 if rad == 19 else .75 if rad == 15 else 2)
            out[m] = hexc(c)
    # clouds
    for i in range(9 if not dawn else 7):
        x, y, w = rnd.randrange(120, 270), rnd.randrange(12, 40 if not dawn else 50), rnd.randrange(26, 60)
        m = np.zeros((H, W), bool)
        for k in range(5):
            xx = x + rnd.randrange(w); r = rnd.randrange(3, 8 if not dawn else 5); m |= ell(xx - r * 2, y - r // 2, xx + r * 2, y + r // 2 + 1)
        top = m & ~sh(m, 0, 1)
        out[m] = out[m] * .6 + hexc("#2a2450" if not dawn else "#e88a92") * .4
        out[top] = hexc("#3a3268" if not dawn else "#ffc4a0") * .7 + out[top] * .3
    return out


def skyline(seed, base, lo, hi, wmin, wmax):
    rnd = random.Random(seed); m = np.zeros((H, W), bool); wins = []
    x = 120
    while x < 284:
        w, h = rnd.randrange(wmin, wmax), rnd.randrange(lo, hi)
        m |= rect(x, base - h, w, h + 40)
        if rnd.random() < .4: m |= rect(x + w // 2, base - h - rnd.randrange(3, 8), 1, 8)
        if rnd.random() < .35: m |= rect(x + 2, base - h - 2, w - 4, 2)
        for yy in range(base - h + 2, 96, 3):
            for xx in range(x + 1, x + w - 1, 2 if wmax < 12 else 3):
                if rnd.random() < .34: wins.append((xx, yy))
        x += w + rnd.choice([0, 0, 1])
    return m, wins


