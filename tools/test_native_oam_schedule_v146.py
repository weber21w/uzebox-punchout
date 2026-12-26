#!/usr/bin/env python3
"""Execute sorted all64 first-eight selection against independent OAM rules."""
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
from native_mapper_reference import selected_sprites
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
BUILD = 'PO_NativeOamSchedule_Build'
LINE = 'PO_NativeOamSchedule_Line'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    args = parser.parse_args()
    out = ROOT / f'build/native-oam-schedule-{args.compiler}-v146'
    out.mkdir(exist_ok=True)
    output = out / 'validation.json'; output.write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve(); raw = path.read_bytes(); sha = hashlib.sha256(raw).hexdigest()
        assert expected is None or sha == expected, path
        assert bindings.get(str(path), sha) == sha, path
        bindings[str(path)] = sha
        return raw

    previous = json.loads(bind(ROOT / 'build/native-packed-glyph-cases-verification-v145.json'))
    assert previous['passed']
    source = ROOT / 'src/NativeOamSchedule.s'; header = ROOT / 'src/NativeOamSchedule.h'
    bind(source); bind(header)
    obj = out / 'schedule.o'; elf = out / 'schedule.elf'; binary = out / 'schedule.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-x', 'assembler-with-cpp', '-c',
                    str(source), '-o', str(obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib',
                    '-Wl,--relax,--gc-sections,-e,' + BUILD + ',-u,' + LINE,
                    str(obj), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    for p in (obj, elf, binary): bind(p)
    program, names = load(elf)
    seed = 0x46914601; rng = random.Random(seed); register_rng = random.Random(seed ^ 0xaba)
    base = bytearray((i * 37 + 19) & 255 for i in range(65536))
    base[0x5d:0x5f] = (4351).to_bytes(2, 'little')
    counts = Counter(); build_hist = Counter(); line_hist = Counter(); max_stack = 0
    digest = hashlib.sha256(); timings = []; total_rows = 0

    def call(which, mem, regs, wanted, readable, expected, good, stack_limit,
             target_program=program, target_names=names):
        nonlocal max_stack
        before = bytes(mem); final = {}
        registers = {r: register_rng.randrange(256) for r in range(32)}
        registers.update({1: 0, **regs})
        result, clocks, _, writes, reads = run(target_program, target_names[which], mem, 0, 0, 0, 0,
            registers=registers, registers_out=final, hardware_stack=True, max_steps=200000)
        assert result == good and final[1] == 0, (which, result, good)
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        stack = {at for at in writes if 4352 - stack_limit <= at < 4352}
        max_stack = max(max_stack, 4352 - min(stack) if stack else 0)
        assert set(writes) == set(wanted) | stack, (which, 'write bounds', set(writes) ^ (set(wanted) | stack))
        assert set(reads) <= set(readable) | stack, (which, 'read bounds', set(reads) - set(readable) - stack)
        for at, value in expected.items(): assert mem[at] == value, (which, hex(at), mem[at], value)
        guarded = bytearray(before)
        for at in set(wanted) | stack: guarded[at] = mem[at]
        assert mem == guarded, (which, 'whole-memory guard')
        return clocks

    def build(oam, height, state=0x600, source_at=0x900, target_program=program, target_names=names):
        assert len(oam) == 256 and height in (8, 16)
        mem = bytearray(base); mem[source_at:source_at + 256] = oam
        pairs = sorted((oam[4 * i], i) for i in range(64) if oam[4 * i] < 240)
        raw = bytes(x for pair in pairs for x in pair)
        next_event = pairs[0][0] + 1 if pairs else 241
        head = bytes(8) + bytes((len(pairs), 0, 0, height, 0, 1)) + bytes([255]) * 8 + bytes((0, next_event))
        expected = {state + i: v for i, v in enumerate(head + raw)}
        clocks = call(BUILD, mem, {24: state & 255, 25: state >> 8, 22: source_at & 255,
            23: source_at >> 8, 20: height}, expected,
            set(range(state, state + 24 + 2 * len(pairs))) | {source_at + 4 * i for i in range(64)},
            expected, 1, 2, target_program, target_names)
        build_hist[clocks] += 1; counts['builds'] += 1
        digest.update(oam + bytes((height,)))
        return mem, pairs, clocks

    def line(mem, oam, height, pairs, y, state=0x600, dest=0x800,
             target_program=program, target_names=names):
        nonlocal total_rows
        selected = selected_sprites(oam, y, height)
        wanted_active = bytearray(8)
        for i in range(64):
            if oam[4 * i] < y <= oam[4 * i] + height: wanted_active[i // 8] |= 1 << (i % 8)
        starts = sum(sy < y for sy, _ in pairs)
        ends = sum(sy < max(0, y - height) for sy, _ in pairs)
        old_start = mem[state + 9]; old_end = mem[state + 10]
        cached = y < mem[state + 23]
        touched = {state + i // 8 for _, i in pairs[old_start:starts] + pairs[old_end:ends]}
        expected = {state + i: v for i, v in enumerate(wanted_active)}
        expected.update({state + 9: starts, state + 10: ends, state + 12: y})
        expected.update({state + 14 + i: v for i, v in enumerate(selected + [255] * (8 - len(selected)))})
        next_event = min([241] + [sy + 1 for sy, _ in pairs if sy + 1 > y]
            + [sy + 1 + height for sy, _ in pairs if y < sy + 1 + height <= 240])
        expected.update({state + 22: len(selected), state + 23: next_event})
        writes = {state + 12} if cached else touched | {state + 9, state + 10, state + 12} | set(range(state + 14, state + 24))
        clocks = call(LINE, mem, {24: state & 255, 25: state >> 8, 22: y,
            20: dest & 255, 21: dest >> 8}, writes, range(state, state + 24 + 2 * len(pairs)), expected,
            len(selected), 2, target_program, target_names)
        line_hist[clocks] += 1; counts['valid_lines'] += 1; total_rows += 1
        counts['cached_lines' if cached else 'event_lines'] += 1
        digest.update(bytes((y, len(selected), *selected)))
        return clocks

    # A fair flat-scan baseline performs selection/output only, with no MMC2
    # or pixels. It is a benchmark fixture, not a production alternative.
    ref_source = out / 'flat.c'
    ref_source.write_text('#include <stdint.h>\ntypedef uint8_t u8;\n'
        'u8 flat(const u8 *oam,u8 y,u8 h,u8 *out){u8 n=0;'
        'for(u8 i=0;i<64;++i){u8 sy=oam[(uint16_t)i*4];'
        'if(sy<y && (u8)(y-sy-1)<h){out[n++]=i;if(n==8)break;}}'
        'for(u8 i=n;i<8;++i)out[i]=255;return n;}\n')
    ref_obj = out / 'flat.o'; ref_elf = out / 'flat.elf'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-ffreestanding', '-fno-builtin',
                    '-c', str(ref_source), '-o', str(ref_obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--relax,--gc-sections,-e,flat',
                    str(ref_obj), '-lc', '-lgcc', '-o', str(ref_elf)], check=True)
    for p in (ref_source, ref_obj, ref_elf): bind(p)
    ref_program, ref_names = load(ref_elf)

    def field(oam, height, label, baseline=False, detail=None, target_program=program, target_names=names):
        state = 0x5ef if counts['fields'] % 2 else 0x600
        dest = 0x7fd if counts['fields'] % 2 else 0x800
        source_at = 0x9b3 if counts['fields'] % 2 else 0x900
        mem, pairs, cost = build(oam, height, state, source_at, target_program, target_names)
        scheduled = cost; reference = 0
        for y in range(241):
            scheduled += line(mem, oam, height, pairs, y, state, dest, target_program, target_names)
            if baseline:
                expected = selected_sprites(oam, y, height)
                values = {dest + i: v for i, v in enumerate(expected + [255] * (8 - len(expected)))}
                reference += call('flat', mem, {24: source_at & 255, 25: source_at >> 8,
                    22: y, 20: height, 18: dest & 255, 19: dest >> 8}, values,
                    {source_at + 4 * i for i in range(64)}, values, len(expected), 32,
                    ref_program, ref_names)
                counts['flat_baseline_lines'] += 1
            if y in (0, 1, 7, 8, 15, 16, 239, 240):
                line(mem, oam, height, pairs, y, state, dest, target_program, target_names)
                counts['repeated_rows'] += 1
        # Rewind rejection preserves header, active bytes and output.
        call(LINE, mem, {24: state & 255, 25: state >> 8, 22: 239, 20: dest & 255,
            21: dest >> 8}, set(), range(state, state + 14), {}, 255, 2, target_program, target_names)
        counts['rewind_guards'] += 1
        counts['fields'] += 1; counts[label] += 1
        timings.append(dict(kind=label, height=height, build_cycles=cost, build_plus241_lines=scheduled,
                            flat241_lines=reference if baseline else None, detail=detail))

    # All64 priority positions and every Y byte, with exact start/end edges.
    for height in (8, 16):
        for sy in range(256):
            oam = bytearray(rng.randbytes(256)); oam[::4] = bytes([255]) * 64
            oam[4 * (sy % 64)] = sy
            mem, pairs, _ = build(oam, height)
            for y in sorted({0, 240, *(max(0, min(240, sy + delta)) for delta in (0, 1, height, height + 1))}):
                line(mem, oam, height, pairs, y)
            counts['all_Y_boundary_fields'] += 1
        for index in range(64):
            for sy in (0, 1, 7, 8, 15, 16, 223, 224, 239, 240, 254, 255):
                oam = bytearray(rng.randbytes(256)); oam[::4] = bytes([255]) * 64; oam[4 * index] = sy
                mem, pairs, _ = build(oam, height)
                for y in sorted({0, 240, *(max(0, min(240, sy + delta)) for delta in (0, 1, height, height + 1))}):
                    line(mem, oam, height, pairs, y)
                counts['all_index_boundary_fields'] += 1
    patterns = [[255] * 64, [0] * 64, [239] * 64, [240] * 64,
        [i * 3 for i in range(64)], [i * 3 for i in range(63, -1, -1)],
        [(i // 8) * 16 for i in range(64)], [((63 - i) // 8) * 16 for i in range(64)],
        [0 if i & 1 else 239 for i in range(64)], [255 if i < 56 else 1 for i in range(64)],
        [1 if i % 8 == 7 else 255 for i in range(64)], [1 if i % 8 == 0 else 255 for i in range(64)],
        [1 if i >= 7 else 255 for i in range(64)], [1 if i >= 55 else 255 for i in range(64)],
        [232 + i % 8 for i in range(64)], [i % 17 for i in range(64)]]
    for height in (8, 16):
        for i, pattern in enumerate(patterns):
            oam = bytearray(rng.randbytes(256)); oam[::4] = bytes(pattern)
            field(oam, height, 'adversarial_fields', baseline=True, detail=i)
    for i in range(128):
        oam = rng.randbytes(256)
        field(oam, (8, 16)[i % 2], 'random_fields', baseline=i < 16, detail=i)
        if i % 32 == 31: print('PASS random OAM fields', i + 1, args.compiler, flush=True)

    # Committed DMA-visible snapshots from executed original-ROM pressure bouts.
    captures = ROOT / 'build/native-roster-display-v54'
    capture = json.loads(bind(captures / 'validation.json'))
    assert capture['passed'] and capture['original_ROM_executed'] and not capture['post_entry_repairs']
    fixtures = []
    for match in range(14):
        case = next(c for c in capture['cases'] if c['match'] == match and c['profile'] == 'pressure')
        path = captures / case['snapshot_file']; bind(path, case['sha256'])
        snapshots = unpack(path); by_height = {}
        for i, snapshot in enumerate(snapshots):
            h = 16 if metadata(snapshot)['control'] & 32 else 8
            by_height.setdefault(h, []).append(i)
        for height, indices in sorted(by_height.items()):
            for index in sorted({indices[0], indices[-1]}):
                oam = snapshots[index][2048:2304]
                fixtures.append(dict(match=match, index=index, height=height, oam=oam))
                field(oam, height, 'committed_ROM_fields', baseline=True, detail=dict(match=match, index=index))
        print('PASS committed OAM roster', match, args.compiler, flush=True)
    assert len(fixtures) == 40 and {f['height'] for f in fixtures} == {8, 16}

    for height in set(range(256)) - {8, 16}:
        call(BUILD, bytearray(base), {24: 0, 25: 6, 22: 0, 23: 9, 20: height},
             set(), set(), {}, 0, 0); counts['build_argument_guards'] += 1
    for state, oam in ((0, 0x900), (0x600, 0)):
        call(BUILD, bytearray(base), {24: state & 255, 25: state >> 8, 22: oam & 255, 23: oam >> 8, 20: 8},
             set(), set(), {}, 0, 0); counts['build_argument_guards'] += 1
    valid_mem, _, _ = build(bytes([255]) * 256, 16)
    for y in range(241, 256):
        call(LINE, bytearray(valid_mem), {24: 0, 25: 6, 22: y, 20: 0, 21: 8},
             set(), set(), {}, 255, 0); counts['line_argument_guards'] += 1
    for state, dest in ((0, 0x800),):
        call(LINE, bytearray(valid_mem), {24: state & 255, 25: state >> 8, 22: 0, 20: dest & 255, 21: dest >> 8},
             set(), set(), {}, 255, 0); counts['line_argument_guards'] += 1
    corrupt = [(13, 0), (13, 2), (8, 65), (8, 255), (9, 1), (10, 1), (11, 0), (11, 255), (12, 1)]
    for offset, value in corrupt:
        memory = bytearray(valid_mem); memory[0x600 + offset] = value
        call(LINE, memory, {24: 0, 25: 6, 22: 0, 20: 0, 21: 8}, set(), range(0x600, 0x60e), {}, 255, 2)
        counts['invalid_header_guards'] += 1

    shim = out / 'uzebox.h'; shim.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;\n')
    caller = out / 'api.c'; caller.write_text('#include "NativeOamSchedule.h"\n'
        'u8 api(void){if(!PO_NativeOamSchedule_Build((u8*)0x600,(const u8*)0x900,16))return 255;'
        'u8 n=PO_NativeOamSchedule_Line((u8*)0x600,16);'
        'const u8 *p=(const u8*)0x600+PO_OAM_SCHEDULE_INDICES_OFFSET;'
        'return n==8 && p[0]==7 && p[7]==32?n:255;}\n')
    caller_obj = out / 'api.o'; caller_elf = out / 'api.elf'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-I' + str(out), '-I' + str(ROOT / 'src'),
                    '-c', str(caller), '-o', str(caller_obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--relax,--gc-sections,-e,api',
                    str(caller_obj), str(obj), '-o', str(caller_elf)], check=True)
    for path in (shim, caller, caller_obj, caller_elf): bind(path)
    api_program, api_names = load(caller_elf); memory = bytearray(base)
    oam = bytearray(rng.randbytes(256)); oam[::4] = bytes([255]) * 64
    for i in (7, 8, 15, 16, 23, 24, 31, 32, 63): oam[4 * i] = 0
    memory[0x900:0xa00] = oam
    indices = (7, 8, 15, 16, 23, 24, 31, 32, 63)
    active = bytearray(8)
    for i in indices: active[i // 8] |= 1 << (i % 8)
    head = active + bytes((9, 9, 0, 16, 16, 1, *indices[:8], 8, 17))
    expected = {0x600 + i: value for i, value in enumerate(head + bytes(v for i in indices for v in (0, i)))}
    call('api', memory, {}, expected,
         set(range(0x600, 0x600 + len(expected))) | {0x900 + 4 * i for i in range(64)},
         expected, 8, 8, api_program, api_names)
    counts['compiled_public_C_caller'] += 1

    # Add the real selection component to the previously strict graphics/core
    # link. No frontend, packet publisher, mapper/fetch or full-app fit claim.
    parent = ROOT / f'build/native-packed-glyph-decoder-{args.compiler}-v145'
    command = json.loads(bind(parent / 'core-plus-glyph-raster-command.json'))
    joint_elf = out / 'joint.elf'; joint_map = out / 'joint.map'
    command = [x.replace(str(parent / 'core-plus-glyph-raster.map'), str(joint_map)) for x in command]
    command[-1] = str(joint_elf); command[-2:-2] = [str(obj), '-Wl,-u,' + BUILD + ',-u,' + LINE]
    path = out / 'joint-command.json'; path.write_text(json.dumps(command, indent=2) + '\n'); bind(path)
    for x in command:
        if x.endswith('.o'): bind(x)
    result = subprocess.run(command, capture_output=True, text=True)
    path = out / 'joint-link.log'; path.write_text(result.stdout + result.stderr); bind(path); bind(joint_map)
    assert result.returncode == 0, result.stderr
    bind(joint_elf); sections = map_sections(joint_map)
    allocated = sum(s['bytes'] for s in sections)
    assert max(s['load_address'] + s['bytes'] for s in sections) == allocated <= 61440
    joint_program, joint_names = load(joint_elf)
    for name in (BUILD, LINE, 'PO_Init', 'PO_StartMatch', 'PO_SetInput', 'PO_Frame', 'PO_RamRead8', 'PO_RamWrite8',
                 'PO_TableReset', 'PO_TableByte', 'PO_NativePackedGlyph_DrawCase', 'PO_NativeTaggedGlyph_Draw',
                 'PO_NativeTaggedGlyph_BuildPalette', 'PO_NativeMaskRaster_Active'):
        assert name in joint_names, name
    for f in fixtures:
        field(f['oam'], f['height'], 'relocated_committed_ROM_fields', detail={k: v for k, v in f.items() if k != 'oam'},
              target_program=joint_program, target_names=joint_names)
    for name in (Path(__file__).name, 'native_mapper_reference.py', 'capture_native_display.py', 'pose_avr_test_cpu.py',
                 'avr_tools.py', 'build_native_row_memo_packed.py', 'audit_native_row_memo_fit.py'):
        bind(ROOT / 'tools' / name)
    obj_sections = elf_sections(bind(obj))
    assert all(not obj_sections.get(k, (0, b''))[1] for k in ('.data', '.bss', '.noinit', '.eeprom'))
    for path, sha in bindings.items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha, path
    value = dict(passed=True, component_only=True, compiler=args.compiler, seed=seed,
        cases=dict(counts), state_bytes=152, static_SRAM_bytes=0, code_bytes=len(binary.read_bytes()),
        build_cycle_histogram=dict(sorted(build_hist.items())), line_cycle_histogram=dict(sorted(line_hist.items())),
        build_max_cycles=max(build_hist), line_min_cycles=min(line_hist), line_max_cycles=max(line_hist),
        peak_observed_stack_bytes=max_stack, build_stack_bytes=2, line_stack_bytes=2,
        timings=timings, committed_fixtures=[{k: v for k, v in f.items() if k != 'oam'} for f in fixtures],
        exact_all64_first8_and_nonwrapping_Y=True, exact_height8_and16=True, active_set_and_cursors_verified=True,
        whole_memory_read_write_guards=True, immutable_OAM=True, C_ABI_and_public_C_caller_verified=True,
        arbitrary_monotonic_jumps_and_repeats_verified=True, field_timing_scope='selection only: Build +241 unique query rows; baseline excludes sorting',
        flat_baseline_scope='same original OAM geometry/first8/output; no MMC2 or pixels',
        joint_allocated_flash_bytes=allocated, strict61440_joint_link_passed=True,
        relocated_committed_fields=len(fixtures), result_sha256=digest.hexdigest(),
        game_frontend_integrated=False, pattern_fetch_or_MMC2_implemented=False,
        live_AVR_packet_producer_verified=False, full_frame_graphics_verified=False,
        full_application_fit_verified=False, physical_video_verified=False, field469_verified=False,
        whole_bout_pacing_verified=False, new_original_ROM_execution=False,
        production_selected=False, ship_eligible=False, goal_complete=False, source_bindings=bindings)
    output.write_text(json.dumps(value, indent=2) + '\n')
    print('PASS OAM schedule', args.compiler, dict(counts), 'code', len(binary.read_bytes()),
          'joint', allocated, 'maxBuild', max(build_hist), 'maxLine', max(line_hist), flush=True)


if __name__ == '__main__': main()
