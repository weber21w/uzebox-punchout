#!/usr/bin/env python3
"""Execute ordered CHR addressing/MMC2 and selected-ROM sprite pixel seams.

ROM byte reads, bitplane expansion and priority masking remain host work.
This is not a live packet producer, full-frame CPU proof or new game release.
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
from native_mapper_reference import selected_sprites, trigger, render
from packed_sprite_rows_v138 import plane_tokens, pack_pixels
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
PLAN = 'PO_NativeSpriteFetch_Plan'
PRE = 'PO_NativeSpriteFetch_PreRender'
BUILD = 'PO_NativeOamSchedule_Build'
LINE = 'PO_NativeOamSchedule_Line'
DRAW = 'PO_NativePackedSpriteRows_Draw'


def oracle(oam, indices, y, height, state, banks, table8=0, pre=False):
    output = bytearray(); addresses = []
    for i in indices:
        sy, tile, attr, x = oam[4 * i:4 * i + 4]
        if pre:
            row = (height + sy if attr & 128 else 255 - sy) & 255
        else:
            assert sy < y and y - sy - 1 < height
            row = y - sy - 1
            if attr & 128: row = height - 1 - row
        table = tile & 1 if height == 16 else table8
        if pre:
            address = table * 4096 + ((tile & 254) if height == 16 else tile) * 16 + row
            if height == 16 and row >= 8: address += 8
            phases = (address, address + 8)
        else:
            number = (tile & 254) + row // 8 if height == 16 else tile
            bank = banks[table * 2 + ((state >> table) & 1)]
            physical = bank * 4096 + number * 16 + row % 8
            output += bytes((attr, x)) + physical.to_bytes(3, 'little')
            phases = (table * 4096 + number * 16 + row % 8 + 8,)
        for address in phases:
            addresses.append(address)
            value = trigger(address)
            if value is not None:
                bit = 1 if address & 4096 else 0
                state = (state & ~(1 << bit)) | (value << bit)
    if height == 16 and len(indices) < 8 and (pre or y): state |= 2
    return bytes(output), state, addresses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    args = parser.parse_args(); out = ROOT / f'build/native-sprite-fetch-{args.compiler}-v147'
    out.mkdir(exist_ok=True); output = out / 'validation.json'
    output.write_text('{"passed":false,"ship_eligible":false}\n'); bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve(); raw = path.read_bytes(); sha = hashlib.sha256(raw).hexdigest()
        assert expected is None or sha == expected, path
        assert bindings.get(str(path), sha) == sha, path
        bindings[str(path)] = sha
        return raw

    previous = json.loads(bind(ROOT / 'build/native-oam-schedule-verification-v146.json')); assert previous['passed']
    source = ROOT / 'src/NativeSpriteFetch.s'; header = ROOT / 'src/NativeSpriteFetch.h'
    obj = out / 'fetch.o'; elf = out / 'fetch.elf'; binary = out / 'fetch.bin'
    bind(source); bind(header)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-x', 'assembler-with-cpp', '-c', str(source), '-o', str(obj)], check=True)
    schedule = ROOT / f'build/native-oam-schedule-{args.compiler}-v146/schedule.o'; bind(schedule)
    draw_source = ROOT / 'src/NativePackedSpriteRows.s'; bind(draw_source)
    draw_obj = out / 'draw.o'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-x', 'assembler-with-cpp', '-c', str(draw_source), '-o', str(draw_obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--relax,--gc-sections,-e,' + PLAN + ',-u,' + PRE + ',-u,' + BUILD + ',-u,' + LINE + ',-u,' + DRAW,
                    str(obj), str(schedule), str(draw_obj), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    for p in (obj, draw_obj, elf, binary): bind(p)
    program, names = load(elf); seed = 0x46914701
    rng = random.Random(seed); regs_rng = random.Random(seed ^ 0xaba)
    base = bytearray((i * 37 + 19) & 255 for i in range(65536)); base[0x5d:0x5f] = (4351).to_bytes(2, 'little')
    counts = Counter(); normal_hist = Counter(); pre_hist = Counter(); digest = hashlib.sha256(); peak_stack = 0

    def execute(oam, indices, y, height, state, banks, table8=0, pre=False,
                memory=None, index_at=0x800, target_program=program, target_names=names):
        nonlocal peak_stack
        expected, after, addresses = oracle(oam, indices, y, height, state, banks, table8, pre)
        mem = bytearray(base) if memory is None else memory
        if memory is None: mem[0x900:0xa00] = oam
        else: assert mem[0x900:0xa00] == oam
        if memory is None: mem[index_at:index_at + len(indices)] = bytes(indices)
        else: assert mem[index_at:index_at + len(indices)] == bytes(indices)
        mem[0x600:0x60f] = b'\x00\x09' + index_at.to_bytes(2, 'little') + b'\x00\x07' + bytes((len(indices), y, height, state, *banks, table8))
        before = bytes(mem); final = {}
        regs = {r: regs_rng.randrange(256) for r in range(32)}; regs.update({1: 0, 24: 0, 25: 6})
        result, clocks, _, writes, reads = run(target_program, target_names[PRE if pre else PLAN], mem, 0, 0, 0, 0,
            registers=regs, registers_out=final, hardware_stack=True, max_steps=10000)
        assert result == after and final[1] == 0
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        stack = {at for at in writes if 0x10f7 <= at < 0x1100}
        peak_stack = max(peak_stack, 4352 - min(stack) if stack else 0)
        wanted = set(range(0x700, 0x700 + len(expected)))
        assert set(writes) == wanted | stack
        readable = set(range(0x600, 0x60f)) | set(range(index_at, index_at + len(indices)))
        readable.update(0x900 + 4 * i + j for i in indices for j in range(4))
        assert set(reads) <= readable | stack
        assert mem[0x700:0x700 + len(expected)] == expected
        guarded = bytearray(before)
        for at in wanted | stack: guarded[at] = mem[at]
        assert mem == guarded
        (pre_hist if pre else normal_hist)[clocks] += 1
        digest.update(bytes((int(pre), len(indices), y, height, state, table8, *banks)))
        digest.update(bytes(indices)); digest.update(expected); digest.update(bytes((after,)))
        return expected, after, clocks

    # Every tile, row, V flip, latch state and8x8 table. Bank rotations cover
    # all32 banks while keeping the four input registers distinct.
    for height in (8, 16):
        for table8 in (range(2) if height == 8 else (0,)):
            for tile in range(256):
                for row in range(height):
                    for flip in (0, 128):
                        for state in range(4):
                            oam = bytearray([255]) * 256
                            oam[:4] = bytes((32, tile, flip | 3 | 64 | 32, (tile + row) & 255))
                            banks = [(tile + row + k * 7) % 32 for k in range(4)]
                            execute(oam, [0], 33 + row, height, state, banks, table8)
                            counts['all_normal_tiles_rows_flips_latches'] += 1
                if tile % 64 == 63: print('PASS normal tiles', height, table8, tile + 1, args.compiler, flush=True)
    # Complete stale-Y224..255/tile/current-height/V-flip/latch matrix. It
    # includes previous-height mismatches and FF-filled stale boundary bytes.
    for sy in range(224, 256):
        for height in (8, 16):
            for table8 in (range(2) if height == 8 else (0,)):
                for tile in range(256):
                    for flip in (0, 128):
                        for state in range(4):
                            oam = bytearray([255]) * 256; oam[:4] = bytes((sy, tile, flip, 255))
                            execute(oam, [0], 255, height, state, [1, 9, 17, 25], table8, True)
                            counts['all_stale_Y_tiles_flips_latches'] += 1
        if sy % 4 == 3: print('PASS stale Y', sy, args.compiler, flush=True)
    for i in range(2048):
        height = (8, 16)[i % 2]; y = rng.randrange(1, 241); count = rng.randrange(9)
        indices = sorted(rng.sample(range(64), count)); oam = bytearray(rng.randbytes(256))
        for index in indices:
            oam[4 * index] = max(0, y - rng.randrange(1, min(height, y) + 1))
            oam[4 * index + 1] = rng.choice((252, 253, 254, 255, rng.randrange(256)))
        execute(oam, indices, y, height, rng.randrange(4), [rng.randrange(32) for _ in range(4)], i % 2)
        counts['ordered_random_trigger_chains'] += 1
    for y in range(241):
        for height in (8, 16):
            for state in range(4):
                execute(bytes(256), [], y, height, state, [0, 7, 16, 31])
                counts['all_empty_rows_latches'] += 1

    def reject(changes=None, indices=(0,), pre=False, null_job=False, oam=None, prefix=b''):
        mem = bytearray(base)
        mem[0x900:0xa00] = oam if oam is not None else bytes((0, 254, 0, 255)) + bytes([255]) * 252
        mem[0x800:0x800 + len(indices)] = bytes(indices)
        job = bytearray(b'\x00\x09\x00\x08\x00\x07' + bytes((len(indices), 1, 8, 3, 5, 7, 0, 31, 0)))
        for offset, value in (changes or {}).items(): job[offset] = value
        mem[0x600:0x60f] = job; before = bytes(mem); final = {}
        result, _, _, writes, reads = run(program, names[PRE if pre else PLAN], mem, 0, 0, 0, 0,
            registers={24: 0, 25: 0 if null_job else 6}, registers_out=final, hardware_stack=True)
        assert result == 255 and final[1] == 0
        stack = {at for at in writes if 0x10f7 <= at < 0x1100}
        wanted = set(range(0x700, 0x700 + len(prefix)))
        assert set(writes) == stack | wanted
        assert set(reads) <= set(range(0x600, 0x60f)) | set(range(0x800, 0x800 + len(indices))) | set(range(0x900, 0xa00)) | stack
        assert mem[0x700:0x700 + len(prefix)] == prefix
        guarded = bytearray(before)
        for at in stack | wanted: guarded[at] = mem[at]
        assert mem == guarded and mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        counts['argument_and_partial_failure_guards'] += 1

    reject(null_job=True)
    for height in set(range(256)) - {8, 16}: reject({8: height})
    for state in range(4, 256): reject({9: state})
    for count in range(9, 256): reject({6: count})
    for y in range(241, 256): reject({7: y})
    for table in range(2, 256): reject({14: table})
    for offset in (0, 2, 4): reject({offset: 0, offset + 1: 0})
    for index in range(64, 256): reject(indices=(index,))
    reject({7: 0})
    reject(oam=bytes([255]) * 256)
    reject({7: 17}, oam=bytes((0, 254, 0, 255)) + bytes([255]) * 252)
    partial_oam = bytes((0, 254, 0, 255)) + bytes([255]) * 252
    prefix, _, _ = oracle(partial_oam, [0], 1, 8, 3, [5, 7, 0, 31])
    reject(indices=(0, 255), prefix=prefix)
    reject({0: 0, 1: 0}, pre=True)
    reject({2: 0, 3: 0}, pre=True)

    # Expose an extra prerender callback in a derived TEST reference. The
    # unchanged original model remains the independent image oracle.
    ref_source = bind(ROOT / 'tools/native_mapper_reference.py').decode()
    ref_source = ref_source.replace('sprite_transfer=None):', 'sprite_transfer=None,prerender_transfer=None):')
    needle = '        stale_sprite_phase([] if prerender_dummy_override else stale)\n'
    assert ref_source.count(needle) == 1
    replacement = ('        before_prerender=low|(high<<1)\n' + needle
        + '        if prerender_transfer is not None:\n'
        + '            value=prerender_transfer(oam,height,before_prerender,[] if prerender_dummy_override else stale)\n'
        + '            assert value==low|(high<<1)\n'
        + '            low,high=value&1,value>>1\n')
    ref_source = ref_source.replace(needle, replacement)
    path = out / 'adapter_reference.py'; path.write_text(ref_source); bind(path)
    namespace = {}; exec(compile(ref_source, str(path), 'exec'), namespace)
    adapter_render = namespace['render']
    rom = read_ines(ROOT / 'assets/punchout.nes'); bind(ROOT / 'assets/punchout.nes')
    fixture_source = json.loads(bind(ROOT / f'build/native-oam-schedule-{args.compiler}-v146/validation.json'))
    captures = ROOT / 'build/native-roster-display-v54'; capture = json.loads(bind(captures / 'validation.json'))
    timings = []; fixtures = []
    for fixture in fixture_source['committed_fixtures']:
        case = next(c for c in capture['cases'] if c['match'] == fixture['match'] and c['profile'] == 'pressure')
        path = captures / case['snapshot_file']; bind(path, case['sha256'])
        snapshot = unpack(path)[fixture['index']]; m = metadata(snapshot); oam = snapshot[2048:2304]
        height = fixture['height']; assert not m['control'] & 8
        f = dict(ppu=snapshot[:2048], oam=oam, palette=snapshot[2304:2336], height=height,
            low_fe=m['low_fe'], high_fe=m['high_fe'], scroll=m['top_scroll'], bottom_scroll=m['bottom_scroll'],
            split_after_row=oam[0] + 2, mask=m['mask'])
        expected_image, _ = render(rom.chr_rom, f)
        memory = bytearray(base); memory[0x900:0xa00] = oam
        prepared = {}; field_cost = []; current = None

        def pre_transfer(working, h, before, stale):
            _, after, cost = execute(working, stale, 0, h, before, [5, m['low_fe'], 0, m['high_fe']], pre=True)
            counts['committed_prerender_transfers'] += 1
            return after

        def transfer(working, y, h, before):
            nonlocal current
            if y == 1:
                result, cost, _, _, _ = run(program, names[BUILD], memory, 0, 0, 0, 0, hardware_stack=True,
                    registers={24: 0, 25: 4, 22: 0, 23: 9, 20: h})
                assert result == 1
                current = dict(selection=cost, planning=0, selected=0); field_cost.append(current)
            result, cost, _, _, _ = run(program, names[LINE], memory, 0, 0, 0, 0, hardware_stack=True,
                registers={24: 0, 25: 4, 22: y})
            indices = list(memory[0x40e:0x40e + result]); assert indices == selected_sprites(working, y, h)
            records, after, fetch_cost = execute(working, indices, y, h, before,
                [5, m['low_fe'], 0, m['high_fe']], memory=memory, index_at=0x40e)
            current['selection'] += cost; current['planning'] += fetch_cost; current['selected'] += result
            prepared[y] = records
            counts['committed_normal_transfers'] += 1
            return after

        image, trace = adapter_render(rom.chr_rom, f, sprite_transfer=transfer, prerender_transfer=pre_transfer)
        assert image == expected_image
        for y in range(8, 232):
            background = trace['background'][y]
            initial = bytes(f['palette'][v] if m['mask'] & 8 else f['palette'][0] for v in background) + bytes(7)
            claimed = bytearray(256); packed = bytearray(); records = prepared[y]
            for at in range(0, len(records), 5):
                attr, x = records[at:at + 2]; address = int.from_bytes(records[at + 2:at + 5], 'little')
                tokens = plane_tokens(rom.chr_rom[address], rom.chr_rom[address + 8], attr & 3, bool(attr & 64))
                for dx, token in enumerate(tokens):
                    px = x + dx
                    if px >= 256 or not token or claimed[px]: tokens[dx] = 0; continue
                    claimed[px] = 1
                    if not m['mask'] & 16 or attr & 32 and m['mask'] & 8 and background[px] & 3: tokens[dx] = 0
                packed.extend(pack_pixels(x, tokens))
            mem = bytearray(base); mem[0xc00:0xd07] = initial
            mem[0xa00:0xa00 + len(packed)] = packed; mem[0xb00:0xb10] = f['palette'][16:32]
            result, _, _, _, _ = run(program, names[DRAW], mem, 0, 0, 0, 0, hardware_stack=True,
                registers={24: 0, 25: 12, 22: 0, 23: 10, 20: len(packed) // 5, 18: 0, 19: 11})
            assert result == 1 and mem[0xc00:0xd00] == expected_image[y * 256:(y + 1) * 256]
            counts['committed_sprite_pixel_rows'] += 1
        fixtures.append(fixture); timings.append(dict(fixture=fixture, fields=field_cost))
        print('PASS ROM sprite address/pixel seam', fixture['match'], fixture['index'], args.compiler, flush=True)

    # Actual public C struct offsets and both functions, including a consumer.
    shim = out / 'uzebox.h'; shim.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;\n')
    caller = out / 'api.c'; caller.write_text('#include "NativeSpriteFetch.h"\n#include <stddef.h>\n'
        '_Static_assert(sizeof(PO_NativeSpriteFetchJob)==15,"job ABI");\n'
        '_Static_assert(offsetof(PO_NativeSpriteFetchJob,table8)==14,"table ABI");\n'
        'u8 api(void){const PO_NativeSpriteFetchJob *p=(const PO_NativeSpriteFetchJob*)0x600;'
        'if(PO_NativeSpriteFetch_Plan(p)==255)return 255;return PO_NativeSpriteFetch_PreRender(p);}\n')
    caller_obj = out / 'api.o'; caller_elf = out / 'api.elf'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-I' + str(out), '-I' + str(ROOT / 'src'), '-c', str(caller), '-o', str(caller_obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--relax,--gc-sections,-e,api', str(caller_obj), str(obj), '-o', str(caller_elf)], check=True)
    for p in (shim, caller, caller_obj, caller_elf): bind(p)
    api_program, api_names = load(caller_elf); mem = bytearray(base); oam = bytearray([255]) * 256
    oam[:4] = bytes((239, 253, 128, 255)); mem[0x900:0xa00] = oam; mem[0x800] = 0
    mem[0x600:0x60f] = b'\x00\x09\x00\x08\x00\x07' + bytes((1, 240, 16, 3, 5, 7, 0, 31, 0))
    want, _, _ = oracle(oam, [0], 240, 16, 3, [5, 7, 0, 31]); _, after, _ = oracle(oam, [0], 0, 16, 3, [5, 7, 0, 31], pre=True)
    result, _, _, writes, _ = run(api_program, api_names['api'], mem, 0, 0, 0, 0, hardware_stack=True)
    assert result == after and mem[0x700:0x705] == want and mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
    api_stack = {at for at in writes if 0x10f0 <= at < 0x1100}
    api_peak_stack = 4352 - min(api_stack)
    counts['compiled_public_C_caller'] += 1

    # Keep every previous component. Record the REAL application fit, then
    # use a separately labelled hardware64KiB diagnostic link for relocation.
    parent = ROOT / f'build/native-oam-schedule-{args.compiler}-v146'
    command = json.loads(bind(parent / 'joint-command.json'))
    joint_map = out / 'strict.map'; joint_elf = out / 'strict.elf'
    command = [x.replace(str(parent / 'joint.map'), str(joint_map)) for x in command]; command[-1] = str(joint_elf)
    command[-2:-2] = [str(obj), '-Wl,-u,' + PLAN + ',-u,' + PRE]
    path = out / 'strict-command.json'; path.write_text(json.dumps(command, indent=2) + '\n'); bind(path)
    for value in command:
        if value.endswith('.o'): bind(value)
    result = subprocess.run(command, capture_output=True, text=True)
    path = out / 'strict-link.log'; path.write_text(result.stdout + result.stderr); bind(path); bind(joint_map)
    sections = map_sections(joint_map); allocated = sum(s['bytes'] for s in sections)
    fit = result.returncode == 0
    if fit: assert allocated <= 61440; bind(joint_elf)
    else: assert allocated > 61440 and not joint_elf.exists() and 'overflowed' in result.stderr
    diagnostic = not fit
    if diagnostic:
        diagnostic_elf = out / 'diagnostic64.elf'; diagnostic_map = out / 'diagnostic64.map'
        diagnostic_command = [x.replace(str(joint_map), str(diagnostic_map)).replace('__TEXT_REGION_LENGTH__=61440', '__TEXT_REGION_LENGTH__=65536') for x in command]
        diagnostic_command[-1] = str(diagnostic_elf)
        path = out / 'diagnostic64-command.json'; path.write_text(json.dumps(diagnostic_command, indent=2) + '\n'); bind(path)
        subprocess.run(diagnostic_command, check=True, capture_output=True)
        bind(diagnostic_elf); bind(diagnostic_map)
        assert max(s['load_address'] + s['bytes'] for s in map_sections(diagnostic_map)) <= 65536
        test_elf = diagnostic_elf
    else: test_elf = joint_elf
    relocated_program, relocated_names = load(test_elf)
    for fixture in fixtures:
        c = next(c for c in capture['cases'] if c['match'] == fixture['match'] and c['profile'] == 'pressure')
        oam = unpack(captures / c['snapshot_file'])[fixture['index']][2048:2304]
        h = fixture['height']
        # These are functional relocation checks; the larger hardware link is
        # deliberately not evidence of application-region fit.
        for state in range(4):
            for y in (8, 64, 128, 223, 240):
                execute(oam, selected_sprites(oam, y, h), y, h, state, [5, 7, 0, 31],
                        target_program=relocated_program, target_names=relocated_names)
                counts['relocated_normal_cases'] += 1
            execute(oam, selected_sprites(oam, 240, h), 0, h, state, [5, 7, 0, 31], pre=True,
                    target_program=relocated_program, target_names=relocated_names)
            counts['relocated_prerender_cases'] += 1
    for name in (Path(__file__).name, 'native_mapper_reference.py', 'packed_sprite_rows_v138.py', 'capture_native_display.py',
                 'extract_chr_graphics.py', 'pose_avr_test_cpu.py', 'avr_tools.py'):
        bind(ROOT / 'tools' / name)
    sections_obj = elf_sections(bind(obj))
    assert all(not sections_obj.get(k, (0, b''))[1] for k in ('.data', '.bss', '.noinit', '.eeprom'))
    for path, sha in bindings.items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha, path
    value = dict(passed=True, component_only=True, compiler=args.compiler, seed=seed, cases=dict(counts),
        fetch_code_bytes=len(sections_obj['.text.PO_NativeSpriteFetch'][1]), static_SRAM_bytes=0,
        normal_cycle_histogram=dict(sorted(normal_hist.items())), prerender_cycle_histogram=dict(sorted(pre_hist.items())),
        peak_leaf_stack_bytes=peak_stack, compiled_C_peak_stack_bytes=api_peak_stack,
        normal_max_cycles=max(normal_hist), prerender_max_cycles=max(pre_hist),
        committed_fixtures=fixtures, metadata_field_timings=timings, result_sha256=digest.hexdigest(),
        normal_pretrigger_banks_and_ordered_latches_verified=True, stale_prerender_both_planes_verified=True,
        empty8x16_FE_effect_verified=True, all32_banks_and_both8x8_tables_verified=True,
        actual_schedule_cache_consumed=True, original_ROM_CHR_sprite_pixels_verified=True,
        host_CHR_reads_plane_decode_and_priority=True, live_AVR_pattern_data_fetch=False,
        strict_component_link_passed=fit, allocated_flash_bytes=allocated, excess_over61440=max(0, allocated - 61440),
        diagnostic64KiB_link=diagnostic, full_application_fit_verified=False, full_frame_graphics_verified=False,
        whole_bout_pacing_verified=False, field469_verified=False, new_original_ROM_execution=False,
        production_selected=False, ship_eligible=False, goal_complete=False, source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS sprite fetch', args.compiler, dict(counts), 'flash', allocated, 'strictFit', fit, flush=True)


if __name__ == '__main__': main()
