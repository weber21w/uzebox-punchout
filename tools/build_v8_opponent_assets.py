#!/usr/bin/env python3
"""Build v8 opponent fight & entrance-movie assets with missing attacks and high/low guard.

Starts read-only from default/PUNCHOUT.UZE and assets/punchout.nes, writing all
outputs into build/v8-assets/ without modifying any frozen directory.
For each updated fighter:
  1. Appends missing in-combat extended-fist / attack poses (preserving every
     existing pose index 0..old_poses-1 unchanged so crowd seed keys remain exact).
  2. Restores both LOW-GUARD (base a1=10 -> even selectors 192/194/196) and
     HIGH-GUARD (base a1=8 -> odd selectors 193/195/197) idle bounce overlays.
  3. Rebuilds lossless PCR1 crowd profiles, 128 KiB PFT3 resident fight image,
     crowd seeds + recovery_initializer, and all 3 entrance movies (r1, r2, r3)
     with continue_music and exact pixel/storage verification.
"""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

import numpy as np
from build_crowd_assets import (
    BANDS,
    PROFILE_BYTES,
    announcement_palette_cells,
    descriptors as decode_descriptors,
    perfect_lookup,
)
from build_sd_gallery import compose
from build_triplet_atlas import ABI, overlap_pack
from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import (
    call_dispatch_routine,
    le16,
    make_memory,
    read_headers,
)
from fight_sprite_palette import fight_sprite_palette
from pose_codec import pack as pack_rle
from probe_128k_handoff_prep import pose_pixels
from probe_128k_handoff_stream import table_ranges
from probe_128k_live_crowd import expected as crowd_expected
from probe_128k_round_buffers import ROOT, original_frames as return_original_frames, resource
from build_v8_entrance_frames import apply_hud_fix
from prototype_128k_fight import unpack_padded
from prototype_128k_roster_atlas import CAPACITY, Layout
from repair_campaign_assets import recovery_initializer
from resident_lz import unpack
from roster_triplet_codec import build as encode_rows
from triplet_crowd_codec import indexed_lut, inverse_lut
from triplet_first_movie import original_frames as first_original_frames
from triplet_movie_dynamic import build as build_dynamic_movie

OUT = ROOT / 'build/v8-assets'
EXTRA = 31232

# Missing in-combat selectors proven by static BFS & live NES execution:
# Note: M11 Mr. Sandman (41 poses, height=140) already uses 48,422 / 50,176 B of Bank-1
# row_pool (96.5% full); adding a1=26 & a1=62 (94 new rows each) overflows Bank-1 row_pool
# (51,798 B > 50,176 B), and even a single pose leaves <329 B contiguous for crowd seeds.
# M11 therefore gets full dual LOW/HIGH guard (0 new row_pool bytes, all Dreamland Express
# uppercut poses 68/70/72/74 already present).
MISSING_COMBAT = {
    0: [26],              # Glass Joe: code 21 extended hook/uppercut fist
    1: [26, 20, 200],     # Von Kaiser: code 23 extended uppercut + code 31
    3: [26, 64],          # Don Flamenco 1: code 21 hook + code 23 uppercut
    7: [26],              # Piston Honda 2: code 21 extended uppercut
    8: [62, 72, 208],     # Soda Popinski: code 21 hook + code 23 uppercut + code 22 jab
    10: [26, 64],         # Don Flamenco 2: code 21 hook + code 23 uppercut
    12: [80, 88, 90],     # Super Macho Man: code 24 uppercut + code 25/26 Super Spin Punch
}

# Fighters whose existing 192/194/196 in default/PUNCHOUT.UZE are HIGH guard (base=8) vs LOW (base=10):
CUR_192_IS_HIGH = {0, 1, 3, 5, 6, 9, 10, 11}
CUR_192_IS_LOW = {2, 7, 8, 12, 13}


# Fighters where brief mid-swing passing poses are swapped in-place for held follow-throughs
# (old_sel, hold_telegraph_sel, new_sel). On M11 Mr. Sandman (height=140, 41 baseline poses),
# a1=24 and a1=60 are used exclusively in code 21 & code 28; holding the #5 crouch windup
# (a1=22 / a1=64) until contact preserves telegraph timing while fitting both held follow-through
# poses (a1=26 / a1=62) plus full dual LOW/HIGH guard inside Bank-1's 50,176 B row_pool.
SWAP_COMBAT = {
    11: [(24, 22, 26), (60, 64, 62)],
}

# On M11 Mr. Sandman, selectors 34 (code 17) and 30 (code 18) are 2-frame (33 ms)
# head-counter-stun recoil poses (~4.6 KiB combined in Bank-1 row_pool); remapping
# them to normal head-hit poses 36/32 (matching codes 19/20 which already reuse 66/28)
# unlocks both of Sandman's crouching laugh victory poses [58, 204] while preserving
# all 5 static crowd seeds and po_missed=0.
SWAP_VICTORY = {
    11: [(34, 36, 58), (30, 32, 204)],
}

# Authentic NES opponent victory animation poses (code 0x41, $BB=255) for all 14 fighters.
VICTORY_POSES = {
    0: [58],
    1: [58, 60],
    2: [58, 60],
    3: [58],
    4: [32, 34],
    5: [58, 64, 74, 76],
    6: [58, 204],
    7: [58, 60],
    8: [58, 204],
    9: [58, 204],
    10: [58],
    11: [58, 204],
    12: [58, 204],
    13: [58, 60, 204],
}

# Verified unreached legacy pose slots reclaimed so M05 & M13 fit <= 48 poses cleanly:
# M05 Great Tiger: pose 38 (a1=66) is never reached in any script -> reclaimed for a1=203!
# M13 Mike Tyson:  pose 36 (a1=128) is never reached in any script -> reclaimed for a1=58!
RECLAIM_UNUSED_SEL = {
    5: 66,
    13: 128,
}


def overlap_pack_while(records):
    """Lossless greedy overlap packer with full chain-extension (shrinking pose_descriptors)."""
    records = tuple(dict.fromkeys(records))
    chains = {i: (r, {i: 0}) for i, r in enumerate(records)}
    for overlap in range(21, 0, -1):
        changed = True
        while changed:
            changed = False
            heads = {}
            for i, (raw, _) in chains.items():
                heads.setdefault(raw[:overlap], []).append(i)
            for i in list(chains):
                if i not in chains:
                    continue
                while True:
                    raw, offsets = chains[i]
                    j = next((k for k in heads.get(raw[-overlap:], ()) if k in chains and k != i), None)
                    if j is None:
                        break
                    other, indices = chains.pop(j)
                    shift = len(raw) - overlap
                    offsets.update({k: at + shift for k, at in indices.items()})
                    chains[i] = (raw + other[overlap:], offsets)
                    changed = True
    pool = bytearray()
    locations = {}
    for raw, offsets in chains.values():
        locations.update({records[i]: len(pool) + at for i, at in offsets.items()})
        pool += raw
    assert all(pool[at:at + 22] == record for record, at in locations.items())
    return bytes(pool), locations


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_combat_pose_image(rom, header, gallery_profile, target_sel):
    """Extract a missing combat selector in its authentic NES script context."""
    anchor = gallery_profile['anchor_bounds']
    for code in list(range(16, 32)) + [1, 2, 64, 65]:
        for outcome in (3, 2, 1):
            mem = make_memory(rom.prg, header)
            mem[0xA0] = 128
            mem[0xA1] = 0
            call_dispatch_routine(mem, 0xC890)
            tbl = le16(mem, 0x8002 + header.matchup) if code < 64 else le16(mem, 0x8004 + header.matchup)
            ptr = le16(mem, tbl + (code & 63) * 2)
            if not 0x8000 <= ptr < 0xA000:
                continue
            mem[0x90] = code
            mem[0x94] = ptr & 255
            mem[0x95] = ptr >> 8
            mem[0xB0] = 135
            mem[0xB1] = 182
            mem[0x581] = 12
            mem[0x91] = 128
            mem[0x92] = 1
            for step in range(250):
                if mem[0x98] & 128:
                    mem[0x98] = outcome
                try:
                    call_dispatch_routine(mem, 0xC550, 30000)
                    if mem[0xA0]:
                        call_dispatch_routine(mem, 0xC890, 300000)
                except Exception:
                    break
                if mem[0xA1] == target_sel:
                    im, bounds = compose(rom, mem, anchor, y_wrap_bias=192)
                    if any(im.tobytes()):
                        return im, bounds, dict(code=code, step=step, outcome=outcome)
                if mem[0x90] & 128:
                    break
    raise RuntimeError(f'Could not extract selector {target_sel} for {header.opponent}')


