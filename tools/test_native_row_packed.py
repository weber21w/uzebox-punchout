#!/usr/bin/env python3
"""Decode packed row metadata and compare pixels against semantic source plans."""
import argparse
import ctypes as C
from collections import Counter, defaultdict
import hashlib
import json
import random
import struct
from pathlib import Path

from extract_chr_graphics import read_ines
from native_port_palette import palette
from native_row_packed import PackedRows, UnknownRow
from native_row_dispatch import Dispatch, RowSource
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packed', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--foreground-fuzz-all', action='store_true',
                        help='Exercise synthetic foreground metadata on all profiles; not new ROM gameplay coverage')
    parser.add_argument('--dispatch', type=Path,
                        help='Rebuilt, source-bound dispatch with byte-identical groups and plans')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'validation.json').write_text('{"passed":false}\n')
    bindings = {}

    def read(path):
        raw = path.read_bytes()
        bindings[str(path.resolve())] = hashlib.sha256(raw).hexdigest()
        return raw

    report = json.loads(read(args.packed / 'validation.json'))
    assert report['passed']
    for path, digest in report['source_bindings'].items():
        assert hashlib.sha256(read(Path(path))).hexdigest() == digest, ('Stale input', path)
    sources = [Path(p) for p in report['source_bindings']]
    one = lambda name: next(p for p in sources if p.name == name)
    groups = json.loads(one('groups.json').read_text())
    plans = json.loads(one('plans.json').read_text())
    functions = json.loads(one('functions.json').read_text())
    _, symbols = load(one('Playable.elf'))
    pc_points = {}
    for plan in plans:
        for name, (fid, _) in zip((plan['a_entry'], plan['b_entry']), plan['draws']):
            if name is None:
                continue
            pc = symbols[name] // 2
            points = functions[fid]['points']
            assert pc not in pc_points or pc_points[pc] == points, ('Ambiguous drawing entry', name)
            pc_points[pc] = points
    rom = read_ines(ROOT / 'assets/punchout.nes')
    read(ROOT / 'assets/punchout.nes')
    fg_cache = {}
    dispatch_folder = args.dispatch or one('groups.json').parent
    if args.dispatch:
        for name in ('groups.json', 'plans.json'):
            assert read(dispatch_folder/name) == read(one(name)), ('Changed semantic dispatch', name)
    dispatch_report = json.loads(read(dispatch_folder / 'validation.json'))
    for path, digest in dispatch_report['source_bindings'].items():
        assert hashlib.sha256(read(Path(path))).hexdigest() == digest, ('Stale dispatch input', path)
    native = Dispatch(dispatch_folder, one('keys.json').parent)
    captured_queries = defaultdict(Counter)
    captured_fields = 0
    for source in dispatch_report['source_bindings']:
        path = Path(source)
        if path.name != 'contexts.json':
            continue
        corpus = json.loads(read(path))
        if not isinstance(corpus, dict) or not corpus.get('all_fields_captured'):
            continue
        entry_case_path = Path(corpus['source_case'])
        entry_case = json.loads(read(entry_case_path))
        match = entry_case['match']
        entry = read(entry_case_path.parent / entry_case['entry_file'])
        assert entry[128] == 8
        frequencies = Counter((f['context_index'], f['display_scroll']) for f in corpus['fields'])
        captured_fields += len(corpus['fields'])
        for (context_index, scroll), frequency in frequencies.items():
            context = corpus['contexts'][context_index]
            ppu = read(path.parent / context['ppu_file'])
            assert hashlib.sha256(ppu).hexdigest() == context['ppu_sha256']
            native.shadow[:] = bytes(ppu[at - 8192] for at in native.positions)
            native.oam[:] = context['oam']
            row_source = RowSource(native.oam, 80, 8, context['low_fe'], context['bank'], match, scroll)
            glyphs = {}
            for y in range(80, 224):
                band = y // 8
                selected = []
                for actor in (0, 1):
                    valid = 11 <= band <= 27 if not actor else 17 <= band <= 22 or band == 24
                    if not valid:
                        selected.append((0, 0))
                        continue
                    if (actor, band) not in glyphs:
                        viewport = entry[19] if band == 11 else scroll
                        gid = native.classify(native.shadow, native.catalog, actor, band, context['bank'], viewport, 255, native.result)
                        assert gid < 65534
                        glyphs[actor, band] = gid, native.result[2]
                    selected.append(glyphs[actor, band])
                assert native.key(native.row_key, selected[0][0], selected[1][0], y, selected[0][1], selected[1][1]) == 7
                row_source.y = y
                length = native.foreground(C.byref(row_source), native.fg_key, 307)
                assert length != 65535
                captured_queries[match][bytes(native.row_key), bytes(native.fg_key[:length]), scroll] += frequency
        print('Derived packed test inputs', path.parent.name, len(corpus['fields']), 'fields', flush=True)
    assert captured_fields == dispatch_report['captured_fields']

    def foreground(key, fine, blue):
        cache_key = key, fine, blue
        if cache_key not in fg_cache:
            canvas = [blue] * 224
            owned = set()
            if key:
                colors = palette(key[0])
                for at in range(2, len(key), 5):
                    bank, tile, phase, attr, x = key[at:at + 5]
                    row = (phase + (-fine if attr & 128 else fine)) & 7
                    address = bank * 4096 + tile * 16 + row
                    lo, hi = rom.chr_rom[address], rom.chr_rom[address + 8]
                    for dx in range(8):
                        column = x + dx - 16
                        bit = dx if attr & 64 else 7 - dx
                        value = (lo >> bit & 1) | (hi >> bit & 1) << 1
                        if 0 <= column < 224 and value and column not in owned:
                            canvas[column] = colors[(attr & 3) * 4 + value]
                            owned.add(column)
            fg_cache[cache_key] = canvas
        return list(fg_cache[cache_key])

    checks = []
    for case in report['cases']:
        match = case['match']
        data = read(args.packed / f'lookup-{match:02}.bin')
        logical = read(args.packed / f'logical-{match:02}.bin')
        assert hashlib.sha256(data).hexdigest() == case['sha256']
        assert hashlib.sha256(logical).hexdigest() == case['logical_sha256']
        decoder = PackedRows(data)
        assert bytes(decoder.byte(i) for i in range(decoder.size)) == logical
        # A different access order forces cache eviction and block-boundary reads.
        rng = random.Random(0x4694300 + match)
        for _ in range(4096):
            at = rng.randrange(len(logical) - 1)
            assert decoder.word(at) == int.from_bytes(logical[at:at + 2], 'little')
        image = read(one(f'fight-{match:02}.bin'))
        blue = image[32816]
        # The normal tables are resident; tired tables change only Mac black.
        tables = image[31744:32512]
        rows = json.loads(one(f'rows-{match:02}.json').read_text())
        tired_rgb = {}
        for row in rows:
            raw = image[row['tired']:row['tired'] + 22]
            semantic = bytes.fromhex(row['semantic_pixels'])
            expected = bytes(134 if v == 1 else v for v in semantic)
            phase = row['phase']
            canvas = bytearray([blue] * 192)
            canvas[64:128] = expected
            pixels = bytes(canvas[64 - phase:128 - phase])
            assert len(pixels) == 64
            assert raw not in tired_rgb or tired_rgb[raw] == pixels
            tired_rgb[raw] = pixels

        def color(token, tired):
            return token - 256 if token >= 256 else (blue, 134 if tired else 0, 114, 255, 183, 23)[token]

        def draw(canvas, points, left, tired):
            for dx, value, lookup in points:
                x = left + dx
                assert 0 <= x < 224, ('Drawing outside body', match, x)
                canvas[x] = value if lookup else 134 if tired and value == 0 else value

        def finish(canvas, ko, fine):
            if ko:
                mask = 0x87 if fine in (1, 7) else 0x33
                for bit in range(8):
                    canvas[200 + bit] = 114 if mask >> bit & 1 else canvas_black
            return bytes(canvas)

        def reference(plan, fg, fine, scroll, tired):
            spi = plan['spi']
            canvas = [blue] * 224 if spi else foreground(fg, fine, blue)
            delta = 176 - scroll
            if spi:
                left = spi['x'] - 8 + (delta if plan['spi_follows_scroll'] else 0)
                assert 0 <= left <= 160
                canvas[left:left + 64] = [color(v, tired) for v in spi['pixels']]
            for fid, left in plan['draws']:
                draw(canvas, functions[fid]['points'], left + delta, tired)
            return finish(canvas, plan['direct_ko'], fine)

        def actual(program, fg, fine, tired):
            spi = program['spi']
            canvas = [blue] * 224 if spi else foreground(fg, fine, blue)
            if spi:
                normal, tired_at, x = spi
                assert 24 <= x <= 151, ('SPI window outside raster range', match, x)
                at = tired_at if tired else normal
                raw = image[at:at + 22]
                assert len(raw) == 22
                pixels = tired_rgb[raw] if tired else bytes(tables[k * 256 + v] for v in raw[:21] for k in range(3)) + bytes((raw[21] ^ blue,))
                canvas[x - 8:x + 56] = pixels
            for pc, left in program['draws']:
                draw(canvas, pc_points[pc], left, tired)
            return finish(canvas, program['ko'], fine)

        compared = rejected = 0
        source_lookup = {bytes.fromhex(g['key']): g for g in groups}
        for group in groups:
            key = bytes.fromhex(group['key'])
            _, _, fine, _, _ = struct.unpack('<HHBBB', key)
            guards = {bytes.fromhex(g['key']): g['plan'] for g in group['guards']
                      if not g['key'] or bytes.fromhex(g['key'])[0] == match}
            queries = dict(guards)
            if group['default'] is not None:
                queries.setdefault(b'', group['default'])
            for fg, pid in queries.items():
                scroll = fg[1] if fg else 176
                program = decoder.lookup(key, fg, scroll)
                for tired in (False, True):
                    canvas_black = 134 if tired else 0
                    expected = reference(plans[pid], fg, fine, scroll, tired)
                    result = actual(program, fg, fine, tired)
                    assert result == expected, ('Packed row pixel mismatch', match, key.hex(), fg.hex(), pid,
                                                next((i, a, b) for i, (a, b) in enumerate(zip(result, expected)) if a != b))
                    compared += 1
            # No empty primary means the observed exception is mandatory.
            if group['default'] is None and b'' not in guards:
                try:
                    decoder.lookup(key)
                except UnknownRow:
                    rejected += 1
                else:
                    raise AssertionError(('Mandatory foreground exception bypassed', match, key.hex()))
        observed_rows = 0
        for (key, fg, scroll), frequency in captured_queries[match].items():
            group = source_lookup[key]
            guards = {bytes.fromhex(g['key']): g['plan'] for g in group['guards']}
            pid = guards.get(fg, group['default'])
            assert pid is not None
            fine = key[4]
            program = decoder.lookup(key, fg, scroll)
            for tired in (False, True):
                canvas_black = 134 if tired else 0
                expected = reference(plans[pid], fg, fine, scroll, tired)
                result = actual(program, fg, fine, tired)
                assert result == expected, ('Captured packed pixel mismatch', match, key.hex(), fg.hex(), scroll, pid)
                compared += 1
            observed_rows += frequency
        fuzz_rejected = fuzz_pixels = 0
        group_keys = list(source_lookup)
        # Executed-ROM foreground contexts still exist only for Joe/Kaiser.
        # Synthetic metadata fuzz on the other profiles is explicitly scoped;
        # it does not replace those missing gameplay/PPU capture corpora.
        foreground_fuzz_cases = 4096 if args.foreground_fuzz_all or captured_queries.get(match) else 0
        foreground_banks = set()
        for _ in range(foreground_fuzz_cases):
            key = rng.choice(group_keys)
            fine = key[4]
            bank = rng.randrange(32 if args.foreground_fuzz_all else 8)
            foreground_banks.add(bank)
            fg = bytes((match, 176, bank, rng.randrange(256), rng.randrange(8), rng.randrange(256) & 227, rng.randrange(9, 240)))
            group = source_lookup[key]
            pid = next((g['plan'] for g in group['guards'] if bytes.fromhex(g['key']) == fg), group['default'])
            if pid is None:
                try:
                    decoder.lookup(key, fg)
                except UnknownRow:
                    fuzz_rejected += 1
                else:
                    raise AssertionError(('Unknown foreground accepted', match, key.hex(), fg.hex()))
            else:
                program = decoder.lookup(key, fg)
                for tired in (False, True):
                    canvas_black = 134 if tired else 0
                    assert actual(program, fg, fine, tired) == reference(plans[pid], fg, fine, 176, tired)
                    fuzz_pixels += 1
        for _ in range(4096):
            key = struct.pack('<HHBBB', rng.randrange(513, 65536), rng.randrange(65536), rng.randrange(256), rng.randrange(256), rng.randrange(256))
            try:
                decoder.lookup(key)
            except UnknownRow:
                rejected += 1
            else:
                raise AssertionError('Invalid glyph accepted')
        checks.append(dict(match=match,normal_tired_pixel_rows=compared,invalid_inputs_rejected=rejected,
                           captured_row_observations=observed_rows,unique_captured_queries=len(captured_queries[match]),
                           metadata_fuzz_cases=foreground_fuzz_cases,metadata_fuzz_rejections=fuzz_rejected,metadata_fuzz_pixel_rows=fuzz_pixels,
                           metadata_fuzz_sprite_banks=sorted(foreground_banks),
                           executed_ROM_foreground_corpus=bool(captured_queries[match]),
                           random_cross_block_word_reads=4096,decoded_logical_bytes=len(logical),
                           block_loads=decoder.block_loads,physical_bytes_read=decoder.physical_reads))
        print('Packed row decoder', match, compared, 'pixel rows PASS', flush=True)
    for path in (Path(__file__), ROOT / 'tools/native_row_packed.py',
                 ROOT / 'tools/native_port_palette.py', ROOT / 'tools/fight_sprite_palette.py'):
        read(path)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
    result = dict(passed=True,component_only=True,host_decoder_only=True,runtime_integrated=False,
                  allocated=False,ship_eligible=False,frame_budget_verified=False,
                  caller_cache_bytes=1 << report['chunk_shift'],cases=checks,source_bindings=bindings)
    result['captured_fields'] = captured_fields
    result['captured_row_observations'] = sum(c['captured_row_observations'] for c in checks)
    assert result['captured_row_observations'] == dispatch_report['semantic_rows_checked']
    result['metadata_fuzz_is_new_ROM_gameplay_execution'] = False
    result['full_campaign_native_foreground_verified'] = False
    result['foreground_metadata_fuzz_all_profiles'] = args.foreground_fuzz_all
    result['known_native_foreground_palette_projection_failure_match'] = None
    (args.output / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
