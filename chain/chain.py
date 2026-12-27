#!/usr/bin/env python3
"""The blockchain behind this README.

Every block commits to the one before it with SHA-256 and proves its work with
a hash that starts with five zeros. Change any block and the chain breaks.

    python3 chain/chain.py verify    check every hash, link and proof of work
    python3 chain/chain.py mine      mine all open "mine: <ore>" issues (used by the workflow)
    python3 chain/chain.py render    redraw the picture and the ledger

Standard library only.
"""
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from pixel import Canvas, text_width

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CHAIN = HERE / "chain.json"
README = ROOT / "README.md"
OWNER = "ejportega"
DIFFICULTY = "00000"
#            top        left       right      spark
ORES = {
    "amber":    ("#ffe39a", "#ffb43c", "#c9701f", "#fff6d8"),
    "ruby":     ("#ffa3b5", "#f0476a", "#a32450", "#ffe1e8"),
    "emerald":  ("#a8f5bd", "#38c97a", "#1b7d5b", "#e4ffec"),
    "diamond":  ("#c6fbff", "#4fd6ee", "#2487b8", "#ffffff"),
    "amethyst": ("#dcc6ff", "#9a6bff", "#5a36b8", "#f3ebff"),
}
TITLE = re.compile(r"mine: (%s)" % "|".join(ORES))
LOGIN = re.compile(r"[A-Za-z0-9_-]{1,60}")


# --- chain -----------------------------------------------------------------

def digest(block):
    keys = ("height", "time", "miner", "ore", "issue", "prev", "nonce")
    return hashlib.sha256("|".join(str(block[k]) for k in keys).encode()).hexdigest()


def mine(chain, miner, ore, issue):
    """Search for the nonce that makes the hash start with DIFFICULTY."""
    block = {
        "height": len(chain),
        "time": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "miner": miner,
        "ore": ore,
        "issue": issue,
        "prev": chain[-1]["hash"] if chain else "0" * 64,
        "nonce": 0,
    }
    while not (found := digest(block)).startswith(DIFFICULTY):
        block["nonce"] += 1
    block["hash"] = found
    return block


def verify(chain):
    prev = "0" * 64
    for height, block in enumerate(chain):
        if block["height"] != height:
            raise ValueError(f"block {height}: wrong height")
        if block["prev"] != prev:
            raise ValueError(f"block {height}: does not link to the block before it")
        if digest(block) != block["hash"]:
            raise ValueError(f"block {height}: contents do not match its hash")
        if not block["hash"].startswith(DIFFICULTY):
            raise ValueError(f"block {height}: no proof of work")
        prev = block["hash"]


# --- picture ---------------------------------------------------------------

SLOTS = [10, 54, 116, 162, 208, 262]
STYLE = """
.a{animation:flick 3.1s steps(1) infinite}
.g{animation:pulse 3.6s ease-in-out infinite}
.w{animation:pulse 1.6s steps(4) infinite}
.p1{animation:on .9s steps(1) infinite}
.p2{animation:off .9s steps(1) infinite}
@keyframes flick{0%,100%{opacity:1}42%{opacity:.75}46%{opacity:1}71%{opacity:.85}76%{opacity:1}}
@keyframes pulse{0%,100%{opacity:0}50%{opacity:1}}
@keyframes on{0%{opacity:1}50%{opacity:0}}
@keyframes off{0%{opacity:0}50%{opacity:1}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}.p2,.g{opacity:0}}
"""


