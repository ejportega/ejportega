"""Writes the network out as an SVG whose stylesheet *is* the network.

GitHub runs no scripts in a README, but an SVG brings its own CSS, and CSS can do arithmetic. Each
neuron is a custom property holding `sin(weights * previous layer)` and each square's opacity is a
weighted sum. Animate the 16 inputs and the browser has to run the network again for every frame.

The image is also the checkpoint: `load` reads the weights back out of the stylesheet.
"""

import re
from string import ascii_lowercase, ascii_uppercase
from xml.sax.saxutils import escape

import numpy as np

from glyphs import COLS, ROWS
from net import HIDDEN, INPUTS, SHAPES, WEIGHTS, Net, embed

# GitHub's own colours, so the picture sits in the page instead of on top of it. The README picks a
# theme with mind.svg#dark or mind.svg#light. Opened any other way, the image follows the system and
# paints its own background, because it can't know what it is lying on.
DARK = "--page:#0d1117;--ink:#f0f6fc;--mute:#9198a1;--l0:#151b23;--l1:#033a16;--l2:#196c2e;--l3:#2ea043;--l4:#56d364;--on:#39d353;--hot:#7ee787"
LIGHT = "--page:#fff;--ink:#1f2328;--mute:#59636e;--l0:#eff2f5;--l1:#aceebb;--l2:#4ac26b;--l3:#2da44e;--l4:#116329;--on:#1f883d;--hot:#116329"
THEME = f"""svg{{{DARK}}}
@media(prefers-color-scheme:light){{svg{{{LIGHT}}}}}
svg:has(#dark:target){{{DARK}}}
svg:has(#light:target){{{LIGHT}}}
#page{{width:100%;height:100%;fill:var(--page)}}
svg:has(:target) #page{{fill:none}}"""
VIEWS = '<g id="dark"/><g id="light"/><rect id="page"/>'
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"

IN = [f"i{n}" for n in range(INPUTS)]
H1 = list(ascii_uppercase[:HIDDEN])  # A to X
H2 = list(ascii_lowercase[:HIDDEN])  # a to x

PITCH, CELL = 16, 13
WIDTH = COLS * PITCH - (PITCH - CELL)
Y_ASK, Y_IN, Y_H1, Y_H2, Y_OUT = 32, 64, 152, 262, 398
Y_FOOT = Y_OUT + ROWS * PITCH + 16
HEIGHT = Y_FOOT + 10
CHAR = 9.6  # advance of one character of the question

KEY, HOLD, FIRST_HOLD = 0.085, 2.3, 3.4  # seconds per keystroke, per answer, on the first answer
EASE, SETTLE = 0.3, 14  # how the inputs glide towards what has been typed so far


# --- weights to CSS and back ---------------------------------------------------------------------


def num(value, places=2):
    text = f"{value:.{places}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    text = re.sub(r"^(-?)0\.", r"\1.", text)
    return "0" if text == "-0" else text


def weighted_sum(row, names):
    terms = [f"{num(abs(w))}*var(--{n})" for n, w in zip(names, row)] + [num(abs(row[-1]))]
    signs = [" - " if w < 0 else " + " for w in row]
    return "0" + "".join(s + t for s, t in zip(signs, terms))


def read_sum(css):
    return [float(sign + value) for sign, value in re.findall(r" ([+-]) ([\d.]+)", css)]


def load(path):
    with open(path) as file:
        svg = file.read()
    hidden = [read_sum(s) for s in re.findall(r"--\w:sin\((.*?)\);", svg)]
    squares = [read_sum(s) for s in re.findall(r'<rect[^>]* style="opacity:calc\((.*?)\)"', svg)]
    net = Net([hidden[:HIDDEN], hidden[HIDDEN:], squares])
    assert [w.shape for w in net.layers] == SHAPES, f"{path} does not hold this network"
    return net


# --- time ----------------------------------------------------------------------------------------


