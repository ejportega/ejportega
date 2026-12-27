"""A tiny pixel-art canvas that writes compact SVG. Standard library only."""

FONT = {
    "A": "0110/1001/1111/1001/1001", "B": "1110/1001/1110/1001/1110", "C": "0111/1000/1000/1000/0111",
    "D": "1110/1001/1001/1001/1110", "E": "111/100/110/100/111", "F": "111/100/110/100/100",
    "G": "0111/1000/1011/1001/0111", "H": "1001/1001/1111/1001/1001", "I": "1/1/1/1/1",
    "J": "0011/0001/0001/1001/0110", "K": "1001/1010/1100/1010/1001", "L": "100/100/100/100/111",
    "M": "10001/11011/10101/10001/10001", "N": "1001/1101/1011/1001/1001", "O": "0110/1001/1001/1001/0110",
    "P": "1110/1001/1110/1000/1000", "Q": "0110/1001/1001/1011/0111", "R": "1110/1001/1110/1010/1001",
    "S": "0111/1000/0110/0001/1110", "T": "111/010/010/010/010", "U": "1001/1001/1001/1001/0110",
    "V": "10001/10001/01010/01010/00100", "W": "10001/10001/10101/11011/10001", "X": "101/101/010/101/101",
    "Y": "101/101/010/010/010", "Z": "1111/0010/0100/1000/1111", "0": "0110/1001/1001/1001/0110",
    "1": "01/11/01/01/01", "2": "1110/0001/0110/1000/1111", "3": "1110/0001/0110/0001/1110",
    "4": "1001/1001/1111/0001/0001", "5": "1111/1000/1110/0001/1110", "6": "0110/1000/1110/1001/0110",
    "7": "1111/0001/0010/0100/0100", "8": "0110/1001/0110/1001/0110", "9": "0110/1001/0111/0001/0110",
    "#": "01010/11111/01010/11111/01010", "-": "000/000/111/000/000", "_": "000/000/000/000/111",
    ".": "0/0/0/0/1", "+": "000/010/111/010/000", "?": "110/001/010/000/010", " ": "00/00/00/00/00",
}


def text_width(text, scale=1):
    return sum(len(FONT[c].split("/")[0]) + 1 for c in text.upper()) * scale - scale


class Canvas:
    def __init__(self):
        self.px = {}

    def rect(self, x, y, w, h, color):
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.px[i, j] = color
        return self

    def dot(self, x, y, color):
        self.px[x, y] = color
        return self

    def text(self, x, y, text, color, scale=1, center=False):
        if center:
            x -= text_width(text, scale) // 2
        for c in text.upper():
            rows = FONT[c].split("/")
            for j, row in enumerate(rows):
                for i, bit in enumerate(row):
                    if bit == "1":
                        self.rect(x + i * scale, y + j * scale, scale, scale, color)
            x += (len(rows[0]) + 1) * scale
        return self

    def svg(self):
        """Merge pixels into horizontal runs, one <path> per color."""
        runs, paths = {}, []
        for (x, y), color in self.px.items():
            runs.setdefault(color, {}).setdefault(y, []).append(x)
        for color, rows in runs.items():
            d = []
            for y in sorted(rows):
                xs = sorted(rows[y])
                start = prev = xs[0]
                for x in xs[1:] + [None]:
                    if x != prev + 1 if x is not None else True:
                        d.append(f"M{start} {y}h{prev - start + 1}v1H{start}")
                        start = x
                    prev = x
            paths.append(f'<path fill="{color}" d="{"".join(d)}"/>')
        return "".join(paths)