def extract_guard_overlay_image(rom, header, gallery_profile, base_a1, ov_a1):
    """Extract an idle-bounce overlay (192/194/196) on top of base_a1 (8=HIGH or 10=LOW)."""
    anchor = gallery_profile['anchor_bounds']
    mem = make_memory(rom.prg, header)
    mem[0xA0] = 128
    mem[0xA1] = base_a1
    mem[0xB0] = 135
    mem[0xB1] = 182
    call_dispatch_routine(mem, 0xC890)
    mem[0xA0] = 128
    mem[0xA1] = ov_a1
    call_dispatch_routine(mem, 0xC890)
    im, bounds = compose(rom, mem, anchor, y_wrap_bias=192)
    assert any(im.tobytes()), (header.opponent, base_a1, ov_a1)
    return im, bounds


def extract_victory_pose_image(rom, header, gallery_profile, target_sel):
    """Extract an authentic opponent victory pose (full or overlay) from live code 0x41 ($BB=255)."""
    anchor = gallery_profile['anchor_bounds']
    mem = make_memory(rom.prg, header)
    mem[0xA0] = 128
    mem[0xA1] = 0
    call_dispatch_routine(mem, 0xC890)
    tbl = le16(mem, 0x8004 + header.matchup)
    ptr = le16(mem, tbl + 2)  # code 0x41 = 64 + 1
    mem[0x90] = 0x41
    mem[0x94] = ptr & 255
    mem[0x95] = ptr >> 8
    mem[0xB0] = 135
    mem[0xB1] = 182
    mem[0x91] = 128
    mem[0x92] = 1
    mem[0xBB] = 128
    for _ in range(180):
        call_dispatch_routine(mem, 0xC550, 30000)
        if mem[0xA0]:
            call_dispatch_routine(mem, 0xC890, 300000)
        if mem[0xBB] == 0:
            break
    mem[0xBB] = 255
    for step in range(300):
        call_dispatch_routine(mem, 0xC550, 30000)
        if mem[0xA0]:
            call_dispatch_routine(mem, 0xC890, 300000)
        if mem[0xA1] == target_sel:
            im, bounds = compose(rom, mem, anchor, y_wrap_bias=192)
            if any(im.tobytes()):
                return im, bounds, dict(code=0x41, step=step)
    raise RuntimeError(f'Could not extract victory selector {target_sel} for {header.opponent}')


