"""Turns icons.json into stack.svg: the shelves under the room, in the same wall and light."""
import json, os, random, sys
import numpy as np
from draw import *
from build import bits, paths

ROWS = [
    ("AI", "#ff4fb4", "Claude OpenAI MCP LangGraph PyTorch Python"),
    ("Apps", "#4fe0f0", "TypeScript React Next.js Angular Kotlin Swift"),
    ("Server", "#7cf08a", "Go Node.js NestJS Django Spring Postgres"),
    ("Ops", "#ffb84a", "Docker Kubernetes Actions Redis Linux AWS"),
    ("Web3", "#9a7cff", "Ethereum Solana Canton Ronin Solidity Foundry"),
]
PITCH = 41
ICONS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons.json")))


def big(x, y, s):
    """The small font at double size, for the signs."""
    t = text(0, 0, s); h, w = 5, width(s); m = np.zeros((H, W), bool)
    m[y:y + h * 2, x:x + w * 2] = np.repeat(np.repeat(t[:h, :w], 2, 0), 2, 1)
    return m


def stack():
    rnd = random.Random(7); L = Layer(); bricks(L, rnd)
    signs, glow, icons = [], [], ""
    for r, (name, colour, tools) in enumerate(ROWS):
        y = r * PITCH + 26
        L.put(rect(72, y, 320, 4), "#a5674a"); L.put(rect(72, y, 320, 1), "#dc9a6c"); L.put(rect(72, y + 3, 320, 1), "#6a3c34")
        for _ in range(26):
            x = rnd.randrange(72, 380); L.put(rect(x, y + 1 + rnd.randrange(2), rnd.randrange(3, 10), 1), "#8d533e")
        L.mul(rect(74, y + 4, 320, 2), .6)
        for x in (80, 380):
            L.put(rect(x, y + 4, 3, 3), "#4a2f38")
        signs.append(big(36 - width(name), y - 9, name))
        for i, tool in enumerate(tools.split()):
            cx = 99 + i * 54; ic = ICONS[tool]; rows = ic["rows"]; m = np.zeros((H, W), bool); img = np.zeros((H, W, 3))
            for j, row in enumerate(rows):
                for k, ch in enumerate(row):
                    if ch != ".":
                        yy, xx = y - len(rows) + j, cx - len(row) // 2 + k; m[yy, xx] = True; img[yy, xx] = hexc(ic["colours"]["abcdefghij".index(ch)])
            L.mul(rect(cx - 9, y, 18, 1), .75)
            icons += f'<g class="hop" style="animation-delay:{r * .18 + i * .14:.2f}s">{paths(img, m, 1)}</g>'
            label = text(cx - width(tool) // 2, y + 8, tool); icons += bits(sh(label, 0, 1) & ~label, "#0c0a1e") + bits(label, "#e4dcff")
    wood = sum(rect(72, r * PITCH + 26, 320, 4) for r in range(5)) > 0
    s = paths(L.a * np.where(wood[..., None], (.62, .52, .62), (.28, .25, .47)), L.on, 3)
    for r, (name, colour, _) in enumerate(ROWS):
        cy = r * PITCH + 22; band = np.exp(-((Y - cy + 4) / 15) ** 2)
        i = np.exp(-((X - 36) / 34) ** 2 - ((Y - cy + 1) / 15) ** 2) + .34 * band * np.clip(1.15 - X / 420, 0, 1)
        q = np.floor(i * 9 + (DITHER - .5) * .8 + .5) / 9
        add = L.a * q[..., None] * hexc(colour); t = signs[r]
        halo = (sh(t, 1, 0) | sh(t, -1, 0) | sh(t, 0, 1) | sh(t, 0, -1)) & ~t
        s += f'<g class="lit" style="animation-delay:{.3 + r * .28:.2f}s"><g class="add">{paths(add, (np.round(add * 42) > 0).any(-1), 6)}</g>{bits(halo, colour)}{bits(t, "#fff4ff")}</g>'
    return s + icons


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    label = "What I build with. " + " ".join(f"{n}: {', '.join(t.split())}." for n, _, t in ROWS)
    style = (".add{mix-blend-mode:plus-lighter}@keyframes flick{0%,20%,34%,58%{visibility:hidden}12%,28%,46%,70%,100%{visibility:visible}}.lit{animation:flick .9s steps(1) backwards}"
             "@keyframes hop{0%{transform:translateY(-1px)}4%{transform:translateY(-3px)}8%{transform:translateY(-1px)}12%,100%{transform:none}}.hop{animation:hop 7s steps(1) infinite}"
             "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    open(f"{out}/stack.svg", "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{label}" shape-rendering="crispEdges"><style>{style}</style>{stack()}</svg>')