def cube(x, y, ore, n=13, depth=14):
    top, left, right, spark = ORES[ore]
    c = Canvas()
    for col in range(2 * n):
        rise = min(col, 2 * n - 1 - col) // 2
        mid = y + n // 2
        c.rect(x + col, mid - rise, 1, 2 * rise + 1, top)
        c.rect(x + col, mid + rise + 1, 1, depth, left if col < n else right)
    for col in range(2, n - 2, 4):
        c.rect(x + col, y + n // 2 + col // 2 + 5, 2, 5, top)
        c.rect(x + 2 * n - 2 - col, y + n // 2 + col // 2 + 5, 2, 5, left)
    c.rect(x + n - 3, y + n // 2 - 1, 6, 2, spark)
    return c


def ghost(x, y, color, n=13, depth=14):
    """Dashed outline of a block nobody has mined yet."""
    c = Canvas()
    mid = y + n // 2
    for col in range(2 * n):
        rise = min(col, 2 * n - 1 - col) // 2
        if col % 4 < 2:
            for yy in (mid - rise, mid + rise, mid + rise + depth):
                c.dot(x + col, yy, color)
    for i in range(depth):
        if i % 4 < 2:
            for col in (0, n - 1, 2 * n - 1):
                c.dot(x + col, mid + min(col, 2 * n - 1 - col) // 2 + i, color)
    return c


def link(x1, x2, y):
    c = Canvas()
    for i, x in enumerate(range(x1, x2, 4)):
        if i % 2:
            c.rect(x, y + 1, 4, 1, "#e6e9ff")
        else:
            c.rect(x, y, 4, 1, "#aab0dc").rect(x, y + 2, 4, 1, "#6d73a6").dot(x, y + 1, "#aab0dc").dot(x + 3, y + 1, "#6d73a6")
    return c


def robot(x, y):
    c = Canvas()
    c.rect(x + 2, y - 3, 11, 3, "#ffb43c").rect(x + 1, y - 1, 13, 1, "#c9701f").rect(x + 1, y - 3, 3, 2, "#fff6d8")
    c.rect(x, y, 15, 10, "#d8dcf5").rect(x + 13, y, 2, 10, "#9a9fd0").rect(x + 1, y + 2, 11, 6, "#1a1c3d")
    c.rect(x + 2, y + 4, 2, 3, "#5ef0ff").rect(x + 7, y + 4, 2, 3, "#5ef0ff")
    c.rect(x + 4, y + 10, 7, 1, "#6a6fa0").rect(x + 1, y + 11, 13, 7, "#b9bee6").rect(x + 12, y + 11, 2, 7, "#8287b8")
    c.rect(x + 4, y + 13, 3, 2, "#ffb43c").rect(x + 3, y + 18, 3, 3, "#6a6fa0").rect(x + 9, y + 18, 3, 3, "#6a6fa0")
    return c


def pickaxe(x, y, struck):
    """Two poses: raised above the helmet, then down on the rock."""
    c = Canvas()
    if struck:
        for i in range(11):
            c.rect(x + 2 - i, y + 13 - i // 3, 2, 2, "#b57a52")
        for i, dx in enumerate((1, 0, -1, -1, -1, -1, 0, 1)):
            c.rect(x - 9 + dx, y + 5 + i, 3, 1, "#e6e9ff" if i < 4 else "#8b90bd")
        for dx, dy in ((-13, 4), (-15, 8), (-12, 13), (-16, 12), (-10, 2)):
            c.dot(x + dx, y + dy, "#fff6d8")
        c.rect(x, y + 12, 3, 3, "#9a9fd0")
    else:
        for i in range(12):
            c.rect(x + 1 - i // 3, y + 13 - i * 2, 2, 2, "#b57a52")
        for i, dy in enumerate((3, 2, 1, 0, 0, 0, 1, 2, 3)):
            c.rect(x - 7 + i, y - 12 + dy, 1, 3, "#e6e9ff" if i > 3 else "#8b90bd")
        c.rect(x, y + 11, 3, 3, "#9a9fd0")
    return c


def fit(name, width):
    name = name.upper()
    if text_width(name) <= width:
        return name
    while text_width(name + "..") > width:
        name = name[:-1]
    return name + ".."


def picture(chain):
    shown = chain[-5:]
    y, out = 64, []
    miners = len({b["miner"] for b in chain})
    out.append(Canvas().text(116, 24, "mine the next block", "#7a3d12", 2).svg().replace("<path", '<path transform="translate(0 1)"'))
    out.append(f'<g class="a">{Canvas().text(116, 23, "mine the next block", "#ffd98a", 2).svg()}</g>')
    stats = f"pick an ore below    blocks {len(chain)}   miners {miners}"
    out.append(Canvas().text(126, 38, stats, "#d9b8f0").svg())

    for i, block in enumerate(shown):
        x = SLOTS[i]
        if i == 0 and len(chain) > len(shown):
            out.append(link(0, x, y + 18).svg())
        out.append(link(x + 26, SLOTS[i + 1], y + 18).svg())
    for i, block in enumerate(shown):
        x, (top, _, _, spark) = SLOTS[i], ORES[block["ore"]]
        out.append(cube(x, y, block["ore"]).svg())
        shine = Canvas()
        for (px, py), color in cube(x, y, block["ore"]).px.items():
            if color == top:
                shine.dot(px, py, spark)
        out.append(f'<g class="g" style="animation-delay:{i * .35:.2f}s">{shine.svg()}</g>')
        label = Canvas().text(x + 13, y - 9, f"#{block['height']}", top, center=True)
        label.text(x + 13, 103, fit(block["miner"], 43), "#f4f0ff", center=True)
        label.text(x + 13, 111, block["hash"][:8], "#8a76a8", center=True)
        out.append(label.svg())

    here = len(shown)
    for x in SLOTS[here + 1:]:
        out.append(ghost(x, y, "#4a3658").svg())
    x = SLOTS[here]
    out.append(ghost(x, y, "#a8814a").svg())
    out.append(f'<g class="w">{ghost(x, y, "#ffe39a").text(x + 13, y + 14, "?", "#ffe39a", 2, True).svg()}</g>')
    out.append(Canvas().text(x + 13, y - 9, f"#{len(chain)}", "#ffd98a", center=True).text(x + 13, 103, "you", "#ffd98a", center=True).svg())
    out.append(robot(x + 34, 72).svg())
    out.append(f'<g class="p1">{pickaxe(x + 32, 72, False).svg()}</g><g class="p2">{pickaxe(x + 32, 72, True).svg()}</g>')

    alt = f"A robot mining block {len(chain)} in a cave under the room. Latest blocks: " + ", ".join(
        f"#{b['height']} by {b['miner']}" for b in shown)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 124" width="1280" height="496" role="img" '
            f'shape-rendering="crispEdges"><title>{alt}</title><style>{STYLE}</style>'
            f'{(HERE / "cave.svgpart").read_text()}{"".join(out)}</svg>'), alt


def ledger(chain):
    rows = ["| Block | Miner | Ore | Hash |", "| :-- | :-- | :-- | :-- |"]
    for b in reversed(chain[-5:]):
        rows.append(f"| #{b['height']} | [{b['miner']}](https://github.com/{b['miner']}) | {b['ore']} | `{b['hash'][:16]}` |")
    return "\n".join(rows)


def between(text, name, body):
    start, end = f"<!-- {name} -->", f"<!-- /{name} -->"
    head, rest = text.split(start, 1)
    return head + start + body + end + rest.split(end, 1)[1]


def render(chain):
    svg, alt = picture(chain)
    # A new file name per block, so GitHub's image cache never shows an old chain.
    name = f"block-{len(chain) - 1}.svg"
    for old in HERE.glob("block-*.svg"):
        old.unlink()
    (HERE / name).write_text(svg)
    text = README.read_text()
    text = between(text, "mine", f'<img src="chain/{name}" width="100%" align="top" alt="{alt}">')
    text = between(text, "ledger", f"\n\n{ledger(chain)}\n\n")
    README.write_text(text)


# --- GitHub ----------------------------------------------------------------

def sh(*args, check=True):
    return subprocess.run(args, check=check, text=True, capture_output=True, cwd=ROOT).stdout.strip()


def close(number, message):
    sh("gh", "issue", "close", str(number), "--comment", message)


def run(chain):
    """Mine every open request, publish the result, then answer each miner."""
    issues = json.loads(sh("gh", "issue", "list", "--state", "open", "--limit", "200", "--json", "number,title,author"))
    done = {b["issue"]: b for b in chain}
    replies = []
    fresh = []
    for issue in sorted(issues, key=lambda i: i["number"]):
        number, miner = issue["number"], issue["author"]["login"]
        match = TITLE.fullmatch(issue["title"].strip().lower())
        if not match or not LOGIN.fullmatch(miner):
            continue
        if number in done:
            replies.append((number, f"Block #{done[number]['height']} is already yours."))
        elif len(chain) > 1 and chain[-1]["miner"] == miner:
            replies.append((number, "You mined the last block, so someone else has to go next. Come back after them!"))
        else:
            block = mine(chain, miner, match[1], number)
            chain.append(block)
            fresh.append(block)
            replies.append((number, (
                f"⛏️ **Block #{block['height']} is yours.** It took {block['nonce'] + 1:,} hashes to find.\n\n"
                f"```\nhash {block['hash']}\nprev {block['prev']}\n```\n"
                f"Your name is now on the [profile](https://github.com/{OWNER}). "
                f"Every later block builds on yours.")))
    if fresh:
        verify(chain)
        CHAIN.write_text(json.dumps(chain, indent=1) + "\n")
        render(chain)
        sh("git", "config", "user.name", "github-actions[bot]")
        sh("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
        sh("git", "add", "-A", "chain", "README.md")
        sh("git", "commit", "-m", "Mine " + ", ".join(f"#{b['height']}" for b in fresh))
        sh("git", "pull", "--rebase")
        sh("git", "push")
    for number, message in replies:
        close(number, message)
    print(f"Mined {len(fresh)} block(s), answered {len(replies)} issue(s).")


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "verify"
    chain = json.loads(CHAIN.read_text()) if CHAIN.exists() else []
    if command == "genesis" and not chain:
        chain = [mine([], OWNER, "amethyst", 0)]
        CHAIN.write_text(json.dumps(chain, indent=1) + "\n")
        render(chain)
        return
    verify(chain)
    if command == "verify":
        print(f"OK: {len(chain)} block(s), every hash, link and proof of work checks out.")
    elif command == "render":
        render(chain)
    elif command == "mine":
        run(chain)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        sys.exit(f"INVALID CHAIN: {error}")
    except subprocess.CalledProcessError as error:
        sys.exit(f"{' '.join(error.cmd[:3])} failed: {error.stderr}")
