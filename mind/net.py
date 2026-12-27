"""The network: a question goes in as 16 numbers, a picture comes out as 371 squares.

    question -> 16 trigram features -> 24 sines -> 24 sines -> 7 x 53 squares

Everything here is mirrored, weight for weight, by the stylesheet that draw.py writes.
"""

import zlib

import numpy as np

from glyphs import COLS, ROWS, bitmap

INPUTS, HIDDEN, OUTPUTS = 16, 24, ROWS * COLS
SHAPES = [(HIDDEN, INPUTS + 1), (HIDDEN, HIDDEN + 1), (OUTPUTS, HIDDEN + 1)]
WEIGHTS = sum(a * b for a, b in SHAPES)

DECIMALS = 2  # what the stylesheet stores
MARGIN = 0.15  # how far past 0 or 1 a square is pushed, so rounding can't flip it


def embed(question):
    """Hash a question's character trigrams into a point with 16 coordinates."""
    text = f"  {question.lower()} "
    point = np.zeros(INPUTS)
    for i in range(len(text) - 2):
        seed = zlib.crc32(text[i : i + 3].encode())
        point += np.random.RandomState(seed).normal(size=INPUTS)
    return np.round(point / np.linalg.norm(point) * np.sqrt(INPUTS), DECIMALS)


def _with_bias(x):
    return np.hstack([x, np.ones((len(x), 1))])


class Net:
    def __init__(self, layers):
        self.layers = [np.array(w, dtype=float) for w in layers]

    @classmethod
    def newborn(cls, seed=0):
        rng = np.random.default_rng(seed)
        a, b, c = (rng.normal(size=s) for s in SHAPES)
        return cls([a * 1.6 / np.sqrt(INPUTS), b * 1.6 / np.sqrt(HIDDEN / 2), c * 0.02])

    def sums(self, points):
        """Each layer's weighted sums for a batch of points, before any activation."""
        x, out = np.atleast_2d(points), []
        for w in self.layers:
            out.append(_with_bias(x) @ w.T)
            x = np.sin(out[-1])
        return out

    def answer(self, question):
        """What the graph shows. Clamping to [0, 1] is free: CSS does it to `opacity`."""
        return np.clip(self.sums(embed(question))[-1][0], 0, 1).reshape(ROWS, COLS)

    def recall(self, question, word):
        """Overlap between what it shows and what it was taught, from 0 to 1."""
        shown, taught = self.answer(question), bitmap(word)
        return float(np.minimum(shown, taught).sum() / np.maximum(shown, taught).sum())

    def rounded(self):
        return Net([np.round(w, DECIMALS) for w in self.layers])

    def study(self, lessons, steps=400, rate=0.004):
        """Adam on a squared hinge: a square stops pulling once it is clearly on or off."""
        x = np.array([embed(q) for q, _ in lessons])
        target = np.array([bitmap(a).ravel() for _, a in lessons])
        sign = target * 2 - 1
        m = [np.zeros_like(w) for w in self.layers]
        v = [np.zeros_like(w) for w in self.layers]
        for t in range(1, steps + 1):
            s1, s2, shown = self.sums(x)
            miss = sign * np.maximum(0, sign * (target - shown) + MARGIN)
            if not miss.any():
                break
            d3 = -miss
            d2 = d3 @ self.layers[2][:, :-1] * np.cos(s2)
            d1 = d2 @ self.layers[1][:, :-1] * np.cos(s1)
            grads = [
                d1.T @ _with_bias(x),
                d2.T @ _with_bias(np.sin(s1)),
                d3.T @ _with_bias(np.sin(s2)),
            ]
            for i, g in enumerate(grads):
                m[i] = 0.9 * m[i] + 0.1 * g
                v[i] = 0.999 * v[i] + 0.001 * g * g
                self.layers[i] -= rate * (m[i] / (1 - 0.9**t)) / (np.sqrt(v[i] / (1 - 0.999**t)) + 1e-8)
        return t
