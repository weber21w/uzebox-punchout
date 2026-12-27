#!/usr/bin/env python3
"""Build v8 Mac assets with authentic NES 3-pose lateral dodge in Bank 0 (<=3738 rows).

Preserves PO_MAC_PLANE_SIZE=3738 and 137-entry directory (bytes 0..11761 in Bank 0)
so movie headers at 11764 remain untouched across all 42 entrance resources.
- Strips the identical 22-row Mac-at-rear footer (== po_mac 33) from poses 55..78
  (reconstructed at runtime by reading po_mac 33's 22 rows after the 66 referee rows),
  saving 506 descriptor rows (1,518 bytes) inside 0..11761.
- Deduplicates uppercut-miss poses 99..136 (38 entries -> 9 unique poses in 99..107)
  freeing directory slots 108..136.
- Places the 4 missing NES dodge poses in slots 108..111:
    108 = NES 0x09 (left mid-turn / landing)
    109 = NES 0x0A+0x60 (left peak lean with gloves forward)
    110 = NES 0x0C+0x61 (right peak lean with gloves forward)
    111 = NES 0x0D (right recovery push-off)
- Compacts all 1,170 unique 32-px rows via compact_triplet_pairs.py (exact 77 clocks,
  write-guard verified, victory feet fixed).
"""
import hashlib
import json
import re
from pathlib import Path

from build_animation_demo import mac_background
from build_spi_fight_assets import Renderer, extract_background
from compact_triplet_pairs import compact
from mac_row_compiler import compile_rows
from extract_chr_graphics import read_ines
from extract_palette_profiles import NES_RGB, read_fight_profiles, rgb_to_uzebox332
from repair_campaign_assets import victory_descriptors

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/v8-assets/mac'
PLANE_SIZE = 3738
DIR_ENTRIES = 137

DODGE_SPECS = [
    (108, 'dodge-left-mid', (9,)),
    (109, 'dodge-left-peak', (10, 96)),
    (110, 'dodge-right-peak', (12, 97)),
    (111, 'dodge-right-recover', (13,)),
]


def pack_sequences(pose_seqs):
    chains = [(list(seq), {idx: 0}) for idx, seq in enumerate(pose_seqs)]
    while True:
        found = False
        for a, (small, si) in enumerate(chains):
            for b, (large, li) in enumerate(chains):
                if a == b or len(small) > len(large):
                    continue
                off = next(
                    (i for i in range(len(large) - len(small) + 1) if large[i:i + len(small)] == small),
                    None,
                )
                if off is None:
                    continue
                li.update({k: v + off for k, v in si.items()})
                chains.pop(a)
                found = True
                break
            if found:
                break
        if not found:
            break
    while len(chains) > 1:
        best = (0, None, None)
        for a, (left, _) in enumerate(chains):
            for b, (right, _) in enumerate(chains):
                if a == b:
                    continue
                for n in range(min(len(left), len(right)), best[0], -1):
                    if left[-n:] == right[:n]:
                        best = (n, a, b)
                        break
        n, a, b = best
        if not n:
            break
        left, li = chains[a]
        right, ri = chains[b]
        off = len(left) - n
        merged = (left + right[n:], {**li, **{k: v + off for k, v in ri.items()}})
        chains = [c for j, c in enumerate(chains) if j not in (a, b)] + [merged]
    rows = [(0, 72)]
    starts = {}
    for seq, indices in chains:
        for k, v in indices.items():
            starts[k] = len(rows) + v
        rows.extend(seq)
    return rows, starts


