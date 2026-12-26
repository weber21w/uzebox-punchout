#!/usr/bin/env python3
"""Build clean v8 Title screen (Scene 14) with helper text removed.

Reads resource 14 (Title screen, PSC2) from the frozen Dec 9 baseline cartridge,
verifies rows 192..199 contain the 'UP DOWN ADJUST LAG' helper text bounded by
solid black rows, clears rows 192..199 to the exact solid-black triplet index,
and writes build/v8-assets/scenes/scene-14.bin (preserving all palette, menu
strip, and audio offsets unchanged).
"""
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from probe_128k_round_buffers import resource

BASE_UZE = ROOT / 'build/triplet-60fps-baseline/dist-128k-dec09-PUNCHOUT.UZE'
OUT_DIR = ROOT / 'build/v8-assets/scenes'


def build():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cart = BASE_UZE.read_bytes()
    raw = bytearray(resource(cart, 14))
    assert raw[:4] == b'PSC2'

    pal = raw[512:1280]
    # Find the exact solid-black triplet index used on the blank row above helper text (y=184).
    black_idx = raw[1280 + 184 * 80]
    assert pal[black_idx] == 0 and pal[256 + black_idx] == 0 and pal[512 + black_idx] == 0, (
        f'Expected pure black triplet at row 184, got idx={black_idx}'
    )
    # Verify surrounding rows 184..191 and 200..223 are already solid black,
    # and rows 192..199 contain the non-black helper text.
    assert all(b == black_idx for b in raw[1280 + 184 * 80:1280 + 192 * 80])
    assert all(b == black_idx for b in raw[1280 + 200 * 80:1280 + 224 * 80])
    helper_slice = raw[1280 + 192 * 80:1280 + 200 * 80]
    non_black = sum(1 for b in helper_slice if b != black_idx)
    assert non_black > 50, f'Expected helper text pixels at rows 192..199, found only {non_black}'

    # Clear rows 192..199 ('UP DOWN ADJUST LAG') to solid black.
    raw[1280 + 192 * 80:1280 + 200 * 80] = bytes([black_idx]) * (8 * 80)

    out_bin = OUT_DIR / 'scene-14.bin'
    out_bin.write_bytes(raw)

    # Render preview PNG for visual inspection.
    pix = raw[1280:1280 + 18560]
    img = Image.new('RGB', (240, 232))
    out_rgb = []
    for v in pix:
        for c in range(3):
            b = pal[c * 256 + v]
            out_rgb.append(((b & 7) * 255 // 7, ((b >> 3) & 7) * 255 // 7, (b >> 6) * 85))
    img.putdata(out_rgb)
    preview = OUT_DIR / 'scene-14-preview.png'
    img.save(preview)

    report = {
        'resource': 14,
        'bytes': len(raw),
        'sha256': hashlib.sha256(raw).hexdigest(),
        'cleared_rows': [192, 199],
        'cleared_non_black_triplets': non_black,
        'black_triplet_index': black_idx,
        'preview': str(preview.relative_to(ROOT)),
    }
    (OUT_DIR / 'scene-14.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'BUILT {out_bin}: {len(raw)} B (cleared {non_black} helper-text triplets at rows 192..199)')


if __name__ == '__main__':
    build()