def film(questions):
    """Type every question one key at a time, letting the network re-read it at each keystroke."""
    inputs, typed = [], []
    now, keys, start = 0.0, 0, None
    state = embed(questions[-1])
    drift = np.random.default_rng(1)

    def move(seconds, to):
        nonlocal now, state
        now, state = now + seconds, to
        inputs.append((now, state))

    for question in questions:
        for n in range(1, len(question) + 1):
            typed.append((now, keys + n))
            goal = embed(question[:n])
            for _ in range(2 if n < len(question) else SETTLE):
                move(KEY / 2, state + (goal - state) * EASE)
        move(KEY, goal)
        hold = HOLD if start else FIRST_HOLD
        start = start or now
        for _ in range(3):  # never quite still, but too little to flip a square
            move(hold / 4, goal + drift.normal(size=INPUTS) * 0.07)
        move(hold / 4, goal)
        keys += len(question)
    return inputs, typed, now, start


# --- shapes --------------------------------------------------------------------------------------


def spread(count, gap):
    return (np.arange(count) - (count - 1) / 2) * gap + WIDTH / 2


def threads(push, names, x0, y0, x1, y1, gain, busiest):
    """Wires, bundled by source neuron and by direction.

    `push[+1]` and `push[-1]` say how hard each target is pushed towards "on" while the source is
    positive or negative, so a bundle only lights up while it is really switching something on.
    Only the `busiest` share of the wires is drawn, and squaring keeps the quiet neurons dark.
    """
    every = np.concatenate([p[p > 0] for p in push.values()])
    faint, strong = np.quantile(every, [1 - busiest, 0.93])
    middle = (y0 + y1) // 2
    for j, name in enumerate(names):
        for sign, weights in push.items():
            paths = ""
            for kind, low, high in ((' class="s"', strong, np.inf), ("", faint, strong)):
                d = "".join(
                    f"M{num(x0[j], 1)} {y0}C{num(x0[j], 1)} {middle} {num(x1[i], 1)} {middle} {num(x1[i], 1)} {y1}"
                    for i in np.flatnonzero((weights[:, j] >= low) & (weights[:, j] < high))
                )
                paths += f'<path{kind} d="{d}"/>' if d else ""
            if paths:
                side = "max" if sign > 0 else "min"
                yield f'<g style="opacity:calc({gain}*var(--{name})*{side}(0,var(--{name})))">{paths}</g>'


def both_ways(weights):
    return {1: np.maximum(0, weights), -1: np.maximum(0, -weights)}


def neurons(xs, y, names, gain):
    """A row of small squares: the unlit ones, and the ones that glow with |activation|."""
    spots = [f'<rect x="{num(x - 4.5, 1)}" y="{y - 4.5}"' for x in xs]
    dark = "".join(f"{spot}/>" for spot in spots)
    lit = "".join(
        f'{spot} style="opacity:max({gain}*var(--{n}),-{gain}*var(--{n}))"/>' for spot, n in zip(spots, names)
    )
    return dark, lit


def cells(x, y, pitch, size, radius):
    """All 371 empty squares as one path."""
    side = size - 2 * radius
    square = f"h{num(side)}q{radius} 0 {radius} {radius}v{num(side)}q0 {radius}-{radius} {radius}h-{num(side)}q-{radius} 0-{radius}-{radius}v-{num(side)}q0-{radius} {radius}-{radius}z"
    return "".join(
        f"M{num(x + c * pitch + radius)} {num(y + r * pitch)}{square}" for r in range(ROWS) for c in range(COLS)
    )


# --- the network, alive ----------------------------------------------------------------------------