def extract_row_stores(lines):
    blocks = {}
    name = None
    for line in lines[lines.index('.section .text') + 1:]:
        if line.startswith('.') or not line.strip():
            continue
        if line.endswith(':'):
            name = line[:-1]
            blocks[name] = []
        else:
            blocks[name].append(line)
    row_names = sorted(
        [n for n in blocks if n.startswith('po_mac_row_')],
        key=lambda s: int(s.split('_')[-1]),
    )
    stores_by_id = []
    stores_to_id = {}
    for rname in row_names:
        rid = int(rname.split('_')[-1])
        assert rid == len(stores_by_id)
        todo = [rname]
        stores = []
        while todo:
            n = todo.pop()
            if n.startswith('po_local_'):
                continue
            for l in blocks[n]:
                if l.startswith(' std '):
                    stores.append(l)
                if re.match(r'\s*r?(?:call|jmp) ', l):
                    todo.append(l.split()[1])
        stores_by_id.append(tuple(stores))
        stores_to_id[frozenset(s.strip() for s in stores)] = rid
    return stores_by_id, stores_to_id


def build(out: Path = OUT):
    out.mkdir(parents=True, exist_ok=True)
    src_dir = ROOT / 'default/training-runtime'
    orig_anim = json.loads((src_dir / 'mac-animation.json').read_text())
    orig_poses = orig_anim['poses']
    orig_desc = victory_descriptors(
        json.loads((src_dir / 'mac-descriptors.json').read_text()), orig_poses
    )
    assert len(orig_poses) == DIR_ENTRIES and len(orig_desc) == PLANE_SIZE

    # Verify exact 22-row tail match on poses 55..78 against pose 33.
    tail33 = tuple(
        tuple(orig_desc[i])
        for i in range(orig_poses[33]['start'], orig_poses[33]['start'] + orig_poses[33]['height'])
    )
    assert orig_poses[33]['origin'] == 202 and orig_poses[33]['height'] == 22
    for idx in range(55, 79):
        p = orig_poses[idx]
        assert p['origin'] == 136 and p['height'] == 88
        tail = tuple(tuple(orig_desc[i]) for i in range(p['start'] + 66, p['start'] + 88))
        assert tail == tail33, f'Pose {idx} tail mismatch'

    # Deduplicate uppercut-miss poses 99..136 into 9 unique slots 99..107.
    unique_sm = []
    sm_lut = []
    for idx in range(99, DIR_ENTRIES):
        p = orig_poses[idx]
        seq = tuple(tuple(orig_desc[i]) for i in range(p['start'], p['start'] + p['height']))
        key = (p['origin'], p['height'], seq)
        if key not in unique_sm:
            unique_sm.append(key)
        sm_lut.append(99 + unique_sm.index(key))
    assert len(unique_sm) == 9 and len(sm_lut) == 38

    # Extract existing row functions and add the 37 new unique rows for the 4 NES dodge poses.
    src_inc_lines = (src_dir / 'PlayableMode/mac_rows.inc').read_text().splitlines()
    orig_funcs, stores_to_id = extract_row_stores(src_inc_lines)
    assert len(orig_funcs) == 1133

    rom = read_ines(ROOT / 'assets/punchout.nes')
    base = extract_background(rom.prg)
    palette = read_fight_profiles(rom.prg)[0].masked
    registers = {0: 16, 114: 17, 183: 19, 255: 18, 23: 20}

    added_funcs = []
    dodge_poses = {}
    for slot, label, tps in DODGE_SPECS:
        bg = base
        for tp in tps:
            bg, high = mac_background(rom, bg, tp)
        _, px, _ = Renderer(rom.chr_rom, bg).render(bytes([248]) * 256, 5, high & 31)
        occ = {
            y: [x for x in range(60, 216) if px[y][x] and palette[px[y][x]] != palette[0]]
            for y in range(81, 224)
        }
        ys = [y for y, v in occ.items() if v]
        top, bottom = min(ys), max(ys) + 1
        seq = []
        for y in range(top, bottom):
            used = occ[y]
            x = min(used) if used else 96
            assert not used or max(used) - x < 32
            raw = bytes(
                rgb_to_uzebox332(NES_RGB[palette[px[y][cx]]]) if cx in used else 1
                for cx in range(x, x + 32)
            )
            st_list = tuple(f' std Y+{cx},r{registers[c]}' for cx, c in enumerate(raw) if c != 1)
            fs = frozenset(s.strip() for s in st_list)
            if fs not in stores_to_id:
                rid = len(orig_funcs) + len(added_funcs)
                stores_to_id[fs] = rid
                added_funcs.append(st_list)
            seq.append((stores_to_id[fs], x - 24))
        dodge_poses[slot] = (label, list(tps), top, bottom - top, tuple(seq))

    # Slot 112: Mario shouting (po_mac 68) + compact authentic NES "KO!" speech bubble above cap
    # (y=123..135, 13 rows, max 22 px/row -> fits 77-cycle Mac layer without clipping any opponent!)
    ko_art = [
        '....WWW...WWW...WWW...',
        '..WWWWWWWWWWWWWWWWWW..',
        '.WWWWWWWWWWWWWWWWWWWW.',
        '.WW##WWW##W####WWW##W.',
        'WWW##WW##W##WW##W###WW',
        'WWW##W##WW##WW##W###WW',
        'WWW####WWW##WW##WW##WW',
        'WWW#####WW##WW##WW#WWW',
        '.WW##W###W##WW##WWWWW.',
        '.WW##WW###W####WWW#WW.',
        '..WWWWWWWWWWWWWWWWWW..',
        '....WWWW..WW..WWWW....',
        '..........WW..........',
    ]
    ko_regs = {'#': 16, 'W': 18}
    ko_head = []
    for row in ko_art:
        st_list = tuple(f' std Y+{cx},r{ko_regs[ch]}' for cx, ch in enumerate(row) if ch != '.')
        fs = frozenset(s.strip() for s in st_list)
        if fs not in stores_to_id:
            rid = len(orig_funcs) + len(added_funcs)
            stores_to_id[fs] = rid
            added_funcs.append(st_list)
        ko_head.append((stores_to_id[fs], 142))
    p68 = orig_poses[68]
    ko_seq = tuple(ko_head) + tuple(tuple(orig_desc[i]) for i in range(p68['start'], p68['start'] + 66))

    # Compile all rows together through compile_rows (shared tails + subsets)
    # before pair-compacting with compact_triplet_pairs (exact 77 clocks, victory fixed).
    all_funcs = list(orig_funcs) + list(added_funcs)
    pre_compiled, _ = compile_rows(all_funcs, [0])
    compacted, compact_report = compact(pre_compiled, steps=800, fix_victory=True)
    assert compact_report['pixels_exact'] and compact_report['write_guards_verified']
    assert compact_report['row_cycles'] == 77 and compact_report['victory_fixed']
    inc_bytes = ('\n'.join(compacted) + '\n').encode()

    # Build 137-entry pose list & pack all non-empty descriptor runs inside <= 3738 rows.
    pose_seqs = []
    meta_poses = []
    for idx in range(99):
        p = orig_poses[idx]
        h = 66 if 55 <= idx <= 78 else p['height']
        seq = tuple(tuple(orig_desc[i]) for i in range(p['start'], p['start'] + h))
        pose_seqs.append(seq)
        meta_poses.append(dict(pose=p['pose'], start=0, origin=p['origin'], height=h))
    for i, (orig, h, seq) in enumerate(unique_sm):
        pose_seqs.append(seq)
        meta_poses.append(dict(pose=['uppercut-miss-unique', i], start=0, origin=orig, height=h))
    for slot, label, _ in DODGE_SPECS:
        _, tps, orig, h, seq = dodge_poses[slot]
        assert len(meta_poses) == slot
        pose_seqs.append(seq)
        meta_poses.append(dict(pose=[label, *tps], start=0, origin=orig, height=h))
    assert len(meta_poses) == 112
    pose_seqs.append(ko_seq)
    meta_poses.append(dict(pose=['mario-ko', 68], start=0, origin=123, height=len(ko_seq)))

    packed, starts = pack_sequences(pose_seqs)
    used_rows = len(packed)
    assert used_rows <= PLANE_SIZE, f'Mac descriptor overflow: {used_rows} > {PLANE_SIZE}'
    for idx, m in enumerate(meta_poses):
        m['start'] = starts[idx]
    # Pad unused directory slots 113..136 to keep exact 137-entry directory (548 bytes).
    while len(meta_poses) < DIR_ENTRIES:
        meta_poses.append(dict(pose=['unused', len(meta_poses)], start=0, origin=232, height=1))
    # Pad descriptor rows to exact 3738 so PO_MAC_PLANE_SIZE & Bank-0 stride stay unchanged.
    packed_padded = list(packed) + [(0, 72)] * (PLANE_SIZE - used_rows)
    assert len(meta_poses) == DIR_ENTRIES and len(packed_padded) == PLANE_SIZE

    # Self-verify every single pose 0..136 (including 55..78 + tail33, and 99..136 via sm_lut)!
    for idx in range(99):
        op = orig_poses[idx]
        np_ = meta_poses[idx]
        assert np_['origin'] == op['origin']
        orig_seq = [tuple(orig_desc[i]) for i in range(op['start'], op['start'] + op['height'])]
        new_seq = [tuple(packed_padded[i]) for i in range(np_['start'], np_['start'] + np_['height'])]
        if 55 <= idx <= 78:
            t33 = meta_poses[33]
            new_seq += [tuple(packed_padded[i]) for i in range(t33['start'], t33['start'] + t33['height'])]
        assert new_seq == orig_seq, f'Pose {idx} mismatch after packing'
    for mt, mapped in enumerate(sm_lut):
        op = orig_poses[99 + mt]
        np_ = meta_poses[mapped]
        assert np_['origin'] == op['origin'] and np_['height'] == op['height']
        orig_seq = [tuple(orig_desc[i]) for i in range(op['start'], op['start'] + op['height'])]
        new_seq = [tuple(packed_padded[i]) for i in range(np_['start'], np_['start'] + np_['height'])]
        assert new_seq == orig_seq, f'Star-miss mt={mt} mismatch'
    for slot, label, _ in DODGE_SPECS:
        _, _, orig, h, seq = dodge_poses[slot]
        np_ = meta_poses[slot]
        assert np_['origin'] == orig and np_['height'] == h
        new_seq = tuple(tuple(packed_padded[i]) for i in range(np_['start'], np_['start'] + np_['height']))
        assert new_seq == seq, f'Dodge pose {label} mismatch'
    np112 = meta_poses[112]
    assert np112['origin'] == 123 and np112['height'] == len(ko_seq)
    assert tuple(tuple(packed_padded[i]) for i in range(np112['start'], np112['start'] + np112['height'])) == ko_seq

    (out / 'mac_rows.inc').write_bytes(inc_bytes)
    (out / 'mac-descriptors.json').write_text(json.dumps([list(v) for v in packed_padded]))
    (out / 'mac-animation.json').write_text(json.dumps(dict(
        poses=meta_poses,
        star_miss_lut=sm_lut,
        plane_size=PLANE_SIZE,
        used_rows=used_rows,
        spare_rows=PLANE_SIZE - used_rows,
        unique_rows=len(orig_funcs) + len(added_funcs),
        added_rows=len(added_funcs),
        dodge_slots={label: slot for slot, label, _ in DODGE_SPECS},
        **compact_report,
    ), indent=2) + '\n')

    report = dict(
        passed=True,
        plane_size=PLANE_SIZE,
        used_rows=used_rows,
        spare_rows=PLANE_SIZE - used_rows,
        directory_entries=DIR_ENTRIES,
        unique_rows=len(orig_funcs) + len(added_funcs),
        added_rows=len(added_funcs),
        drawing_bytes=compact_report['drawing_bytes'],
        row_cycles=77,
        pixels_exact=True,
        write_guards_verified=True,
        mac_rows_sha256=hashlib.sha256(inc_bytes).hexdigest(),
        star_miss_lut=sm_lut,
        dodge_slots={label: slot for slot, label, _ in DODGE_SPECS},
    )
    (out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return report


if __name__ == '__main__':
    build()
