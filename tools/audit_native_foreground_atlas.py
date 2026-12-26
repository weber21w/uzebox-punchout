#!/usr/bin/env python3
"""Audit resident foreground art against executed-ROM display captures.

This checks source availability, before choosing a production pose selector.
It renders all port foreground sprites in OAM priority order (without the
NES eight-sprite dropout), using the committed CHR banks and live palette.
Neither snapshot IDs nor captured frames are proposed as runtime selectors.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from capture_native_display import metadata, unpack
from extract_chr_graphics import read_ines
from extract_palette_profiles import NES_RGB, rgb_to_uzebox332
from native_pose_forest import restore as restore_poses
from pack_native_packet_rows import restore as restore_record
from native_port_palette import profile as port_profile
from native_row_inputs import foreground_key

ROOT = Path(__file__).resolve().parents[1]


def cropped(image, blue):
    yy, xx = np.nonzero(image != blue)
    if not len(xx):
        return (0, 0), image[:0, :0].copy()
    x, y = int(xx.min()), int(yy.min())
    return (x, y), image[y:int(yy.max())+1, x:int(xx.max())+1].copy()


def identity(image):
    return image.shape, image.tobytes()


def atlas(image, layout):
    packed = layout['packed_records']
    packet = bytearray(packed['bytes'])
    for part in packed['segments']:
        a, n, logical = part['address'], part['bytes'], part['logical']
        packet[logical:logical+n] = image[a:a+n]
    records = [restore_record(packet, i) for i in range(packed['records'])]
    tables = image[31744:32512]
    blue = image[32816]
    pixels = [bytes(tables[channel*256+code] for code in row[:21]
                    for channel in range(3))+bytes((row[21]^blue,))
              for row in records]
    count, height = struct.unpack_from('<HB', image, 32778)
    base = struct.unpack_from('<I', image, 32800)[0]
    programs = []
    for i in range(count):
        at, token = struct.unpack_from('<HH', image, 33088+i*4)
        parent = token >> 9
        programs.append(dict(parent=parent-1 if parent else None,
                             program=image[base+at:base+at+(token&511)]))
    decoded = restore_poses(programs, height)
    poses = []
    for commands in decoded:
        plane = np.full((height, 256), blue, dtype=np.uint8)
        for y in range(height):
            rid, x = struct.unpack_from('<HB', commands, y*3)
            assert x+64 <= 256
            plane[y, x:x+64] = np.frombuffer(pixels[rid], dtype=np.uint8)
        poses.append(cropped(plane, blue))
    return blue, poses, pixels


def foreground(chr_rom, snapshot, blue, sprite_palette=None):
    oam = snapshot[2048:2304]
    m = metadata(snapshot)
    height = 16 if m['control']&32 else 8
    palette = np.array([rgb_to_uzebox332(NES_RGB[v&63])
                        for v in snapshot[2304:2336]], dtype=np.uint8)
    if sprite_palette is not None:
        assert len(sprite_palette) == 16
        palette[16:32] = sprite_palette
    plane = np.full((240, 256), blue, dtype=np.uint8)
    # Reverse painting implements the first nontransparent sprite's ownership.
    # Foreground source includes behind-background sprites; the later native
    # composition stage must separately honor their priority over Mac/referee.
    for i in range(63, 2, -1):
        sy, tile, attr, x = oam[i*4:i*4+4]
        top = sy+1
        if top >= 240 or x >= 240 or x+8 <= 16:
            continue
        bank = m['high_fe'] if height == 16 and tile&1 else m['low_fe']
        first = tile&254 if height == 16 else tile
        for dy in range(min(height, 240-top)):
            row = height-1-dy if attr&128 else dy
            at = bank*4096+(first+row//8)*16+(row&7)
            lo, hi = chr_rom[at], chr_rom[at+8]
            for dx in range(min(8, 256-x)):
                bit = dx if attr&64 else 7-dx
                value = (lo>>bit&1)|((hi>>bit&1)<<1)
                if value:
                    plane[top+dy, x+dx] = palette[16+(attr&3)*4+value]
    return plane


def foreground_from_key(chr_rom, key, fine, palette, blue):
    """Independent forward owner walk of the production semantic row input."""
    pixels = bytearray((blue,))*224
    owned = set()
    for at in range(0, len(key), 5):
        bank, tile, phase, attr, x = key[at:at+5]
        row = (phase+(-fine if attr&128 else fine))&7
        address = bank*4096+tile*16+row
        lo, hi = chr_rom[address], chr_rom[address+8]
        for dx in range(8):
            column = x+dx-16
            bit = dx if attr&64 else 7-dx
            value = (lo>>bit&1)|((hi>>bit&1)<<1)
            if not 0 <= column < 224 or not value or column in owned:
                continue
            owned.add(column)
            pixels[column] = palette[(attr&3)*4+value]
    return bytes(pixels)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures', type=Path, required=True)
    p.add_argument('--layouts', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--matches', type=int, nargs='+', default=list(range(14)))
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path, expected=None):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        bindings[str(path.resolve())] = digest
        return raw

    reports = []
    for folder in (a.captures, a.layouts):
        report = json.loads(bind(folder/'validation.json'))
        assert report['passed']
        for path, digest in report['source_bindings'].items():
            bind(Path(path), digest)
        reports.append(report)
    captured = reports[0]
    assert captured['original_ROM_executed'] and captured['display_boundary'] == 0xa644
    assert not captured['post_entry_repairs']
    rom_path = ROOT/'assets/punchout.nes'
    bind(rom_path)
    chr_rom = read_ines(rom_path).chr_rom
    for path in (Path(__file__), ROOT/'tools/native_pose_forest.py',
                 ROOT/'tools/native_pose_patch.py', ROOT/'tools/pack_native_packet_rows.py',
                 ROOT/'tools/capture_native_display.py', ROOT/'tools/extract_chr_graphics.py',
                 ROOT/'tools/extract_palette_profiles.py', ROOT/'tools/build_crowd_assets.py',
                 ROOT/'tools/native_port_palette.py', ROOT/'tools/fight_sprite_palette.py',
                 ROOT/'tools/native_row_inputs.py',
                 ROOT/'tools/probe_128k_handoff_prep.py', ROOT/'tools/probe_128k_round_buffers.py',
                 ROOT/'default/PUNCHOUT.UZE'):
        bind(path)
    cases = []
    for match in a.matches:
        image = bind(a.layouts/f'fight-{match:02}.bin')
        layout = json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        assert hashlib.sha256(image).hexdigest() == layout['sha256']
        blue, poses, rows = atlas(image, layout)
        projection = port_profile(match)
        assert set(projection['colors']) == {int(v) for _, pixels in poses for v in pixels.flat}
        exact = {}
        shapes = {}
        for i, (xy, pixels) in enumerate(poses):
            exact.setdefault(identity(pixels), []).append((i, xy))
            shapes.setdefault(identity((pixels != blue).astype(np.uint8)), []).append(i)
        row_keys = {identity(cropped(np.frombuffer(row, dtype=np.uint8)[None, :], blue)[1]) for row in rows}
        mirror_keys = {identity(cropped(np.frombuffer(row, dtype=np.uint8)[None, ::-1], blue)[1]) for row in rows}
        missing_strips = set()
        semantic_rows = {}
        key_checks = 0
        for case in (c for c in captured['cases'] if c['match'] == match):
            path = a.captures/case['snapshot_file']
            bind(path, case['sha256'])
            snapshots = unpack(path)
            weights = Counter(case['fields'])
            counts = Counter()
            failures = []
            resolved = []
            for index, snapshot in enumerate(snapshots):
                source = foreground(chr_rom, snapshot, blue, projection['port_palette'])
                oam = snapshot[2048:2304]
                m = metadata(snapshot)
                height = 16 if m['control']&32 else 8
                for y in range(80, 224):
                    key = foreground_key(oam, height, m['low_fe'], m['high_fe'], y)
                    semantic = (y&7, key)
                    expected = source[y, 16:240].tobytes()
                    if semantic not in semantic_rows:
                        independent = foreground_from_key(chr_rom, key, y&7,
                            projection['port_palette'], blue)
                        assert independent == expected, (match, case['profile'], index, y)
                        semantic_rows[semantic] = independent
                    assert semantic_rows[semantic] == expected, ('Semantic row alias', match, index, y)
                    key_checks += 1
                xy, pixels = cropped(source, blue)
                key = identity(pixels)
                options = exact.get(key)
                weight = weights[index]
                live_palette = [rgb_to_uzebox332(NES_RGB[v&63]) for v in snapshot[2320:2336]]
                counts['live_palette_changed_fields'] += weight*(live_palette != projection['source_palette'])
                if options:
                    counts['exact_pose_fields'] += weight
                    resolved.append(dict(snapshot=index, candidates=[dict(pose=i, dx=xy[0]-pos[0],
                        top=xy[1]-pos[1]) for i, pos in options]))
                    continue
                counts['missing_pose_fields'] += weight
                shape_ids = shapes.get(identity((pixels != blue).astype(np.uint8)), [])
                if shape_ids:
                    counts['shape_only_fields'] += weight
                missing = []
                mirrored = []
                for y in range(80, 224):
                    _, strip = cropped(source[y:y+1, 16:240], blue)
                    key = identity(strip)
                    if key not in row_keys:
                        missing.append(y)
                        missing_strips.add(key)
                        if key in mirror_keys:
                            mirrored.append(y)
                counts['fields_with_unavailable_rows'] += weight*bool(missing)
                counts['unavailable_rows'] += weight*len(missing)
                counts['unavailable_rows_found_mirrored'] += weight*len(mirrored)
                failures.append(dict(snapshot=index, first_update=case['fields'].index(index)+1,
                    fields=weight, shape_only_candidates=shape_ids, bounds=[*xy, *pixels.shape],
                    unavailable_rows=missing, mirrored_available_rows=mirrored))
            item = dict(match=match, profile=case['profile'], fields=case['updates'],
                        snapshots=len(snapshots), counters=dict(counts), failures=failures,
                        resolved=resolved)
            reports_path = out/f"m{match:02}-{case['profile']}.json"
            reports_path.write_text(json.dumps(item, indent=2)+'\n')
            bind(reports_path)
            cases.append({k: v for k, v in item.items() if k not in ('failures', 'resolved')})
            print(json.dumps(cases[-1]), flush=True)
            (out/'progress.json').write_text(json.dumps(cases, indent=2)+'\n')
        path = out/f'm{match:02}-missing-strips.json'
        path.write_text(json.dumps([dict(width=shape[1], pixels=raw.hex(),
            existing_mirror=(shape, raw) in mirror_keys)
            for shape, raw in sorted(missing_strips)], indent=2)+'\n')
        bind(path)
        path = out/f'm{match:02}-semantic-summary.json'
        path.write_text(json.dumps(dict(match=match, unique_semantic_rows=len(semantic_rows),
            row_input_checks=key_checks, semantic_aliases=0, missing_strips=len(missing_strips),
            missing_mirrors=sum(v in mirror_keys for v in missing_strips)), indent=2)+'\n')
        bind(path)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    totals = sum((Counter(c['counters']) for c in cases), Counter())
    report = dict(passed=True, audit_only=True, runtime_integrated=False, ship_eligible=False,
        original_ROM_display_captures=True, port_all_sprite_rules=True,
        preserved_existing_port_palette=True, live_palette_animation_verified=False,
        complete_pose_art_available=not totals['missing_pose_fields'],
        all_foreground_rows_available=not totals['fields_with_unavailable_rows'],
        selector_or_placement_verified=False, fields=sum(c['fields'] for c in cases),
        row_availability_viewport=dict(first_y=80, last_y=223, left=16, right_exclusive=240),
        independent_semantic_owner_walk=True, snapshot_index_runtime_selection=False,
        counters=dict(totals), cases=cases, source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','cases')}, indent=2))


if __name__ == '__main__':
    main()
