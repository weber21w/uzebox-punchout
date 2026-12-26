"""Editable 240x16 RGB332 HUD, shared by fight and captured entrances."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import json
from PIL import Image

R = Path(__file__).resolve().parents[1]
SOURCE = R / 'assets/hud/fight-hud.png'


def rgb(color):
    return ((color & 7) * 255 // 7, ((color >> 3) & 7) * 255 // 7,
            (color >> 6) * 85)


@lru_cache(None)
def reference():
    report = json.loads((R / 'default/playable/ring-spi-report.json').read_text())
    raw = (R / 'default/playable/ring-spi-00.bin').read_bytes()
    return bytes(c for code in raw[:6400] for c in report['lookup'][code])


def create_source():
    """Explicit initialization only: normal builds never overwrite user art."""
    assert not SOURCE.exists(), SOURCE
    old = reference()[20 * 240:44 * 240]
    pixels = bytearray(old[:16 * 240])
    for y in range(12, 16):
        for x in range(72, 192):
            pixels[y * 240 + x] = 0 if y == 14 else 119
        for x in range(192, 240):
            color = old[(y + 8) * 240 + x]
            pixels[y * 240 + x] = 216 if color == 255 else color
    image = Image.new('RGB', (240, 16))
    image.putdata([rgb(c) for c in pixels])
    SOURCE.parent.mkdir(parents=True, exist_ok=True)
    image.save(SOURCE)


@lru_cache(None)
def source():
    with Image.open(SOURCE) as image:
        assert image.size == (240, 16), ('HUD must remain 240x16 pixels', image.size)
        colors = {rgb(c): c for c in range(256)}
        pixels = list(image.convert('RGB').getdata())
        unexpected = set(pixels) - colors.keys()
        assert not unexpected, ('Use exact RGB332 colors; disable antialiasing', sorted(unexpected)[:8])
        return bytes(colors[p] for p in pixels)


@lru_cache(None)
def edits():
    # Preserve captured live digits and bars unless the source actually changes
    # their pixels. Gameplay always draws those fields over the PNG at runtime.
    old = reference()[20 * 240:36 * 240]
    return [(i, color) for i, color in enumerate(source()) if old[i] != color]


def crop_rgb(pixels):
    """Crop native 240x232 RGB332 captures, preserving animation and fades."""
    hud = bytearray(pixels[20 * 240:36 * 240])
    # Derive each static color's current shade from the original HUD. This
    # follows captured palette fades rather than painting a bright HUD on top.
    old = reference()[20 * 240:44 * 240]
    current = pixels[20 * 240:44 * 240]
    shades = {}
    for base in set(old):
        counts = Counter(value for a, value in zip(old, current) if a == base)
        shades[base] = counts.most_common(1)[0][0]
    for i, color in edits():
        hud[i] = shades.get(color, color)
    return bytes(hud) + pixels[48 * 240:224 * 240]


def crop_ring(raw, lookup):
    ids = {bytes(triple): i for i, triple in enumerate(lookup)}
    pixels = source()
    missing = {pixels[a:a + 3] for a in range(0, len(pixels), 3)} - ids.keys()
    assert not missing, ('HUD triplets exceed the current ring palette', sorted(missing)[:8])
    result = bytearray(raw)
    result[:16 * 80] = bytes(ids[pixels[a:a + 3]] for a in range(0, len(pixels), 3))
    return bytes(result)


if __name__ == '__main__':
    import sys
    if '--init' in sys.argv:
        create_source()
    print(SOURCE)
