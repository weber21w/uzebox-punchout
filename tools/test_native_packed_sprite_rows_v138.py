#!/usr/bin/env python3
"""Execute the compact data decoder, old drawing stencils and real PPU captures.

This proves a transport/compositor candidate, not its producer or raster timing.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import subprocess

from avr_tools import tool
from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
from capture_native_display import unpack, metadata
from extract_chr_graphics import read_ines
from native_independent_codec import decode
from native_independent_payloads import payloads
from native_mapper_reference import render
from packed_sprite_rows_v138 import pack_pixels, plane_tokens, sprites
from pose_avr_test_cpu import load, run
from test_native_mac_composite_rows import REGS

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'PO_NativePackedSpriteRows_Draw'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args();out = args.output.resolve();out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    prior = json.loads(bind(ROOT / 'build/native-public-core-graphics-verification-v137.json'))
    assert prior['passed']
    for name, h in prior['source_bindings'].items():bind(name, h)
    source = ROOT / 'src/NativePackedSpriteRows.s';header = ROOT / 'src/NativePackedSpriteRows.h'
    bind(source);bind(header)
    obj = out / 'rows.o';elf = out / 'rows.elf';binary = out / 'rows.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-x', 'assembler-with-cpp', '-c',
                    str(source), '-o', str(obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib',
                    '-Wl,--relax,--gc-sections,-e,' + ENTRY, str(obj), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    bind(obj);bind(elf);raw_code = bind(binary)
    assert len(raw_code) == 196
    program, symbols = load(elf)
    assert not any(name.startswith('__data_') and name == '__data_end' and symbols[name] != symbols['__data_start'] for name in symbols)
    base = bytearray((i * 17 + 31) & 255 for i in range(65536))
    base[0x5d:0x5f] = (4351).to_bytes(2, 'little')
    seed = 0x46913801;rng = random.Random(seed);counts = Counter();digest = hashlib.sha256();max_stack = 0
    clocks_by_count = {};record_hist = Counter();max_old_colors = 0;old_padding_writes = 0

    def execute(records, colors, row=None, target=0x900, source=0x600, palette=0x200,
                count=None, good=True):
        nonlocal max_stack
        assert len(colors) == 16 and len(records) % 5 == 0
        n = len(records) // 5 if count is None else count
        mem = bytearray(base)
        initial = bytes(row if row is not None else base[target:target + 263]);assert len(initial) == 263
        if target:mem[target:target + 263] = initial
        if source and records:mem[source:source + len(records)] = records
        if palette:mem[palette:palette + 16] = colors
        before = bytes(mem);expected = bytearray(initial);wanted = set()
        if good:
            assert n <= 32 and len(records) == n * 5
            for at in range(0, len(records), 5):
                x = records[at]
                for i in range(8):
                    token = records[at + 1 + i // 2] >> (4 * (i % 2)) & 15
                    if token:
                        expected[x + i] = colors[token];wanted.add(target + x + i)
        regs = {r: rng.randrange(256) for r in range(32)}
        regs.update({1: 0, 24: target & 255, 25: target >> 8, 22: source & 255, 23: source >> 8,
                     20: n, 18: palette & 255, 19: palette >> 8})
        final = {}
        _, clocks, _, writes, reads = run(program, symbols[ENTRY], mem, 0, 0, 0, 0,
            registers=regs, registers_out=final, hardware_stack=True, max_steps=10000,
            preserved_registers=(*range(2, 18), 28, 29))
        assert final[24] == int(good) and final[1] == 0
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        stack = {at for at in writes if 0x10fe <= at <= 0x10ff}
        max_stack = max(max_stack, 4352 - min(stack) if stack else 0)
        assert set(writes) == wanted | stack, ('write mask', n)
        assert all(0x10fe <= at <= 0x10ff or source <= at < source + len(records)
                   or palette <= at < palette + 16 for at in reads), ('unexpected read', reads)
        if good:
            assert mem[target:target + 263] == expected, ('pixels', n)
            assert clocks == (17 if n == 0 else 30 + 93 * n), (n, clocks)
            assert bool(stack) == bool(n)
            clocks_by_count[n] = clocks;record_hist[n] += 1
        else:
            assert not writes and not reads and bytes(mem) == before
        allowed = wanted | stack | {0x5d, 0x5e}
        guarded = bytearray(before)
        for at in allowed:guarded[at] = mem[at]
        assert mem == guarded, 'out-of-bounds mutation'
        digest.update(bytes((int(good), n)));digest.update(bytes(expected) if good else b'')
        return bytes(expected)

    colors = bytes((255, 0, 114, 183, 73, 255, 0, 40, 3, 27, 216, 160, 48, 98, 134, 199))
    # Execute a separately compiled caller against the public C declaration.
    shim = out / 'uzebox.h';shim.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;\n')
    caller = out / 'api.c';caller.write_text('#include "NativePackedSpriteRows.h"\n'
        'u8 api(void){return PO_NativePackedSpriteRows_Draw((u8*)0x900,(const u8*)0x600,8,(const u8*)0x200);}\n')
    caller_obj = out / 'api.o';caller_elf = out / 'api.elf'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-I' + str(out), '-I' + str(ROOT / 'src'),
                    '-c', str(caller), '-o', str(caller_obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--relax,-e,api',
                    str(caller_obj), str(obj), '-o', str(caller_elf)], check=True)
    for path in (shim, caller, caller_obj, caller_elf):bind(path)
    api_program, api_symbols = load(caller_elf);api_mem = bytearray(base)
    api_mem[0x200:0x210] = colors
    api_mem[0x600:0x628] = b''.join(pack_pixels(i * 8, [1] * 8) for i in range(8))
    api_final = {}
    run(api_program, api_symbols['api'], api_mem, 0, 0, 0, 0,
        registers_out=api_final, hardware_stack=True)
    assert api_final[24] == 1 and api_final[1] == 0 and api_mem[0x900:0x940] == bytes(64)
    assert api_mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
    counts['compiled_public_C_ABI_caller'] += 1
    for lo in range(256):
        for hi in range(256):
            pal = (lo ^ hi) >> 5 & 3;flip = bool((lo ^ hi) & 16)
            tokens = plane_tokens(lo, hi, pal, flip)
            execute(pack_pixels((lo * 17 + hi * 29) & 255, tokens), colors)
            counts['all65536_plane_pairs'] += 1
        if lo % 32 == 31:print('PASS plane pairs', (lo + 1) * 256, args.compiler, flush=True)
    for pair in range(256):
        for pal in range(4):
            for flip in (False, True):
                tokens = plane_tokens(pair, (pair << 1 | pair >> 7) & 255, pal, flip)
                execute(pack_pixels(pair, tokens), colors, target=0x8d3, source=0x6fd, palette=0x300)
                counts['all_palette_and_flip_variants'] += 1
    for n in range(33):
        for variant in range(4):
            data = b''.join(pack_pixels(rng.choice((0, 1, 7, 8, 239, 247, 248, 254, 255, rng.randrange(256))),
                          [0 if variant == 0 else 1 if variant == 1 else rng.randrange(16) for _ in range(8)]) for _ in range(n))
            execute(data, colors);counts['count_overlap_and_edge_cases'] += 1
    for n in range(33, 256):
        execute(b'', colors, count=n, good=False);counts['invalid_count_guards'] += 1
    for low in range(1, 256):
        execute(pack_pixels(255, [1] * 8), colors, palette=0x200 + low, good=False)
        counts['unaligned_palette_guards'] += 1
    for kwargs in ({'target': 0}, {'palette': 0}, {'source': 0}):
        execute(pack_pixels(0, [1] * 8), colors, good=False, **kwargs);counts['null_guards'] += 1
    execute(b'', colors, source=0);counts['empty_null_records'] += 1
    print('PASS exhaustive transport/ABI/guards', dict(counts), flush=True)

    # Execute every actual v122 physical draw recipe with four palettes, then
    # transport that exact opaque stencil through the new data decoder.
    gfx = ROOT / f'build/native-packed-graphics-{args.compiler}-v122'
    old_program, old_symbols = load(gfx / 'graphics.elf');flash = bind(gfx / 'graphics.bin').ljust(65536, b'\0')
    proof = json.loads(bind(gfx / 'validation.json'));assert proof['passed']
    recipes = set()
    for item in proof['image_cases']:
        match = item['match'];image = bind(gfx / f'fight-{match:02}.bin', item['sha256'])
        layout = json.loads(bind(gfx / f'fight-{match:02}.json'))
        seg = layout['native_row_lookup']['segments'][0];stream = image[seg['address']:seg['address'] + seg['bytes']]
        recipes.add(((int.from_bytes(stream[16:18], 'little'), 0),))
        for at, size, count in payloads(stream):
            for row in decode(stream[20 + at:20 + at + size], count):
                if row['draws']:recipes.add(tuple((pc, (x + 8) & 255) for pc, x in row['draws']))
    assert len(recipes) == 1530

    def drawing_registers(trial, x=0):
        regs = {r: rng.randrange(256) for r in range(32)}
        regs.update({r: c if trial < 2 else rng.randrange(256) for c, r in REGS.items()})
        regs.update({1: 0, 3: 0, 4: 0, 5: 9, 28: x & 255, 29: 9 + (x >> 8)})
        if trial == 1:regs[16] = 134
        return regs

    def compare_drawing(start, regs, category):
        nonlocal max_old_colors, old_padding_writes
        mem = bytearray(base);mem[0x100:0x200] = rng.randbytes(256)
        _, old_clocks, _, writes, _ = run(old_program, start, mem, 0, 0, 0, 0,
            registers=regs, flash=flash, hardware_stack=True, max_steps=2000)
        assert old_clocks == 77
        # The old ABI permits writes into its larger scratch row beyond the
        # 224 displayed body pixels. The new row ABI transports only visible
        # body pixels and preserves its own guard area; it does not reproduce
        # invisible writes into a different implementation's scratch padding.
        old_padding_writes += sum(0x9e0 <= at < 0xb00 for at in writes)
        points = {at - 0x900: mem[at] for at in writes if 0x900 <= at < 0x9e0}
        used = sorted(set(points.values()));assert len(used) <= 15
        max_old_colors = max(max_old_colors, len(used));indices = {v: i + 1 for i, v in enumerate(used)}
        lut = bytes([255, *used, *([0] * (15 - len(used)))])
        groups = sorted({x // 8 * 8 for x in points})
        packed = b''.join(pack_pixels(x, [indices[points[x + i]] if x + i in points else 0 for i in range(8)]) for x in groups)
        actual = execute(packed, lut)
        assert actual[:224] == mem[0x900:0x9e0]
        assert actual[224:] == base[0x9e0:0x900 + 263]
        counts[category] += 1

    for recipe in sorted(recipes):
        for trial in range(4):
            regs = drawing_registers(trial, recipe[0][1])
            if len(recipe) > 1:regs.update({24: recipe[1][0] & 255, 25: recipe[1][0] >> 8, 23: recipe[1][1]})
            compare_drawing(recipe[0][0] * 2, regs, 'complete_legacy_stencil_normal_tired_random')
    print('PASS all1530 linked graphics recipes x4', args.compiler, flush=True)
    relocation = json.loads(bind(gfx / 'relocations.json'))
    choices = json.loads(bind(ROOT / 'build/native-solo-mac-font-v71/choices.json'))
    for choice in choices:
        pc = choice['pc'] if choice['dual'] else relocation[str(choice['pc'])]
        for trial in range(4):
            regs = drawing_registers(trial, choice['x'])
            if choice['dual']:regs.update({24: pc & 255, 25: pc >> 8, 23: choice['x']})
            compare_drawing(old_symbols['PO_NativeSoloMac_Entry'] if choice['dual'] else pc * 2,
                            regs, 'all_Mac_choice_stencils_normal_tired_random')
    for function in json.loads(bind(ROOT / 'build/native-fight-edge-font-v74/functions.json')):
        for trial in range(4):
            compare_drawing(function['pc'] * 2, drawing_registers(trial), 'all_edge_stencils')
    ref_choices = json.loads(bind(ROOT / 'build/native-referee-font-v76/choices.json'))
    ref_models = json.loads(bind(ROOT / 'build/native-referee-representation-audit-v74/models.json'))
    for choice, model in zip(ref_choices, ref_models):
        if choice['spi']:continue
        for limit in range(65):
            skipped = sum(x - model['left'] >= limit for x, color in model['points'])
            bridge = old_symbols[f'po_native_referee_a_{skipped}'] if skipped < 3 else old_symbols['po_native_referee_a_generic']
            pc = choice['value'] + skipped
            for trial in range(2):
                regs = drawing_registers(trial, choice['x'])
                regs.update({24: pc & 255, 25: pc >> 8})
                if skipped >= 3:regs[23] = 2 * (skipped - 3)
                compare_drawing(bridge, regs, 'all_referee_clip_stencils_normal_tired')
        if choice['fine'] == 7:print('PASS referee clipping class', choice['class_id'], args.compiler, flush=True)
    assert sum(counts[key] for key in ('complete_legacy_stencil_normal_tired_random',
               'all_Mac_choice_stencils_normal_tired_random', 'all_edge_stencils',
               'all_referee_clip_stencils_normal_tired')) == 58280
    print('PASS complete58280 existing graphics stencil comparisons', args.compiler, flush=True)

    # Real committed display snapshots, both hardware heights, independently
    # resolved against the existing Mesen-checked full MMC2 rendering model.
    rom_path = ROOT / 'assets/punchout.nes';bind(rom_path);rom = read_ines(rom_path)
    captures = ROOT / 'build/native-roster-display-v54'
    capture = json.loads(bind(captures / 'validation.json'));assert capture['passed'] and capture['original_ROM_executed']
    assert not capture['post_entry_repairs'] and capture['committed_hardware_height']
    fixtures = [];height_counts = Counter();peak_selected = 0
    for match in range(14):
        case = next(c for c in capture['cases'] if c['match'] == match and c['profile'] == 'pressure')
        path = captures / case['snapshot_file'];bind(path, case['sha256']);snapshots = unpack(path)
        by_height = {}
        for i, snapshot in enumerate(snapshots):by_height.setdefault(16 if metadata(snapshot)['control'] & 32 else 8, []).append(i)
        for height, indices in sorted(by_height.items()):
            for index in sorted({indices[0], indices[-1]}):
                snapshot = snapshots[index];m = metadata(snapshot);oam = snapshot[2048:2304]
                assert not m['control'] & 8 and m['low_fd'] == 5 and m['high_fd'] == 0
                f = dict(ppu=snapshot[:2048], oam=oam, palette=snapshot[2304:2336], height=height,
                         low_fe=m['low_fe'], high_fe=m['high_fe'], scroll=m['top_scroll'],
                         bottom_scroll=m['bottom_scroll'], split_after_row=oam[0] + 2, mask=m['mask'])
                expected, trace = render(rom.chr_rom, f, prerender_dummy_override=True)
                prepared = {}
                def transfer(working, y, h, before):
                    packed, after, selected = sprites(rom.chr_rom, working, y, h, before,
                        m['low_fe'], m['high_fe'], trace['background'][y] if y < 240 else bytes(256), m['mask'])
                    prepared[y] = (packed, selected)
                    return after
                unchanged, _ = render(rom.chr_rom, f, prerender_dummy_override=True, sprite_transfer=transfer)
                assert unchanged == expected
                for y in range(8, 232):
                    packed, selected = prepared[y];assert len(packed) == len(selected) * 5 and len(selected) <= 8
                    peak_selected = max(peak_selected, len(selected))
                    background = trace['background'][y]
                    initial = bytes(f['palette'][v] if m['mask'] & 8 else f['palette'][0] for v in background) + bytes(7)
                    actual = execute(packed, f['palette'][16:32], row=initial)
                    assert actual[:256] == expected[y * 256:(y + 1) * 256], (match, index, height, y)
                    height_counts[height] += 1;counts['committed_ROM_snapshot_sprite_rows'] += 1
                fixtures.append(dict(match=match, snapshot=index, height=height, rows=224))
        print('PASS committed sprite snapshots', match, args.compiler, flush=True)
    assert set(height_counts) == {8, 16} and peak_selected == 8

    # Link the tiny leaf with the actual public API core, without the old font
    # objects. This is NOT a complete graphics replacement or application fit.
    control = ROOT / f'build/native-public-core-graphics-{args.compiler}-v137'
    command = json.loads(bind(control / 'public-core-command.json'))
    command = [arg.replace(str(control / 'public-core.map'), str(out / 'core-plus-decoder.map'))
                  .replace(str(control / 'public-core.elf'), str(out / 'core-plus-decoder.elf')) for arg in command]
    command[command.index('-lc'):command.index('-lc')] = ['-Wl,-u,' + ENTRY, str(obj)]
    (out / 'joint-command.json').write_text(json.dumps(command, indent=2) + '\n');bind(out / 'joint-command.json')
    result = subprocess.run(command, capture_output=True, text=True)
    (out / 'joint-link.log').write_text(result.stdout + result.stderr);bind(out / 'joint-link.log')
    assert result.returncode == 0, result.stderr
    linked = out / 'core-plus-decoder.elf';bind(linked);bind(out / 'core-plus-decoder.map')
    joint_sections = map_sections(out / 'core-plus-decoder.map');joint_bytes = sum(s['bytes'] for s in joint_sections)
    assert {s['name'] for s in joint_sections} == {'.text', '.data'} and joint_bytes < 61440
    _, joint_symbols = load(linked);section = elf_sections(linked.read_bytes())['.text']
    at = joint_symbols[ENTRY] - section[0];assert section[1][at:at + len(raw_code)] == raw_code
    for name in ('PO_Init', 'PO_StartMatch', 'PO_SetInput', 'PO_Frame', 'PO_Input_Poll', 'PO_MacSequence_Frame'):
        assert name in joint_symbols
    for name in ('test_native_packed_sprite_rows_v138.py', 'packed_sprite_rows_v138.py',
                 'pose_avr_test_cpu.py', 'capture_native_display.py', 'native_mapper_reference.py',
                 'extract_chr_graphics.py', 'native_independent_codec.py', 'native_independent_payloads.py',
                 'test_native_mac_composite_rows.py', 'avr_tools.py'):
        bind(ROOT / 'tools' / name)
    for path, expected_hash in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected_hash, path
    value = dict(passed=True, component_only=True, compiler=args.compiler, decoder_flash_bytes=len(raw_code),
                 all_decoder_code_in_ASM=True, decoder_static_SRAM_bytes=0, decoder_stack_bytes=max_stack,
                 compiled_public_header_C_ABI_caller_executed=True,
                 caller_row_bytes=263, caller_palette_bytes=16, palette_alignment=256, record_bytes=5,
                 maximum_records=32, sprite_record_bound=8, maximum_sprite_wire_bytes_including_count=41,
                 exact_cycles_by_record_count=clocks_by_count, transparent_and_opaque_cycle_paths_equal=True,
                 no_palette_anchor_globals_or_SPI_access=True, exact_pixels_write_masks_ABI_stack_and_bounds=True,
                 seed=seed, cases=dict(counts), result_sha256=digest.hexdigest(),
                 old_graphics_recipes=len(recipes), old_graphics_maximum_distinct_opaque_colors=max_old_colors,
                 all58280_existing_graphics_draw_stencils_visible_pixels_compared=True,
                 old_larger_scratch_padding_writes_not_reproduced=old_padding_writes,
                 old77_clock_slot_ABI_preserved=False, new_decoder_write_masks_exact_to_its_records=True,
                 committed_ROM_snapshot_fixtures=fixtures, committed_height_row_counts=dict(height_counts),
                 original_CHR_and_snapshots_unchanged=True, inherited_executed_ROM_captures=True,
                 new_original_ROM_execution=False, Mesen_checked_model_prerender_override_profile=True,
                 independent_Python_packet_producer_only=True, packet_producer_in_AVR=False,
                 core_plus_decoder_flash_bytes=joint_bytes, core_plus_decoder_sections=joint_sections,
                 linked_decoder_bytes_exact=True, old_graphics_sections_excluded_from_this_joint_link=True,
                 complete_graphics_replacement_verified=False, full_image_layout_verified=False,
                 full_application_fit_verified=False, physical_video_timing_verified=False,
                 full_line_background_SPI_audio_sync_budget_verified=False, whole_bout_pacing_verified=False,
                 field469_verified=False, perfect_Mac_mechanics_verified=False,
                 production_selected=False, runtime_integrated=False, ship_eligible=False,
                 goal_complete=False, new_release=False, release_sha256=prior['release_sha256'], source_bindings=bindings)
    assert max_stack == 2
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
    print('PASS packed sprite decoder', args.compiler, sum(counts.values()), 'cases;',
          len(raw_code), 'flash bytes;', clocks_by_count[8], 'cycles/eight records;', joint_bytes, 'core+decoder bytes', flush=True)


if __name__ == '__main__':main()