def hero(net, questions):
    inputs, typed, length, start = film(questions)
    at = lambda t: f"{num(100 * t / length)}%"
    asleep = ";".join(f"--{n}:{num(v)}" for n, v in zip(IN, embed(questions[0])))

    first, second, last = net.layers
    x_in, x1, x2 = spread(INPUTS, 20), spread(HIDDEN, 23), spread(HIDDEN, 31)
    x_out = np.arange(COLS) * PITCH + CELL / 2
    columns = last[:, :-1].reshape(ROWS, COLS, HIDDEN)
    wires = [
        *threads(both_ways(first[:, :-1]), IN, x_in, Y_IN + 6, x1, Y_H1 - 6, 0.25, 0.6),
        *threads(both_ways(second[:, :-1]), H1, x1, Y_H1 + 6, x2, Y_H2 - 6, 0.8, 0.5),
        *threads({s: p.sum(0) for s, p in both_ways(columns).items()}, H2, x2, Y_H2 + 6, x_out, Y_OUT - 3, 0.9, 0.38),
    ]
    dark, lit = zip(neurons(x_in, Y_IN, IN, 0.5), neurons(x1, Y_H1, H1, 1), neurons(x2, Y_H2, H2, 1))

    letters, caret, key = [], [], 0
    for question in questions:
        left, end = WIDTH / 2 - len(question) * CHAR / 2, key + len(question)
        caret += [left + (n + 1) * CHAR for n in range(len(question))]
        for n, char in enumerate(question):
            if char != " ":
                show = f"min(var(--key) - {key + n},{end + 1} - var(--key))"
                letters.append(f'<text x="{num(left + n * CHAR, 1)}" y="{Y_ASK}" style="opacity:{show}">{escape(char)}</text>')
        key = end

    squares = [
        f'<rect x="{c * PITCH}" y="{Y_OUT + r * PITCH}" style="opacity:calc({weighted_sum(last[r * COLS + c], H2)})"/>'
        for r in range(ROWS)
        for c in range(COLS)
    ]
    legend = "".join(
        f'<rect x="{WIDTH - 104 + n * 14}" y="{Y_FOOT - 9.5}" width="10" height="10" rx="2" fill="var(--l{n})"/>' for n in range(5)
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}">
<!--
  You looked. This picture is a neural network, and your browser is running it.

  16 numbers go in: the question, hashed. They pass through 24 sines (A to X), then 24 more (a to x),
  and come out as the opacity of 371 squares. The {WEIGHTS:,} numbers in between were learned.

  Change one and see what it forgets. The code that trained it is in this folder.
-->
<style>
{"".join(f'@property --{n}{{syntax:"&lt;number>";inherits:true;initial-value:0}}' for n in [*IN, *H1, *H2, "key", "caret"])}

{THEME}

#mind{{
/* the question. the animation at the bottom overwrites this as it types. */
{asleep};

/* 24 neurons */
{chr(10).join(f"--{n}:sin({weighted_sum(w, IN)});" for n, w in zip(H1, first))}

/* 24 more, reading the first 24 */
{chr(10).join(f"--{n}:sin({weighted_sum(w, H1)});" for n, w in zip(H2, second))}

--key:{len(questions[0])};--caret:{num(caret[len(questions[0]) - 1])};
animation:read {num(length)}s linear -{num(start)}s infinite,type {num(length)}s step-end -{num(start)}s infinite
}}

text{{font:16px {MONO};fill:var(--ink)}}
.f{{font:12px {SANS};fill:var(--mute)}}
#caret{{width:8px;height:18px;fill:var(--mute);transform:translateX(calc(1px*var(--caret) + 2px));animation:blink 1s step-end infinite}}
#off rect{{fill:var(--l0)}}
#lit rect{{fill:var(--hot)}}
#off rect,#lit rect{{width:9px;height:9px;rx:2px}}
#wires path{{fill:none;stroke:var(--on);stroke-width:.7px;stroke-opacity:.55}}
#wires .s{{stroke:var(--hot);stroke-width:1px;stroke-opacity:1}}
#graph rect{{width:{CELL}px;height:{CELL}px;rx:2.5px;fill:var(--on)}}

