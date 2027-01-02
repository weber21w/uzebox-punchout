#!/usr/bin/env python3
"""Restore Mac's boots (y=208..215, x=0..71) on Circuit Champion scenes 19, 20, 21.

In build_playable_scenes.py, drawing the live record strip ("00-00 00KO" at
stat_y=208, stat_x=75..165) cleared the entire width x=0..240 across rows
208..215, slicing off the bottom 8 pixels of Mac's boots (x=23..60, y=208..215).

This script reads the preserved base scenes 19..21 (Minor/Major/World Champion)
and restores rows 208..215 columns 0..71 (triplets 0..23) directly from the real
NES $B957 render while keeping the live record strip (x=75..165), header, audio,
and scene byte size 100% intact. Outputs build/v8-assets/scenes/scene-{19,20,21}.bin.
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/v8-assets/scenes'
sys.path.insert(0, str(ROOT / 'tools'))

from screen_capture import Memory, CPU, render, NES_RGB, rgb_to_uzebox332

SECTOR = 512
DIRECTORY = 121 * SECTOR


def resource(cart: bytes, index: int) -> bytes:
    sec, cnt = struct.unpack_from('<HH', cart, DIRECTORY + 8 + index * 4)
    assert sec >= 122 and cnt
    return cart[sec * SECTOR:(sec + cnt) * SECTOR]


def render_nes_champion(match_next: int) -> bytes:
    m = Memory()
    m[0x10] = 16
    m[1] = match_next
    c = CPU(m)
    c.call(0xAAE5)
    c.call(0xAB4E)
    m[6] = 1
    m[0x3D3] = 2
    m[0] = 0xFE
    c.call(0xB957, maxsteps=500000)
    return bytes(rgb_to_uzebox332(NES_RGB[v]) for v in render(m))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    base_path = ROOT / 'build/triplet-60fps-baseline/dist-128k-dec09-PUNCHOUT.UZE'
    if not base_path.exists():
        base_path = ROOT / 'dist/128k/PUNCHOUT.UZE'
    cart = base_path.read_bytes()

    report = []
    for idx, name, match_next in ((19, 'minor', 3), (20, 'major', 7), (21, 'world', 13)):
        raw = bytearray(resource(cart, idx))
        assert raw[:4] == b'PSC2', (idx, raw[:4])
        pal = bytearray(raw[512:1280])
        pix = bytearray(raw[1280:1280 + 18560])
        used = set(pix) | set(raw[16:256])
        next_id = max(used) + 1
        triple_to_id = {
            bytes((pal[v], pal[256 + v], pal[512 + v])): v
            for v in sorted(used)
        }

        nes_u8 = render_nes_champion(match_next)
        # Verify rows 204..207 x=0..71 match existing scene 100% before patching 208..215
        for y in range(204, 208):
            for tx in range(24):
                v = pix[y * 80 + tx]
                cur_t = bytes((pal[v], pal[256 + v], pal[512 + v]))
                nes_t = nes_u8[y * 240 + tx * 3:y * 240 + tx * 3 + 3]
                assert cur_t == nes_t, (idx, y, tx, cur_t, nes_t)

        added = 0
        patched_cells = 0
        for y in range(208, 216):
            for tx in range(24):  # x=0..71, safely left of stat_x=75
                t = nes_u8[y * 240 + tx * 3:y * 240 + tx * 3 + 3]
                if t not in triple_to_id:
                    assert next_id < 256, (idx, next_id)
                    triple_to_id[t] = next_id
                    pal[next_id] = t[0]
                    pal[256 + next_id] = t[1]
                    pal[512 + next_id] = t[2]
                    next_id += 1
                    added += 1
                new_id = triple_to_id[t]
                if pix[y * 80 + tx] != new_id:
                    pix[y * 80 + tx] = new_id
                    patched_cells += 1

        raw[512:1280] = pal
        raw[1280:1280 + 18560] = pix

        # Lossless round-trip assertion on y=208..215, x=0..71
        for y in range(208, 216):
            for tx in range(24):
                v = raw[1280 + y * 80 + tx]
                got = bytes((raw[512 + v], raw[512 + 256 + v], raw[512 + 512 + v]))
                exp = nes_u8[y * 240 + tx * 3:y * 240 + tx * 3 + 3]
                assert got == exp, (idx, y, tx, got, exp)

        out_bin = OUT / f'scene-{idx}.bin'
        out_bin.write_bytes(bytes(raw))
        info = dict(
            scene=idx,
            name=f'champion-{name}',
            bytes=len(raw),
            triples_before=next_id - added,
            triples_added=added,
            triples_total=next_id,
            patched_cells=patched_cells,
            sha256=hashlib.sha256(raw).hexdigest(),
        )
        (OUT / f'scene-{idx}.json').write_text(json.dumps(info, indent=2) + '\n')
        report.append(info)
        print(f'Scene {idx} (champion-{name}): {len(raw)} B, triples {next_id-added}->{next_id}/256, patched_cells={patched_cells}')

        # Save preview PNG in scratch for visual inspection
        rgb = bytearray(240 * 232 * 3)
        for y in range(232):
            for tx in range(80):
                v = raw[1280 + y * 80 + tx]
                for ch in range(3):
                    col = raw[512 + ch * 256 + v]
                    o = (y * 240 + tx * 3 + ch) * 3
                    rgb[o:o + 3] = bytes(((col & 7) * 255 // 7, ((col >> 3) & 7) * 255 // 7, (col >> 6) * 85))
        im = Image.frombytes('RGB', (240, 232), bytes(rgb))
        im.save(Path('/home/datastream/.gemini/antigravity/brain/c5d723e9-3502-425c-9709-7b8383e163b0/scratch') / f'fixed_champ_{idx}_{name}.png')

    # Also align Ending scene 38's y=160..167 record strip ("00-00 00KO") to match
    # scene_record()'s 6-digit stride at x=25 (same exact strip layout as scene 19).
    # Previously scene 38 kept a single-digit "0 - 0  0KO" template whose baked '0'
    # left a 1-px vertical white bar before '-' and whose 'K' left stem got clipped.
    ref19 = (OUT / 'scene-19.bin').read_bytes()
    ref19_pal = ref19[512:1280]
    ref19_pix = ref19[1280:1280 + 18560]

    raw38 = bytearray(resource(cart, 38))
    assert raw38[:4] == b'PSC2' and raw38[13] == 160 and raw38[14] == 25
    pal38 = bytearray(raw38[512:1280])
    pix38 = bytearray(raw38[1280:1280 + 18560])
    used38 = set(pix38) | set(raw38[16:256])
    next38 = max(used38) + 1
    tmap38 = {
        bytes((pal38[v], pal38[256 + v], pal38[512 + v])): v
        for v in sorted(used38)
    }
    # Copy exact pixel triples for x=72..170 (triplets 24..56) across rows 160..167
    # from scene 19's verified y=208..215 strip, remapping scene 19's navy bg to scene 38's exact blue bg!
    bg19 = ref19_pal[ref19_pix[208 * 80]]
    bg38 = pal38[pix38[160 * 80]]
    added38 = 0
    patched38 = 0
    for r in range(8):
        for tx in range(24, 57):
            v19 = ref19_pix[(208 + r) * 80 + tx]
            t = bytes(bg38 if c == bg19 else c for c in (ref19_pal[v19], ref19_pal[256 + v19], ref19_pal[512 + v19]))
            if t not in tmap38:
                assert next38 < 256, next38
                tmap38[t] = next38
                pal38[next38] = t[0]
                pal38[256 + next38] = t[1]
                pal38[512 + next38] = t[2]
                next38 += 1
                added38 += 1
            nid = tmap38[t]
            if pix38[(160 + r) * 80 + tx] != nid:
                pix38[(160 + r) * 80 + tx] = nid
                patched38 += 1
    raw38[512:1280] = pal38
    raw38[1280:1280 + 18560] = pix38
    (OUT / 'scene-38.bin').write_bytes(bytes(raw38))
    info38 = dict(
        scene=38,
        name='ending-final-record',
        bytes=len(raw38),
        triples_before=next38 - added38,
        triples_added=added38,
        triples_total=next38,
        patched_cells=patched38,
        sha256=hashlib.sha256(raw38).hexdigest(),
    )
    (OUT / 'scene-38.json').write_text(json.dumps(info38, indent=2) + '\n')
    print(f'Scene 38 (ending-final-record): {len(raw38)} B, triples {next38-added38}->{next38}/256, patched_cells={patched38}')

    # Render simulated 14-00 14KO preview for visual verification
    rgb38 = bytearray(240 * 232 * 3)
    sim_pix = bytearray(pix38)
    vals = [14, 0, 14]
    for i in range(6):
        d = (vals[i // 2] % 10) if (i & 1) else ((vals[i // 2] // 10) % 10)
        to = 160 * 80 + 25 + (i // 2) * 9 + (i & 1) * 3
        for r in range(8):
            sim_pix[to + r * 80:to + r * 80 + 3] = raw38[16 + d * 24 + r * 3:16 + d * 24 + r * 3 + 3]
    for y in range(232):
        for tx in range(80):
            v = sim_pix[y * 80 + tx]
            for ch in range(3):
                col = raw38[512 + ch * 256 + v]
                o = (y * 240 + tx * 3 + ch) * 3
                rgb38[o:o + 3] = bytes(((col & 7) * 255 // 7, ((col >> 3) & 7) * 255 // 7, (col >> 6) * 85))
    Image.frombytes('RGB', (240, 232), bytes(rgb38)).save(
        Path('/home/datastream/.gemini/antigravity/brain/c5d723e9-3502-425c-9709-7b8383e163b0/scratch/fixed_ending_38_14_00_14ko.png')
    )


if __name__ == '__main__':
    main()
