"""Lossless resident opponent rows: three local 2-bit palettes plus indexed4.

Records begin with a format byte: zero retains the native 32-byte indexed4
row; 1..3 select a four-color palette and sixteen packed 2-bit bytes.
Palette selection depends only on artwork, never a gameplay trace.
"""
from collections import Counter


def indices(row):
    assert len(row) == 32
    return tuple(v for byte in row for v in (byte >> 4, byte & 15))


def choose_palettes(rows, limit=3):
    counts = Counter(frozenset(indices(row)) for row in rows)
    candidates = sorted((s for s in counts if len(s) <= 4), key=lambda s: tuple(sorted(s)))
    remaining = dict(counts)
    chosen = []
    for _ in range(limit):
        best = max(candidates, key=lambda s: (sum(n for t, n in remaining.items() if t <= s), len(s), tuple(sorted(s))))
        if not sum(n for t, n in remaining.items() if t <= best):
            break
        chosen.append(tuple(sorted(best)) + (0,) * (4-len(best)))
        remaining = {t:n for t,n in remaining.items() if not t <= best}
        candidates.remove(best)
        if not candidates:
            break
    return tuple(chosen)


def encode(row, palettes):
    values = indices(row)
    colors = set(values)
    for number, palette in enumerate(palettes, 1):
        if colors <= set(palette):
            mapping = {v:palette.index(v) for v in colors}
            codes = [mapping[v] for v in values]
            return bytes((number,)) + bytes(sum(codes[i+j] << (6-2*j) for j in range(4)) for i in range(0,64,4))
    return bytes((0,)) + row


def decode(record, palettes):
    number = record[0]
    assert number <= len(palettes)
    if not number:
        assert len(record) == 33
        return record[1:]
    assert len(record) == 17
    palette = palettes[number-1]
    values = [palette[(byte >> shift) & 3] for byte in record[1:] for shift in (6,4,2,0)]
    return bytes((values[i] << 4) | values[i+1] for i in range(0,64,2))


def rgb_lookup(palette, native_colors):
    """A scanline page maps the upper two source bits directly to RGB332."""
    assert len(palette) == 4
    return bytes(native_colors[palette[byte >> 6]] for byte in range(256))