/* on a phone the words would be tiny */
@media(max-width:560px){{
#ask{{transform:scale(1.9);transform-origin:{WIDTH / 2}px {Y_ASK + 3}px}}
#left{{transform:scale(1.8);transform-origin:0 {Y_FOOT - 10}px}}
#right{{transform:scale(1.8);transform-origin:{WIDTH}px {Y_FOOT - 10}px}}
}}
@media(prefers-reduced-motion:reduce){{#mind,#caret{{animation:none}}}}
@keyframes blink{{50%{{opacity:0}}}}
@keyframes type{{{"".join(f"{at(t)}{{--key:{k};--caret:{num(caret[k - 1])}}}" for t, k in typed)}}}
@keyframes read{{
{chr(10).join(f"{at(t)}{{{';'.join(f'--{n}:{num(v)}' for n, v in zip(IN, p))}}}" for t, p in inputs)}
}}
</style>
{VIEWS}

<g id="off">{"".join(dark)}</g>
<path fill="var(--l0)" d="{cells(0, Y_OUT, PITCH, CELL, 2.5)}"/>
<g id="left"><text class="f" x="0" y="{Y_FOOT}">{WEIGHTS:,} contributions in the last frame</text></g>
<g id="right"><text class="f" x="{WIDTH - 110}" y="{Y_FOOT}" text-anchor="end">Less</text>{legend}<text class="f" x="{WIDTH}" y="{Y_FOOT}" text-anchor="end">More</text></g>

<g id="mind">
<g id="ask">{"".join(letters)}<rect id="caret" y="{Y_ASK - 14}"/></g>
<g id="wires">
{chr(10).join(wires)}
</g>
<g id="lit">{"".join(lit)}</g>

<!-- 371 squares. opacity clamps itself to 0..1, so it is the last activation function. -->
<g id="graph">
{chr(10).join(squares)}
</g>
</g>
</svg>
"""


# --- what it remembers, on paper --------------------------------------------------------------------


def cards(entries, footnote):
    """Small graphs, two to a row. Each entry is (caption, note, what the network shows)."""
    pitch, size, column, row, top = 7.6, 6, WIDTH - 401, 98, 18
    body = []
    for n, (caption, note, shown) in enumerate(entries):
        x, y = n % 2 * column, n // 2 * row + 8
        tenths = np.round(shown * 10).astype(int)
        glow = ""
        for level in sorted(set(tenths.flat) - {0}):
            spots = (f"M{num(c * pitch + 0.7)} {num(top + r * pitch + 0.7)}h4.6v4.6h-4.6z" for r, c in np.argwhere(tenths == level))
            glow += f'<path opacity="{num(level / 10)}" d="{"".join(spots)}"/>'
        body.append(
            f'<g transform="translate({num(x)} {y})"><text class="left" y="10">{escape(caption)}</text>'
            f'<text class="f right" x="401" y="10" text-anchor="end">{escape(note)}</text>'
            f'<path class="off" d="{cells(0, top, pitch, size, 1)}"/><g class="on">{glow}</g></g>'
        )
    height = (len(entries) + 1) // 2 * row + 14
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" height="{height}">
<style>
{THEME}
text{{font:13px {MONO};fill:var(--ink)}}
.f{{font:12px {SANS};fill:var(--mute)}}
.off{{fill:var(--l0)}}
.on{{fill:var(--on);stroke:var(--on);stroke-width:1.4px;stroke-linejoin:round}}
@media(max-width:560px){{
.left{{transform:scale(1.55);transform-origin:0 12px}}
.right{{transform:scale(1.55);transform-origin:401px 12px}}
.foot{{transform:scale(1.8);transform-origin:0 {height - 2}px}}
}}
</style>
{VIEWS}
{chr(10).join(body)}
<text class="f foot" x="0" y="{height - 4}">{escape(footnote)}</text>
</svg>
"""


def button(label):
    """GitHub's green button, because everyone already knows what to do with one."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 176 40" width="176" height="40">
<rect width="176" height="40" rx="6" fill="#238636"/>
<text x="88" y="25" text-anchor="middle" fill="#fff" style="font:500 16px {SANS}">{escape(label)}</text>
</svg>
"""