def rasterize_pose_to_pfa4(im, match, orig_fight, gallery_profile, pal_rgb332):
    """Convert 168x216 gallery image to height*(32B nibble rows) + height origins matching orig_fight."""
    height = orig_fight[12]
    ymin = orig_fight[13]
    xmin, xmax = struct.unpack_from('<bb', orig_fight, 16)
    palette = orig_fight[48:54]
    blue = palette[0]
    color_count = 1
    while color_count < 12 and orig_fight[48 + color_count] != 0:
        color_count += 1
    # Exact palette colors stored in orig_fight[48:60] (up to 12; indices 0..11, 0=blue).
    # Note: 0x00 (black) CAN be a valid non-blue color in orig_fight[48:54]!
    # Find the highest non-zero color slot or check exact palette used by existing poses:
    used_indices = {0}
    poses_cur = struct.unpack_from('<H', orig_fight, 10)[0]
    for p in range(poses_cur):
        body = pose_pixels(orig_fight, p)
        for b in body[:height * 32]:
            used_indices.add(b >> 4)
            used_indices.add(b & 15)
    ncolors = max(used_indices) + 1
    pal_bytes = list(orig_fight[48:48 + ncolors])

    def rgb(v):
        return ((v & 7) * 255 // 7, ((v >> 3) & 7) * 255 // 7, (v >> 6) * 85)

    color_to_idx = {blue: 0}
    for idx in range(1, ncolors):
        color_to_idx.setdefault(pal_bytes[idx], idx)

    def map_color(v):
        if v == blue:
            return 0
        if v in color_to_idx:
            return color_to_idx[v]
        # Nearest non-blue palette color (identical to build_playable_assets.py)
        best = min(
            range(1, ncolors),
            key=lambda idx: sum((a - b) ** 2 for a, b in zip(rgb(pal_bytes[idx]), rgb(v))),
        )
        return best

    anchor = gallery_profile['anchor_bounds']
    neutral = next(m['bounds'] for m in gallery_profile['poses'] if m['selector'] == 0)
    neutral_center = (neutral[0] + neutral[2] - 1) // 2 + (168 - (anchor[2] - anchor[0])) // 2 - anchor[0] + 4
    center_shift = 92 - neutral_center

    # Keep origins inside the fighter's existing xmin/xmax safe clamp range!
    min_allowed_origin = max(32, 32 - xmin)
    max_allowed_origin = min(127, 120 - xmax)

    packed_rows = bytearray()
    origins = bytearray()
    pxs = im.tobytes()
    for y in range(ymin, ymin + height):
        if 0 <= y < im.height:
            vals = pxs[y * 168:(y + 1) * 168]
            used = [x + 4 for x, v in enumerate(vals) if v]
        else:
            vals = b''
            used = []
        if not used:
            packed_rows.extend(bytes(32))
            origins.append(max(min_allowed_origin, min(max_allowed_origin, 64 + center_shift)))
            continue
        x = min(used)
        width = max(used) - x + 1
        assert width <= 64, (match, y, width)
        raw_idx = [
            map_color(pal_rgb332[vals[px - 4]]) if 4 <= px < 172 and vals[px - 4] else 0
            for px in range(x, x + 64)
        ]
        x_shifted = x + center_shift
        used_local = [j for j, v in enumerate(raw_idx) if v != 0]
        if not used_local:
            packed_rows.extend(bytes(32))
            origins.append(max(min_allowed_origin, min(max_allowed_origin, 64 + center_shift)))
            continue
        first, last = min(used_local), max(used_local) + 1
        left = (64 - (last - first)) // 2
        origin = max(min_allowed_origin, min(max_allowed_origin, x_shifted + first - left))
        left = x_shifted + first - origin
        # Clamp origin if centering pushed past [0..64]
        if left < 0:
            origin += left
            left = 0
        elif left + (last - first) > 64:
            shift = left + (last - first) - 64
            origin += shift
            left -= shift
        assert 0 <= left and left + (last - first) <= 64, (match, y, origin, left, first, last)
        assert 32 <= origin < 128, (match, y, origin)
        aligned = [0] * left + raw_idx[first:last] + [0] * (64 - left - (last - first))
        for k in range(0, 64, 2):
            packed_rows.append((aligned[k] << 4) | aligned[k + 1])
        origins.append(origin)
    return bytes(packed_rows) + bytes(origins)


def rebuild_pfa4(orig_fight, all_pose_bodies, sel_tbl):
    """Rebuild PFA4 fight resource with appended poses while preserving vm_tables, ring, common."""
    height = orig_fight[12]
    poses = len(all_pose_bodies)
    assert poses <= 48, f'Too many poses: {poses} > 48'
    w = 64

    # Collect unique 32-byte nibble rows (blank row first) + descriptors
    blank = bytes(32)
    rows = [blank]
    seen = {blank: 0}
    desc = []
    for body in all_pose_bodies:
        origins = body[height * 32:]
        for y in range(height):
            r = body[y * 32:(y + 1) * 32]
            if r not in seen:
                seen[r] = len(rows)
                rows.append(r)
            desc.append((seen[r], origins[y]))

    # Byte-aligned overlap pack (exact match to build_playable_assets.py)
    chains = {j: (row, {j: 0}) for j, row in enumerate(rows)}
    for overlap in range(31, 0, -1):
        heads = {}
        for j, (raw, _) in chains.items():
            heads.setdefault(raw[:overlap], []).append(j)
        for j in list(chains):
            if j not in chains:
                continue
            raw, offsets = chains[j]
            k = next((k for k in heads.get(raw[-overlap:], []) if k in chains and k != j and k != 0), None)
            if k is not None:
                other, indices = chains.pop(k)
                shift = len(raw) - overlap
                offsets.update({n: at + shift for n, at in indices.items()})
                chains[j] = (raw + other[overlap:], offsets)
    chains = {0: chains[0], **{k: v for k, v in chains.items() if k}}

    out = bytearray(orig_fight[:512])
    out[64:320] = bytes(sel_tbl)
    # Recompute xmin/xmax safe bounds (never wider than original!)
    orig_xmin, orig_xmax = struct.unpack_from('<bb', orig_fight, 16)
    new_xmin = max(orig_xmin, 32 - min(x for _, x in desc))
    new_xmax = min(orig_xmax, 120 - max(x for _, x in desc))
    assert new_xmin == orig_xmin and new_xmax == orig_xmax, (
        f'x clamp shrunk: ({orig_xmin},{orig_xmax}) -> ({new_xmin},{new_xmax})'
    )

    addresses = {}
    for raw, offsets in chains.values():
        addresses.update({n: 32768 + len(out) + at for n, at in offsets.items()})
        out += raw
    struct.pack_into('<H', out, 10, poses)
    struct.pack_into('<I', out, 24, addresses[0])
    descbase = len(out)
    struct.pack_into('<I', out, 32, 32768 + descbase)
    for pose in range(poses):
        raw = bytearray()
        for n, x in desc[pose * height:(pose + 1) * height]:
            assert x < 128
            at = addresses[n]
            raw += bytes((at & 255, (at >> 8) & 255, x | ((at >> 16) << 7)))
        planes = [raw[ch::3] for ch in range(3)]
        packed = b''.join(
            pack_rle(bytes((v - (plane[i - 1] if i else 0)) & 255 for i, v in enumerate(plane)))
            for plane in planes
        )
        assert len(packed) <= 448, (pose, len(packed))
        struct.pack_into('<HH', out, 320 + pose * 4, len(out) - descbase, len(packed))
        out += packed

    # Relocate vm_tables, ring, and common verbatim from orig_fight
    first_table = min(at for _, _, at in table_ranges(orig_fight)) // 8 * 8
    ring_at = struct.unpack_from('<I', orig_fight, 40)[0] - 32768
    common_at = struct.unpack_from('<I', orig_fight, 44)[0] - 32768
    vm_dir_orig = struct.unpack_from('<I', orig_fight, 28)[0] - 32768

    out += bytes((-len(out)) % 256)
    vm_new = len(out)
    vm_bytes = bytearray(orig_fight[first_table:ring_at])
    delta_vm = vm_new - first_table
    assert delta_vm % 8 == 0
    vm_dir_in_vm = vm_dir_orig - first_table
    for i in range(0, len(vm_bytes) - vm_dir_in_vm, 6):
        lo, hi, page = struct.unpack_from('<HHH', vm_bytes, vm_dir_in_vm + i)
        if not hi:
            break
        new_phys = page * 8 + delta_vm
        assert new_phys % 8 == 0
        struct.pack_into('<H', vm_bytes, vm_dir_in_vm + i + 4, new_phys // 8)
    out += vm_bytes
    struct.pack_into('<I', out, 28, 32768 + vm_new + vm_dir_in_vm)

    ring_new = len(out)
    out += orig_fight[ring_at:common_at]
    struct.pack_into('<I', out, 40, 32768 + ring_new)

    common_new = len(out)
    out += orig_fight[common_at:]
    struct.pack_into('<I', out, 44, 32768 + common_new)
    struct.pack_into('<I', out, 4, len(out))

    # Self-verify every pose round-trips byte-identically!
    pf = bytes(out)
    for p, expected_body in enumerate(all_pose_bodies):
        assert pose_pixels(pf, p) == expected_body, f'PFA4 round-trip mismatch at pose {p}'
    return pf


# Authentic NES per-fighter HUD & crowd RGB332 palette mapping (Minor/Major/World/Dream).
# Preserves every base-5 PO_RingGlyph triplet index 0..107 in flash (0 B flash cost!).
FLOOR_COLORS = (216, 216, 216, 40, 40, 40, 40, 160, 160, 160, 160, 160, 160, 186)
PANEL_COLORS = (119, 119, 119, 237, 237, 237, 237, 189, 189, 189, 189, 189, 189, 245)
CROWD_SKINS = (95, 103, 95, 103, 95, 103, 95, 95, 103, 95, 103, 95, 103, 103)


def rebuild_crowd(pf: bytes, match: int) -> bytes:
    """Rebuild PCR1 crowd asset from updated PFA4 with authentic per-fighter NES HUD & crowd colors."""
    P = ROOT / 'default/playable'
    rep = json.loads((P / 'ring-spi-report.json').read_text())
    orig_lookup = [bytes(t) for t in rep['lookup']]
    cmap = {216: FLOOR_COLORS[match], 119: PANEL_COLORS[match], 95: CROWD_SKINS[match]}
    lookup = [bytes(cmap.get(c, c) for c in t) for t in orig_lookup]
    raw_ring = (P / f'ring-spi-{match:02}.bin').read_bytes()
    hud_color_set = set(rep['hud_colors'])
    hud_codes = {i for i, t in enumerate(orig_lookup) if set(t) <= hud_color_set}
    used_hud = set(raw_ring[20 * 80:36 * 80])
    used_crd = set(raw_ring[48 * 80:80 * 80])
    fixed = hud_codes | used_hud | used_crd
    announcement = announcement_palette_cells()
    assert not (fixed & set(announcement.keys())), (match, fixed & set(announcement.keys()))
    reserved_codes = fixed | announcement.keys()
    # Map clean crowd triplets back to their exact native ring[48..79] codes first, then HUD codes.
    native = {}
    for i in sorted(used_crd):
        native[lookup[i]] = i
    for i in sorted(fixed):
        native.setdefault(lookup[i], i)
    clean = b''.join(lookup[v] for v in raw_ring[48 * 80:80 * 80])
    colors = list(pf[48:54])
    ids = {}
    for i, c in enumerate(colors):
        ids.setdefault(c, i)
    for c in sorted(set(clean) - set(ids)):
        ids[c] = len(colors)
        colors.append(c)
    assert len(colors) <= 16
    background = np.array([ids[c] for c in clean], dtype=np.uint16).reshape(32, 240)
    rgb = lambda k: bytes((colors[k >> 8], colors[(k >> 4) & 15], colors[k & 15]))

    height = pf[12]
    poses = struct.unpack_from('<H', pf, 10)[0]
    descriptor_base = struct.unpack_from('<I', pf, 32)[0] - 32768
    xmin, xmax = struct.unpack_from('<bb', pf, 16)
    xs = np.arange(xmin, xmax + 1, dtype=np.int16)

    groups = [set()]
    new_groups = [set()]
    reserved = [set(reserved_codes)]
    profile_map = bytearray(poses * BANDS)
    pose_bounds = bytearray(poses * 2)
    row_cache = {}
    requirements = []
    fixed_triples = {bytes(lookup[i]) for i in fixed}

    def assign_guard(triples):
        remaining = set(triples)
        assigned = {}
        for code, color in sorted(announcement.items()):
            matches = sorted(t for t in remaining if t[2] == color)
            if matches:
                assigned[matches[0]] = code
                remaining.remove(matches[0])
        return assigned, remaining

    def unguarded(triples):
        return len(assign_guard(triples)[1])

    def row_keys(address, row_x, y):
        key = (address, row_x, y)
        if key in row_cache:
            return row_cache[key]
        packed = pf[address - 32768:address - 32768 + 32]
        sprite = np.array([v for b in packed for v in (b >> 4, b & 15)], dtype=np.uint16)
        if not np.any(sprite):
            row_cache[key] = set()
            return row_cache[key]
        frame = np.tile(background[y - 48], (len(xs), 1))
        positions = xs[:, None] + row_x + np.arange(64, dtype=np.int16)[None, :]
        mask = (sprite[None, :] != 0) & (positions >= 0) & (positions < 240)
        rr, cc = np.nonzero(mask)
        frame[rr, positions[rr, cc]] = sprite[cc]
        keys = (frame[:, 0::3] << 8) | (frame[:, 1::3] << 4) | frame[:, 2::3]
        result = set(map(int, np.unique(keys)))
        row_cache[key] = result
        return result

    for pose in range(poses):
        offset, count = struct.unpack_from('<HH', pf, 320 + pose * 4)
        rows = decode_descriptors(pf[descriptor_base + offset:descriptor_base + offset + count], height)
        rows = [(lo + 256 * hi + ((flags >> 7) << 16), (flags & 127) + 24) for lo, hi, flags in rows]
        opaque = [y for y, (address, _) in enumerate(rows) if any(pf[address - 32768:address - 32768 + 32])]
        pose_bounds[pose * 2:pose * 2 + 2] = bytes((min(opaque), max(opaque) + 1)) if opaque else bytes(2)
        for band in range(BANDS):
            keys = set()
            for top in range(max(48 - height + 1, band * 8 - 128), min(80, band * 8 - 120)):
                for y in range(max(48, top), min(80, top + height)):
                    address, row_x = rows[y - top]
                    keys |= row_keys(address, row_x, y)
            triples = {rgb(k) for k in keys}
            extra = triples - fixed_triples
            assert unguarded(extra) + len(reserved_codes) <= 192, (match, pose, band)
            requirements.append((pose * BANDS + band, keys, extra))

    for position, keys, extra in sorted(requirements, key=lambda item: (-unguarded(item[2]), item[0])):
        options = [
            (len(extra - new_groups[i]), i)
            for i in range(len(groups))
            if unguarded(extra | new_groups[i]) + len(reserved_codes) <= 192
        ]
        if options:
            _, index = min(options)
        else:
            index = len(groups)
            groups.append(set())
            new_groups.append(set())
            reserved.append(set(reserved_codes))
        groups[index] |= keys
        new_groups[index] |= extra
        profile_map[position] = index

    profiles = bytearray()
    for keys, extra, occupied in zip(groups, new_groups, reserved):
        protected, extra = assign_guard(extra)
        extra = sorted(extra)
        free = sorted(set(range(192)) - occupied)
        indices = dict(native)
        indices.update(protected)
        indices.update(zip(extra, free))
        entries = {k: indices[rgb(k)] for k in keys}
        encoded = perfect_lookup(entries)
        palette = lookup + [bytes(3)] * (192 - len(lookup))
        for code, color in announcement.items():
            palette[code] = bytes((0, 0, color))
        for value, code in protected.items():
            palette[code] = value
        for value, code in zip(extra, free):
            palette[code] = value
        encoded += bytes(palette[i][col] for col in range(3) for i in range(192))
        assert len(encoded) == PROFILE_BYTES
        profiles += encoded

    output = bytearray(512)
    output[:4] = b'PCR1'
    output[8:12] = bytes((poses, height, len(groups), len(colors)))
    output[16:16 + len(colors)] = bytes(colors)
    output[64:64 + len(pose_bounds)] = pose_bounds
    output += profile_map
    indices_flat = background.reshape(-1).astype(np.uint8)
    output += bytes((int(indices_flat[i]) << 4) | int(indices_flat[i + 1]) for i in range(0, len(indices_flat), 2))
    output += profiles
    initializer = ROOT / f'build/match-initializers/init-{match:02}.bin'
    if initializer.exists():
        struct.pack_into('<H', output, 32, len(output))
        output += initializer.read_bytes()
    struct.pack_into('<I', output, 36, len(output))
    output += bytes((-len(output)) % 512)
    struct.pack_into('<I', output, 4, len(output))
    return bytes(output)


def rebuild_triplet_atlas(pf: bytes, cw: bytes, match: int):
    """Rebuild 128 KiB PFT3 fight image from updated PFA4 + PCR1 (exact match to build_triplet_atlas.py)."""
    poses, height = struct.unpack_from('<HB', pf, 10)
    pixels = [pose_pixels(pf, p) for p in range(poses)]
    rows = []
    origins = []
    for body in pixels:
        rows.extend(bytes(pf[48 + v] for x in body[y * 32:y * 32 + 32] for v in (x >> 4, x & 15)) for y in range(height))
        origins.extend(body[height * 32:])
    common_at = struct.unpack_from('<I', pf, 44)[0] - 32768
    common = unpack_padded(pf[common_at:], pf[20] * 256)
    # Shift Mario + T.K.O./K.O. strip +1 px right inside the 64px strip (using blank col 63)
    # and set origin=127 (x0=143, rightmost pixel 206 <= 207 hardware clear ceiling) so Mario
    # shifts 8 px less far left from his counting position (100% original NES pixel art).
    for y in range(96):
        raw_row = [pf[48 + v] for x in common[19024 + y * 32:19056 + y * 32] for v in (x >> 4, x & 15)]
        assert raw_row[63] == pf[48], (match, y, raw_row[63])
        rows.append(bytes([pf[48]] + raw_row[:63]))
    for y in range(96, 104):
        rows.append(bytes(pf[48 + v] for x in common[19024 + y * 32:19056 + y * 32] for v in (x >> 4, x & 15)))
    # Center "GET UP!" (54px active text in 64px strip): raw_x=69 -> scr_x=93..146 (center 119.5 of 240px).
    origins.extend([127] * 96 + [69] * 8)

    encoded, tables, codec = encode_rows(pf, cw, rows, align_blue=True)
    crowd_lut, _ = indexed_lut(pf, b''.join(tables))
    inverse, shift = inverse_lut(pf)
    pool, locations = overlap_pack_while(record for _, record in encoded.values())
    ring_at = struct.unpack_from('<I', pf, 40)[0] - 32768
    size, blocks = struct.unpack_from('<HH', pf, ring_at)
    ring = bytearray(unpack(pf[ring_at + 4:ring_at + size], blocks * 256))
    # Extend left stamina-panel vertical black border (x=72, tx=24) through rows 12, 13, 15
    # (triplet 79 = (0, panel, panel)) so it mirrors the right vertical border (x=192, tx=64).
    for y in (12, 13, 15):
        assert ring[y * 80 + 24] in (79, 115), (match, y, ring[y * 80 + 24])
        ring[y * 80 + 24] = 79
    # Populate unused HUD glyph slots 45 (solid panel bg) & 46 (panel colon ':') in
    # the 48-byte zero padding at 7120..7167 so end-of-round 3:00 blinks cleanly.
    ring[7120:7136] = bytes([0x55] * 16)
    ring[7136:7152] = bytes([
        0x55, 0x55, 0x55, 0x55, 0x5A, 0x55, 0x5A, 0x55,
        0x55, 0x55, 0x5A, 0x55, 0x5A, 0x55, 0x55, 0x55,
    ])
    ring = bytes(ring)
    crowd = bytearray(cw[:struct.unpack_from('<I', cw, 36)[0]])
    crowd[256:512] = bytes(256)
    struct.pack_into('<I', crowd, 4, len(crowd))
    first_table = min(at for _, _, at in table_ranges(pf)) // 256 * 256
    vm = bytearray(pf[first_table:ring_at])

    layout = Layout()
    layout.place('common', common, address=0)
    layout.place('ring', ring, address=ABI['RING'])
    layout.place('crowd_front', size=2624, address=ABI['CROWD_FRONT'])
    layout.place('crowd_back', size=2624, address=ABI['CROWD_BACK'])
    layout.place('scanline_commands_front', size=1024, address=ABI['COMMAND_FRONT'])
    layout.place('scanline_commands_back', size=1024, address=ABI['COMMAND_BACK'])
    layout.place('header', size=512, address=ABI['HEADER'])
    font_at = layout.place('font_commands_and_layout', size=512, address=ABI['EXTRA'])
    table_at = layout.place('body_rgb_tables', b''.join(tables), address=ABI['RGB'])
    cache_at = layout.place('pose_command_cache', size=448, address=ABI['POSE_CACHE'])
    layout.place('crowd_index_lut', crowd_lut, address=ABI['INDEX_LUT'])
    layout.place('crowd_cache', size=8192, address=ABI['CROWD_CACHE'])
    crowd_at = layout.place('crowd_native', crowd, address=ABI['CROWD_NATIVE'])
    pool_at = layout.place('row_pool', pool, align=16)
    assert pool_at == ABI['ROW_POOL']

    commands = bytearray()
    for row, origin in zip(rows, origins):
        phase, record = encoded[row]
        address = pool_at + locations[record]
        assert address // 65536 == (address + 21) // 65536
        assert 0 <= origin - phase < 128
        commands.extend(struct.pack('<HB', address & 65535, (origin - phase) | (address >> 16) * 128))

    descriptors = bytearray()
    directory = bytearray()
    for pose in range(poses):
        pose_rows = commands[pose * height * 3:(pose + 1) * height * 3]
        planes = [pose_rows[k::3] for k in range(3)]
        coded = b''.join(
            pack_rle(bytes((v - (plane[i - 1] if i else 0)) & 255 for i, v in enumerate(plane)))
            for plane in planes
        )
        assert len(coded) <= 448
        directory.extend(struct.pack('<HH', len(descriptors), len(coded)))
        descriptors.extend(coded)

    pose_at = layout.place('pose_descriptors', descriptors, align=16)
    extra = bytearray(512)
    extra[:104 * 3] = commands[poses * height * 3:]
    layout.image[font_at:font_at + 512] = extra
    vm_at = layout.place('vm_tables', vm, align=256)
    vm_directory = struct.unpack_from('<I', pf, 28)[0] - 32768
    for i in range(0, len(pf), 6):
        lo, hi, page = struct.unpack_from('<HHH', pf, vm_directory + i)
        if not hi:
            break
        physical = page * 8 - 32768 - first_table + vm_at
        assert not physical % 8
        struct.pack_into('<H', vm, vm_directory + i - first_table + 4, physical // 8)
    layout.image[vm_at:vm_at + len(vm)] = vm

    header = bytearray(pf[:512])
    header[:4] = b'PFT3'
    struct.pack_into('<I', header, 4, CAPACITY)
    struct.pack_into('<I', header, 24, pool_at + locations[encoded[bytes([pf[48]]) * 64][1]])
    struct.pack_into('<I', header, 28, vm_at + vm_directory - first_table)
    struct.pack_into('<I', header, 32, pose_at)
    struct.pack_into('<I', header, 36, font_at)
    struct.pack_into('<I', header, 40, 65536)
    struct.pack_into('<I', header, 44, 0)
    header[320:320 + len(directory)] = directory

    struct.pack_into('<IIB', layout.image, font_at + 312, crowd_at, table_at, codec['mutable_start'])
    struct.pack_into('<I', layout.image, font_at + 321, cache_at)
    struct.pack_into('<I', layout.image, font_at + 325, ABI['INDEX_LUT'])
    layout.image[font_at + 329:font_at + 393] = inverse
    layout.image[font_at + 393] = shift
    layout.image[32768:33280] = header

    # Lossless round-trip verification of every pose descriptor and relocated VM table
    for pose in range(poses):
        offset, n = struct.unpack_from('<HH', layout.image, 32768 + 320 + pose * 4)
        restored = decode_descriptors(layout.image[pose_at + offset:pose_at + offset + n], height)
        assert bytes(v for row in restored for v in row) == commands[pose * height * 3:(pose + 1) * height * 3]
    for lo, hi, at in table_ranges(pf):
        relocated = vm_at + at - first_table
        assert layout.image[relocated:relocated + hi - lo] == pf[at:at + hi - lo]

    used = sum(r['bytes'] for r in layout.regions)
    meta = dict(
        match=match,
        poses=poses,
        height=height,
        used_bytes=used,
        free_bytes=CAPACITY - used,
        capacity=CAPACITY,
        regions=layout.regions,
    )
    return bytes(layout.image), meta


def make_seed_packet(pf: bytes, cw: bytes, match: int, pose: int, top: int, x: int, ring: bytes):
    rendered, profile = crowd_expected(pf, cw, ring, pose, top, x, 0)
    sprite = pose_pixels(pf, pose)
    height = pf[12]
    bounds = bytearray(64)
    payload = bytearray()
    replayed = bytearray(ring[3840:6400])
    for row in range(32):
        sy = row + 48 - top
        left = count = 0
        if 0 <= sy < height:
            packed = sprite[sy * 32:sy * 32 + 32]
            begin = 0
            end = 32
            while begin < end and not packed[begin]:
                begin += 1
            while end > begin and not packed[end - 1]:
                end -= 1
            if end > begin:
                sx = sprite[height * 32 + sy] + 24 + x + begin * 2
                assert 0 <= sx < 240
                left = sx // 3
                right = min(sx + (end - begin) * 2, 240)
                count = (right + 2) // 3 - left
        assert 0 <= left <= 80 and 0 <= count <= 23 and left + count <= 80
        bounds[row * 2:row * 2 + 2] = bytes((left, count))
        data = rendered[row * 80 + left:row * 80 + left + count]
        payload += data
        replayed[row * 80 + left:row * 80 + left + count] = data
    assert replayed == rendered, (match, pose, top, x)
    head = bytes((165, pose, x & 255, top & 255, (top >> 8) & 255, profile, 0, 128))
    packet = head + bounds + payload
    assert len(packet) <= 1024
    return packet, dict(pose=pose, top=top, x=x, profile=profile, bytes=len(packet))


def apply_crowd_seeds(image_bytes: bytes, meta: dict, pf: bytes, cw: bytes, match: int, seed_keys: list):
    image = bytearray(image_bytes)
    regions = meta['regions'][:]
    packets = [make_seed_packet(pf, cw, match, pose, top, x, image[65536:72704]) for pose, top, x in seed_keys]
    holes = []
    end = 0
    for region in sorted(regions, key=lambda r: r['address']):
        if region['address'] > end:
            holes.append((end, region['address'] - end))
        end = max(end, region['address'] + region['bytes'])
    if end < CAPACITY:
        holes.append((end, CAPACITY - end))
    split = []
    for at, n in holes:
        while n:
            take = min(n, 65536 - (at & 65535))
            split.append((at, take))
            at += take
            n -= take
    entries = []
    for packet, item in sorted(packets, key=lambda p: -len(p[0])):
        candidates = [(n, at, i) for i, (at, n) in enumerate(split) if n >= len(packet)]
        assert candidates, (match, item, split)
        n, at, i = min(candidates)
        image[at:at + len(packet)] = packet
        entries.append(dict(item, address=at))
        regions.append(dict(name=f"crowd_seed_{item['pose']}_{item['top']}_{item['x']}", address=at, bytes=len(packet)))
        split[i] = (at + len(packet), n - len(packet))
    entries.sort(key=lambda r: (r['pose'], r['top'], r['x']))
    directory = bytearray([len(entries)])
    for item in entries:
        directory += struct.pack('<BBh', item['pose'], item['x'] & 255, item['top']) + item['address'].to_bytes(3, 'little')
    assert len(directory) <= 118
    image[EXTRA + 394:EXTRA + 394 + len(directory)] = directory
    used = meta['used_bytes'] + sum(len(p) for p, _ in packets)
    seeded_meta = dict(meta, used_bytes=used, free_bytes=CAPACITY - used, regions=regions, entries=entries)
    return bytes(image), seeded_meta


def copy_bridged_music(mp: bytes, base_cart: bytes, res_idx: int) -> bytes:
    """Copy the verified continue_music bridged audio track from the frozen baseline cartridge."""
    rb = resource(base_cart, res_idx)
    mb = rb[struct.unpack_from('<H', rb, 288)[0] * 512:] if res_idx < 82 else rb
    old_off = struct.unpack_from('<I', mb, 12)[0]
    old_sz = struct.unpack_from('<H', mb, 6)[0]
    new_off = struct.unpack_from('<I', mp, 12)[0]
    new_sz = struct.unpack_from('<H', mp, 6)[0]
    assert old_sz == new_sz, (res_idx, old_sz, new_sz)
    bridged = mb[1024 + old_off:1024 + old_off + old_sz + 17]
    buf = bytearray(mp)
    # Verify original music stream prefix matches up to its zero terminator!
    end = 10
    while buf[1024 + new_off + end]:
        dur, mask = struct.unpack_from('<BH', buf, 1024 + new_off + end)
        end += 3 + mask.bit_count()
    assert buf[1024 + new_off:1024 + new_off + end] == bridged[:end], (res_idx, end)
    buf[1024 + new_off:1024 + new_off + new_sz + 17] = bridged
    return bytes(buf)


def build_clean_r23_music(mp: bytes, match: int, round_no: int) -> bytes:
    """Re-capture Round 2/3 entrance audio with Bank 8 audio RAM zeroed so zero leftover
    Round 1 fight notes play before the opponent's entrance theme, then bridge cleanly
    into the resident fight track (identical to repair_campaign_assets.continue_music)."""
    from capture_bout_intros import IntroMemory, CPU, capture_native
    from extract_playable_audio import encode as encode_audio
    buf = bytearray(mp)
    image = 1024
    audio_off = struct.unpack_from('<I', buf, 12)[0]
    audio_sz = struct.unpack_from('<H', buf, 6)[0]
    expected_fields = struct.unpack_from('<H', buf, 26)[0]

    m = IntroMemory()
    m[0x10] = 16
    m[1] = match
    c = CPU(m)
    c.call(0xAAE5)
    if match == 0:
        snap = bytearray((ROOT / f'build/round-return-prototype/r{round_no}-before-setup.ram').read_bytes())
    else:
        snap = bytearray(capture_native(match)['handoff_ram'])
    # Silence any stale Round 1 music/SFX state before $AB58 ring setup!
    snap[0xF0:0x100] = bytes(16)
    snap[0x700:0x800] = bytes(256)
    m[:2048] = snap
    m[1] = match
    m[6] = round_no
    c.call(0xAB58, maxsteps=500000)
    m[0xA09A:0xA09B] = b'\x60'
    m[4] = 255
    m[0x1C] = m[0x1D] = 0
    m[0x11] = 30

    first_tick = 4
    total_ticks = first_tick + expected_fields
    audio_states = []
    for tick in range(total_ticks):
        m.frame = tick
        if tick == 3:
            m[0x22] = 1
            m[0x1B] = 129
        c.push(0x7F)
        c.push(0)
        c.push(c.p)
        c.pc = 0xA008
        c.depth = 0
        for _ in range(100000):
            c.step()
            if c.pc == 0x7F00:
                break
        else:
            raise RuntimeError(('Clean R2/R3 audio NMI timeout', match, round_no, tick))
        audio_states.append(m.apu.state())
        m.apu.finish_field()

    encoded = struct.pack('<5H', 10, 0, 0, 0, 0) + encode_audio(audio_states[first_tick:], None)
    # Strip trailing 3-byte zero terminator from encode_audio() before appending continue_music bridge
    end = 10
    fields = 0
    while encoded[end]:
        dur, mask = struct.unpack_from('<BH', encoded, end)
        fields += dur
        end += 3 + mask.bit_count()
    assert fields == expected_fields, (match, round_no, fields, expected_fields)
    trigger = [t for t, song in m.events if song == 31][-1]
    age = total_ticks - trigger - 1
    # Reconstruct canonical fight track state at this age from resident bank-0 audio at 24576
    at = 10
    elapsed = 0
    state = bytearray(14)
    while True:
        dur, mask = struct.unpack_from('<BH', buf, image + 24576 + at)
        assert dur
        at += 3
        for i in range(14):
            if (mask >> i) & 1:
                state[i] = buf[image + 24576 + at]
                at += 1
        if elapsed + dur > age:
            break
        elapsed += dur
    hold = elapsed + dur - age
    assert 0 < hold < 256 and 256 <= at < 4161, (match, round_no, hold, at)
    tail = bytes((hold, 255, 63)) + state + bytes((0, at & 255, at >> 8)) + bytes(17)
    stream = encoded[:end] + tail
    assert len(stream) <= audio_sz + 17, (match, round_no, len(stream), audio_sz + 17)
    buf[image + audio_off:image + audio_off + audio_sz + 17] = stream + bytes(audio_sz + 17 - len(stream))
    return bytes(buf)


def build_movies_for_match(seeded_image: bytes, seeded_meta: dict, orig_cart: bytes, base_cart: bytes, match: int, movie_seeds: dict, out: Path = OUT):
    """Build r1, r2, r3 dynamic entrance movies around the updated 128 KiB fight image."""
    results = {}
    # Round 1 (resource 82 + match)
    movie_r1 = resource(orig_cart, 82 + match)
    r1_decoded = first_original_frames(movie_r1)
    r1_hud = out / 'entrances' / f'm{match:02}-r1.hud.bin'
    if r1_hud.exists():
        r1_decoded = apply_hud_fix(r1_decoded, r1_hud)
    v8_extra_r1_seeds = {6: [448, 452], 8: [560, 564, 576, 580], 12: [808, 822]}
    r1_priority = sorted(set(movie_seeds['round_1'].get(str(match), [])) | set(v8_extra_r1_seeds.get(match, [])))
    # Preserve 4096B FIFO and preseed=True as long as possible so SLOW SD has zero late commits!
    # M08 Soda Popinski & M11 Mr. Sandman need 2048B FIFO so due=576/580 have ~4 KB of preseed room.
    r1_attempts = [
        dict(single_map=(match in (8, 9, 12)), fifo_bytes=2048 if match in (8, 11, 12) else 4096,
             seed_slack=256 if match in (8, 12) else 1536, preseed=True),
        dict(single_map=True, fifo_bytes=2048 if match in (8, 11) else 4096, seed_slack=1536, preseed=True),
        dict(single_map=True, fifo_bytes=4096, seed_slack=1024, preseed=True),
        dict(single_map=True, fifo_bytes=4096, seed_slack=512, preseed=True),
        dict(single_map=True, fifo_bytes=2048, seed_slack=1024, preseed=True),
        dict(single_map=True, fifo_bytes=2048, seed_slack=768, preseed=True),
        dict(single_map=True, fifo_bytes=2048, seed_slack=512, preseed=True),
        dict(single_map=True, fifo_bytes=2048, seed_slack=256, preseed=True),
    ]
    r1_payload = r1_rep = None
    for cfg in r1_attempts:
        try:
            r1_payload, r1_rep = build_dynamic_movie(
                seeded_image, seeded_meta, movie_r1, match, 1,
                preseed=cfg['preseed'], window=1, fifo_bytes=cfg['fifo_bytes'],
                decoded_frames=r1_decoded,
                priority_fields=r1_priority,
                staged_palette=False, expire_seeds=True,
                seed_slack=cfg['seed_slack'], single_map=cfg['single_map'],
            )
            break
        except AssertionError:
            continue
    assert r1_payload is not None, f'M{match:02d} r1 movie failed to fit'
    if match in (8, 12):
        buf = bytearray(r1_payload)
        buf[35] = buf[1024 + 11764 + 35] = 32
        r1_payload = bytes(buf)
    r1_payload = copy_bridged_music(r1_payload, base_cart, 82 + match)
    if r1_payload[:4] == b'TMI8':
        buf = bytearray(r1_payload)
        for at in (0, 1024 + 11764):
            buf[at + 3] = ord('6')
            buf[at + 35] |= 128
        r1_payload = bytes(buf)
    r1_payload = recovery_initializer(r1_payload, 1024, 41472)
    results[1] = (r1_payload, r1_rep)

    # Rounds 2 & 3 (resources 53 + match, 67 + match)
    v8_extra_r23_seeds = {12: [474, 478]}
    for round_no, res_idx in ((2, 53 + match), (3, 67 + match)):
        bundle = resource(orig_cart, res_idx)
        movie_src = bundle[struct.unpack_from('<H', bundle, 288)[0] * 512:]
        r_decoded = return_original_frames(movie_src)
        r_hud = out / 'entrances' / f'm{match:02}-r{round_no}.hud.bin'
        if r_hud.exists():
            r_decoded = apply_hud_fix(r_decoded, r_hud)
        r_priority = sorted(set(movie_seeds.get(f'round_{round_no}', {}).get(str(match), [])) | set(v8_extra_r23_seeds.get(match, [])))
        attempts = [
            dict(single_map=(match == 12), fifo_bytes=4096, seed_slack=1024 if match == 12 else 1536, preseed=True),
            dict(single_map=True, fifo_bytes=4096, seed_slack=1024 if match == 12 else 1536, preseed=True),
            dict(single_map=True, fifo_bytes=4096, seed_slack=1024, preseed=True),
            dict(single_map=True, fifo_bytes=4096, seed_slack=512, preseed=True),
            dict(single_map=True, fifo_bytes=2048, seed_slack=1536, preseed=True),
            dict(single_map=True, fifo_bytes=2048, seed_slack=1024, preseed=True),
            dict(single_map=True, fifo_bytes=2048, seed_slack=512, preseed=True),
            dict(single_map=True, fifo_bytes=2048, seed_slack=256, preseed=True),
            dict(single_map=True, fifo_bytes=2048, seed_slack=1536, preseed=False),
        ]
        mp = mr = None
        for cfg in attempts:
            try:
                mp, mr = build_dynamic_movie(
                    seeded_image, seeded_meta, movie_src, match, round_no,
                    window=1, preseed=cfg['preseed'], fifo_bytes=cfg['fifo_bytes'],
                    decoded_frames=r_decoded,
                    single_map=cfg['single_map'],
                    expire_seeds=True, seed_slack=cfg['seed_slack'],
                    priority_fields=r_priority,
                )
                break
            except AssertionError:
                continue
        assert mp is not None, f'M{match:02d} r{round_no} movie failed to fit'
        if match == 0:
            mp = copy_bridged_music(mp, base_cart, res_idx)
        else:
            mp = build_clean_r23_music(mp, match, round_no)
        if mp[:4] == b'TMI8':
            buf = bytearray(mp)
            for at in (0, 1024 + 11764):
                buf[at + 3] = ord('6')
                buf[at + 35] |= 128
            mp = bytes(buf)
        mp = recovery_initializer(mp, 1024, 41472)
        results[round_no] = (mp, mr)
    return results


def build_match(match: int, orig_cart: bytes, base_cart: bytes, rom, headers, gallery, crowd_seed_spec, movie_seeds, out: Path, include_guard: bool = True, victory_mode: str = 'full'):
    h = headers[match]
    orig_fight = resource(orig_cart, match)
    poses_cur, height = struct.unpack_from('<HB', orig_fight, 10)
    sel_tbl = bytearray(orig_fight[64:320])
    all_bodies = [pose_pixels(orig_fight, p) for p in range(poses_cur)]
    pal_rgb332 = fight_sprite_palette(rom.prg, match)

    # Fix M03 Don Flamenco 1 split glove palette (236 pale blue on KD/get-up/high-guard
    # vs 227 vibrant blue on normal combat): unify 236 -> 227 across all poses!
    if match == 3:
        orig_mut = bytearray(orig_fight)
        pal_slice = list(orig_mut[48:54])
        if 236 in pal_slice and 227 in pal_slice:
            src_idx = pal_slice.index(236)
            dst_idx = pal_slice.index(227)
            orig_mut[48 + src_idx] = 227
            orig_fight = bytes(orig_mut)
            remapped = []
            for body in all_bodies:
                b = bytearray(body)
                for i in range(height * 32):
                    hi, lo = b[i] >> 4, b[i] & 15
                    if hi == src_idx:
                        hi = dst_idx
                    if lo == src_idx:
                        lo = dst_idx
                    b[i] = (hi << 4) | lo
                remapped.append(bytes(b))
            all_bodies = remapped

    # Self-test rasterizer on existing pose a1=0 before touching anything!
    if sel_tbl[0] < poses_cur:
        mm0 = make_memory(rom.prg, h)
        mm0[0xA0] = 128; mm0[0xA1] = 0; mm0[0xB0] = 135; mm0[0xB1] = 182
        call_dispatch_routine(mm0, 0xC890)
        im0, _ = compose(rom, mm0, gallery[match]['anchor_bounds'], y_wrap_bias=192)
        test_body = rasterize_pose_to_pfa4(im0, match, orig_fight, gallery[match], pal_rgb332)
        ref_body = all_bodies[sel_tbl[0]]
        # Compare rendered RGB332 pixels across the 192-px canvas
        diff0 = 0
        for y in range(height):
            o_t, o_r = test_body[height * 32 + y], ref_body[height * 32 + y]
            row_t = [v for b in test_body[y * 32:(y + 1) * 32] for v in (b >> 4, b & 15)]
            row_r = [v for b in ref_body[y * 32:(y + 1) * 32] for v in (b >> 4, b & 15)]
            c_t = [0] * 192; c_r = [0] * 192
            for k in range(64):
                if o_t + k < 192: c_t[o_t + k] = row_t[k]
                if o_r + k < 192: c_r[o_r + k] = row_r[k]
            diff0 += sum(1 for a, b in zip(c_t, c_r) if a != b)
        assert diff0 == 0, f'Rasterizer self-test failed on M{match:02d} a1=0: diff={diff0} px!'

    added_log = []
    reclaimed_slot = None
    if match in RECLAIM_UNUSED_SEL:
        unused_sel = RECLAIM_UNUSED_SEL[match]
        if sel_tbl[unused_sel] < poses_cur:
            reclaimed_slot = sel_tbl[unused_sel]
            sel_tbl[unused_sel] = 255

    def place_pose(body):
        nonlocal reclaimed_slot
        if reclaimed_slot is not None:
            pid = reclaimed_slot
            reclaimed_slot = None
            all_bodies[pid] = body
            return pid
        pid = len(all_bodies)
        all_bodies.append(body)
        return pid

    # 1. Missing in-combat attack poses (append or swap-in-place)
    for sel in MISSING_COMBAT.get(match, []):
        im, bounds, src_info = extract_combat_pose_image(rom, h, gallery[match], sel)
        body = rasterize_pose_to_pfa4(im, match, orig_fight, gallery[match], pal_rgb332)
        new_id = place_pose(body)
        sel_tbl[sel] = new_id
        added_log.append(dict(kind='combat', selector=sel, pose_id=new_id, **src_info))
    for old_sel, hold_sel, new_sel in SWAP_COMBAT.get(match, []):
        slot_id = sel_tbl[old_sel]
        assert slot_id < poses_cur and sel_tbl[hold_sel] < poses_cur
        im, bounds, src_info = extract_combat_pose_image(rom, h, gallery[match], new_sel)
        body = rasterize_pose_to_pfa4(im, match, orig_fight, gallery[match], pal_rgb332)
        all_bodies[slot_id] = body
        sel_tbl[new_sel] = slot_id
        sel_tbl[old_sel] = sel_tbl[hold_sel]
        added_log.append(dict(kind='combat_swap', selector=new_sel, pose_id=slot_id,
                              replaced_selector=old_sel, remapped_to_selector=hold_sel, **src_info))

    # 1a. Great Tiger (M05) Tiger Magic leg-flicker & pre-Magic glove-consistency fix:
    # - Rebuild a1=128 (pose 30) in-place on HIGH-guard base=8 (matches NES code 25 s031)
    # - Add a1=203 (HIGH-guard base=8 + turban flash ov=202) so pre-Magic 128 <-> 203 differs ONLY in the 4px turban gem!
    # - Rebuild a1=204 in-place on tucked-leg base=10 for post-Magic dizzy wobble (10 <-> 204)
    if match == 5:
        p128 = sel_tbl[128]
        assert p128 < poses_cur
        im128, _ = extract_guard_overlay_image(rom, h, gallery[match], 8, 128)
        all_bodies[p128] = rasterize_pose_to_pfa4(im128, match, orig_fight, gallery[match], pal_rgb332)
        im203, _ = extract_guard_overlay_image(rom, h, gallery[match], 8, 202)
        b203 = rasterize_pose_to_pfa4(im203, match, orig_fight, gallery[match], pal_rgb332)
        p203 = place_pose(b203)
        sel_tbl[203] = p203
        added_log.append(dict(kind='tiger_hi_turban', selector=203, pose_id=p203))
        p204 = sel_tbl[204]
        assert p204 < poses_cur
        im204, _ = extract_guard_overlay_image(rom, h, gallery[match], 10, 204)
        all_bodies[p204] = rasterize_pose_to_pfa4(im204, match, orig_fight, gallery[match], pal_rgb332)
        added_log.append(dict(kind='tiger_dizzy_base10', selector=204, pose_id=p204))

    # 1b. Clear baked-left-only 1-sprite star-overlay selectors 0xC8/0xCA on Piston Honda 1 & 2
    # (matching Bank 3/4/5 peers M06/M08/M09/M11/M12/M13 which all leave them unmapped = 255)
    # so star hits from right-head/body punches never snap/mirror Honda to left-facing pose 0x24.
    if match in (2, 7):
        sel_tbl[0xC8] = 255
        sel_tbl[0xCA] = 255

    # 2. High/Low guard idle bounce overlays (192/194/196 even=LOW, 193/195/197 odd=HIGH)
    if include_guard and match in (CUR_192_IS_HIGH | CUR_192_IS_LOW):
        if match in CUR_192_IS_HIGH:
            # Existing 192/194/196 are HIGH (base=8) -> move to odd 193/195/197, append LOW (base=10) at even 192/194/196!
            for ov in (192, 194, 196):
                assert sel_tbl[ov] < poses_cur
                sel_tbl[ov | 1] = sel_tbl[ov]
                im, _ = extract_guard_overlay_image(rom, h, gallery[match], 10, ov)
                body = rasterize_pose_to_pfa4(im, match, orig_fight, gallery[match], pal_rgb332)
                new_id = place_pose(body)
                sel_tbl[ov] = new_id
                added_log.append(dict(kind='low_guard', selector=ov, pose_id=new_id, high_pose_id=sel_tbl[ov | 1]))
        else:
            # Existing 192/194/196 are LOW (base=10) -> keep at even, append HIGH (base=8) at odd 193/195/197!
            for ov in (192, 194, 196):
                assert sel_tbl[ov] < poses_cur
                im, _ = extract_guard_overlay_image(rom, h, gallery[match], 8, ov)
                body = rasterize_pose_to_pfa4(im, match, orig_fight, gallery[match], pal_rgb332)
                new_id = place_pose(body)
                sel_tbl[ov | 1] = new_id
                added_log.append(dict(kind='high_guard', selector=ov | 1, pose_id=new_id, low_pose_id=sel_tbl[ov]))

    # 3. Opponent victory animation poses (code 0x41, $BB=255)
    v_sels = VICTORY_POSES.get(match, [])
    if victory_mode == 'primary':
        v_sels = v_sels[:1]
    elif victory_mode == 'none':
        v_sels = []
    if victory_mode == 'full':
        for old_sel, hold_sel, new_sel in SWAP_VICTORY.get(match, []):
            slot_id = sel_tbl[old_sel]
            assert slot_id < poses_cur and sel_tbl[hold_sel] < poses_cur
            im, _, src_info = extract_victory_pose_image(rom, h, gallery[match], new_sel)
            body = rasterize_pose_to_pfa4(im, match, orig_fight, gallery[match], pal_rgb332)
            all_bodies[slot_id] = body
            sel_tbl[new_sel] = slot_id
            sel_tbl[old_sel] = sel_tbl[hold_sel]
            added_log.append(dict(kind='victory_swap', selector=new_sel, pose_id=slot_id,
                                  replaced_selector=old_sel, remapped_to_selector=hold_sel, **src_info))
    for sel in v_sels:
        if sel_tbl[sel] < len(all_bodies):
            continue
        im, _, src_info = extract_victory_pose_image(rom, h, gallery[match], sel)
        body = rasterize_pose_to_pfa4(im, match, orig_fight, gallery[match], pal_rgb332)
        new_id = place_pose(body)
        sel_tbl[sel] = new_id
        added_log.append(dict(kind='victory', selector=sel, pose_id=new_id, **src_info))

    pf = rebuild_pfa4(orig_fight, all_bodies, sel_tbl)
    cw = rebuild_crowd(pf, match)
    atlas_img, atlas_meta = rebuild_triplet_atlas(pf, cw, match)
    seed_keys = [tuple(v) for v in crowd_seed_spec['matches'].get(str(match), [])]
    if match in (8, 12) and victory_mode != 'none':
        seed_keys = []
    seeded_img, seeded_meta = apply_crowd_seeds(atlas_img, atlas_meta, pf, cw, match, seed_keys)
    movies = build_movies_for_match(seeded_img, seeded_meta, orig_cart, base_cart, match, movie_seeds, out=out)

    # Apply recovery_initializer to fight image (matching package_triplet_campaign.py)
    fight_final = recovery_initializer(seeded_img, 0, 41472)

    (out / 'fights').mkdir(parents=True, exist_ok=True)
    (out / 'movies').mkdir(parents=True, exist_ok=True)
    (out / 'fights' / f'fight-{match:02}.bin').write_bytes(fight_final)
    for rno, (mp, _) in movies.items():
        (out / 'movies' / f'm{match:02}-r{rno}.bin').write_bytes(mp)

    rep = dict(
        match=match,
        opponent=h.opponent,
        old_poses=poses_cur,
        new_poses=len(all_bodies),
        include_guard=include_guard,
        added=added_log,
        atlas_free_bytes=atlas_meta['free_bytes'],
        seeded_free_bytes=seeded_meta['free_bytes'],
        movie_free_bytes={str(rno): mr['free_bytes'] for rno, (_, mr) in movies.items()},
        fight_sha256=sha(fight_final),
        movie_sha256={str(rno): sha(mp) for rno, (mp, _) in movies.items()},
    )
    (out / 'fights' / f'fight-{match:02}.json').write_text(json.dumps(rep, indent=2) + '\n')
    print(
        f"M{match:02d} {h.opponent:16s}: poses {poses_cur}->{len(all_bodies)} "
        f"seeded_free={seeded_meta['free_bytes']:5d} "
        f"movies_free={rep['movie_free_bytes']}",
        flush=True,
    )
    return rep


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--matches', type=int, nargs='+', default=list(range(14)))
    p.add_argument('--out', type=Path, default=OUT)
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    orig_cart = (ROOT / 'default/PUNCHOUT.UZE').read_bytes()
    base_cart = (ROOT / 'build/triplet-60fps-baseline/dist-128k-dec09-PUNCHOUT.UZE').read_bytes()
    rom = read_ines(ROOT / 'assets/punchout.nes')
    headers = read_headers(rom.prg)[:14]
    gallery = json.loads((ROOT / 'default/gallery/manifest.json').read_text())['profiles']
    crowd_seed_spec = json.loads((ROOT / 'src/triplet_crowd_seed_keys.json').read_text())
    movie_seeds = json.loads((ROOT / 'src/triplet_movie_seed_fields.json').read_text())

    reports = []
    for m in args.matches:
        built = None
        for ig, vm in ((True, 'full'), (True, 'primary'), (True, 'none'), (False, 'none')):
            try:
                built = build_match(m, orig_cart, base_cart, rom, headers, gallery, crowd_seed_spec, movie_seeds, out, include_guard=ig, victory_mode=vm)
                if vm != 'full':
                    print(f"  (M{m:02d} built with include_guard={ig}, victory_mode={vm})", flush=True)
                break
            except AssertionError as exc:
                print(f"M{m:02d} (guard={ig}, victory={vm}) tight ({exc}); retrying...", flush=True)
        assert built is not None, f'M{m:02d} failed all fallback modes'
        reports.append(built)

    all_reports = [
        json.loads(p.read_text())
        for p in sorted((out / 'fights').glob('fight-*.json'))
    ]
    summary = dict(
        passed=True,
        matches=[r['match'] for r in all_reports],
        min_seeded_free=min(r['seeded_free_bytes'] for r in all_reports),
        reports=all_reports,
    )
    (out / 'validation.json').write_text(json.dumps(summary, indent=2) + '\n')
    print('DONE:', len(reports), 'built this run,', len(all_reports), 'total matches, min_seeded_free=', summary['min_seeded_free'])


if __name__ == '__main__':
    main()
