"""python3 mind "is this a gif?" asks the network in mind.svg a question, without a browser."""

import sys
from pathlib import Path

import draw

net = draw.load(Path(__file__).parent / "mind.svg")
for row in net.answer(" ".join(sys.argv[1:]) or "who made you?"):
    print("".join(f"\033[38;2;{int(22 + 35 * v)};{int(27 + 184 * v)};{int(34 + 49 * v)}m■\033[0m " for v in row))
