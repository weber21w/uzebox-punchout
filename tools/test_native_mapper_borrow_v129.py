#!/usr/bin/env python3
"""Compare masked ASM preparation with full AVR and independent MMC2 fetches.

This is a standalone prototype. Its seed and conservative dirty mask are
caller preconditions, not a claim that IF01 integration is already verified.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import tool
from capture_native_display import unpack, metadata
from generate_native_fused_events_v124 import mapper as fused
from generate_native_mapper_borrow_v129 import mapper as borrowed, background
from pose_avr_test_cpu import load, run
from test_native_fused_events_v124 import events
from test_native_mapper import reference
from test_native_mapper_batch import bg, viewport

ROOT = Path(__file__).resolve().parents[1]
OLD, NEW, WORK = 0x400, 0x600, 0x900


def mask_reference(old, new, height):
    mask = bytearray(30)
    for i in range(64):
        if old[i * 4:i * 4 + 4] == new[i * 4:i * 4 + 4]:
            continue
        for y in (old[i * 4], new[i * 4]):
            for line in range(y, min(240, y + height)):
                mask[line >> 3] |= 1 << (line & 7)
    return bytes(mask)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--fuzz', type=int, default=256)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path):
        path = Path(path).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    def write(name, text):
        path = out / name
        path.write_text(text)
        bind(path)
        return path

    write('uzebox.h', '#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    original = fused(bind(ROOT / 'src/NativeFieldBitplanes.inc').decode())
    profiled = original
    for label, alias in (('.Lbits_sprite', 'PO_Profile_SpriteCounts'), ('.Lbatch_background', 'PO_Profile_Background'),
                         ('.Lbatch_publish', 'PO_Profile_ForegroundGroups'), ('.Lfused_events_sprite', 'PO_Profile_Events'),
                         ('.Lfield_publish', 'PO_Profile_Publish')):
        assert profiled.count(label + ':\n') == 1
        profiled = profiled.replace(label + ':\n', '.global ' + alias + '\n' + alias + ':\n' + label + ':\n')
    old_end = '.size PO_NativeFieldBatch_Begin,.-PO_NativeFieldBatch_Begin'
    profiled = profiled.replace(old_end, '.global PO_Profile_End\nPO_Profile_End:\n' + old_end)
    write('Original.inc', profiled)
    prepared = borrowed(original).replace('PO_NativeFieldBatch_', 'PO_NativePreparedField_').replace(
        'po_native_field_batch_bits', 'po_native_prepared_field_bits')
    prepared = prepared.replace('.Lfield_publish:\n', '.global PO_NativeBorrow_PublishCheck\nPO_NativeBorrow_PublishCheck:\n.Lfield_publish:\n')
    write('Prepared.inc', prepared)
    oldasm = write('Original.s', '#include "Original.inc"\n')
    newasm = write('Prepared.s', '#include "Prepared.inc"\n')
    write('Background.inc', background(original))
    background_asm = write('Background.s', '#include "Background.inc"\n')
    shim = write('shim.c', '''#include <uzebox.h>
volatile u8 po_epoch,po_native_prepare_open,po_native_source_front,po_error,bg_mode,bg_calls,bg_fault;
u8 PO_NativeMapper_BackgroundHigh(u8 band,u8 scroll){
 ++bg_calls;if(bg_fault && bg_calls==bg_fault)return 255;
 return bg_mode<2?bg_mode:(band^(scroll>>3)^(band>>2))&1;
}
''')
    dirty = ROOT / 'src/NativeMapperDirty240.s'
    bind(dirty)
    elf, binary = out / 'mapper.elf', out / 'mapper.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-nostdlib', '-I' + str(out),
                    '-Wl,--gc-sections,-e,PO_NativeFieldBorrow_Begin,-u,PO_NativeFieldBatch_Begin,-u,PO_NativeMapper_Dirty240,-u,PO_NativePreparedField_Begin,-u,PO_NativeFieldBatch_LineHigh,-u,PO_NativeBackgroundPrepare',
                    '-x', 'assembler-with-cpp', str(oldasm), str(newasm), str(background_asm), str(dirty), '-x', 'none', str(shim), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    bind(elf)
    flash = bind(binary).ljust(65536, b'\0')
    program, symbols = load(elf)
    rng = random.Random(0x46912901)
    names = ('po_epoch', 'po_native_prepare_open', 'po_native_source_front', 'po_error', 'bg_mode', 'bg_calls', 'bg_fault')
    globals_ = {symbols[n] & 65535 for n in names}
    assert max(globals_) < OLD
    stacks, counts, timings = Counter(), Counter(), []
    mem = bytearray(65536)
    fault = None
    seen_fault = False
    tracing = False
    trace_profile = Counter()
    region_names = ('PO_NativeFieldBatch_Begin', 'PO_Profile_SpriteCounts', 'PO_Profile_Background',
                    'PO_Profile_ForegroundGroups', 'PO_Profile_Events', 'PO_Profile_Publish', 'PO_Profile_End')
    regions = [(symbols[n], n) for n in region_names]

    def region(pc):
        if not regions[0][0] <= pc < regions[-1][0]:return 'background_callback'
        return next(name for at, name in reversed(regions[:-1]) if at <= pc)

    def put(name, value):
        mem[symbols[name] & 65535] = value

    def call(name, parameters):
        nonlocal seen_fault
        regs = {r: rng.randrange(256) for r in (*range(2, 18), 28, 29)}
        regs.update(parameters)
        saved, final = dict(regs), {}
        last = None

        def hook(pc, clock, r, mm):
            nonlocal seen_fault, last
            if tracing:
                if last is not None:trace_profile[region(last[0])] += clock - last[1]
                last = pc, clock
            if not fault or seen_fault:
                return
            site, event = fault
            selected = site == 'publish' and pc == symbols['PO_NativeBorrow_PublishCheck']
            selected |= site == 'background' and pc == symbols['PO_NativeMapper_BackgroundHigh']
            selected |= site == 'prepare-ready' and pc == symbols['PO_NativeBackgroundPrepare_ReadyCheck']
            if site == 'copy':
                op, operands = program[pc][:2]
                if op in ('st', 'std'):
                    destination = operands[0]
                    base = 26 if destination.startswith('X') else 28 if destination.startswith('Y') else 30
                    at = (r[base] | r[base + 1] << 8) + (int(destination[2:]) if len(destination) > 2 and destination[1] == '+' else 0)
                    selected = WORK + 398 <= at < WORK + 428
            if selected:
                seen_fault = True
                if event == 'epoch':put('po_epoch', 78)
                elif event == 'close':put('po_native_prepare_open', 0)
                else:put('po_native_source_front', 0)

        before = bytes(mem[OLD:OLD + 256]), bytes(mem[NEW:NEW + 256])
        _, clocks, _, writes, reads = run(program, symbols[name], mem, 0, 0, 0, 0, registers=regs,
            registers_out=final, flash=flash, hardware_stack=True, instruction_hook=hook, max_steps=300000)
        assert final[1] == 0 and all(final[r] == saved[r] for r in (*range(2, 18), 28, 29)), (name, 'caller ABI')
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        if tracing and last is not None:trace_profile[region(last[0])] += clocks - last[1]
        assert before == (bytes(mem[OLD:OLD + 256]), bytes(mem[NEW:NEW + 256])), name
        allowed = set(range(0x20, 0x60)) | set(range(0x1000, 4352)) | globals_
        read_allowed = allowed | set(range(OLD, OLD + 256)) | set(range(NEW, NEW + 256)) | set(range(WORK, WORK + 432))
        if name.endswith('Begin') or name == 'PO_NativeBackgroundPrepare':
            allowed |= set(range(WORK, WORK + 432))
        elif name.endswith('Dirty240'):
            allowed |= set(range(WORK + 168, WORK + 198))
        assert set(writes) <= allowed, (name, 'writes', set(writes) - allowed)
        assert set(reads) <= read_allowed, (name, 'reads', set(reads) - read_allowed)
        stack = [p for p in writes if p >= 0x1000]
        stacks[name] = max(stacks[name], 4352 - min(stack) if stack else 0)
        return final[24], clocks

    def setup(old, new, mode):
        nonlocal mem
        mem = bytearray(65536)
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
        mem[OLD:OLD + 256], mem[NEW:NEW + 256] = old, new
        mem[WORK - 1:WORK + 449] = b'\xa5' * 450
        for name, value in (('po_epoch', 77), ('po_native_prepare_open', 1), ('po_native_source_front', 1), ('bg_mode', mode)):
            put(name, value)

    def parameters(oam, height, top, bottom):
        return {24: WORK & 255, 25: WORK >> 8, 22: 432 & 255, 23: 432 >> 8,
                20: oam & 255, 21: oam >> 8, 18: height, 16: top, 14: bottom}

    def observable():
        return tuple(bytes(mem[WORK + a:WORK + b]) for a, b in ((398, 432), (368, 388), (120, 138)))

    cases = []
    empty = bytes((255, 0, 0, 0)) * 64
    for height in (8, 16):
        for y in range(240):
            old = bytearray(empty)
            for sprite in range(8):
                old[sprite * 4:sprite * 4 + 4] = bytes((y, 253 if sprite == 7 else 0, 0, 255))
            new = bytearray(old)
            new[7 * 4 + 1] = 255
            new[7 * 4 + 2] = 128 if y & 1 else 0
            new[7 * 4] = min(255, y + 1)
            cases.append(('first-eight-all-Y', bytes(old), bytes(new), height, height, y, y, y * 13 & 255, y * 13 & 255, 2, 2))
    for i in range(args.fuzz):
        old = bytearray(rng.randbytes(256))
        for sprite in range(64):
            if rng.randrange(3):old[sprite * 4] = rng.choice((79, 87, 100, 120, 239, 240, 255))
            if rng.randrange(2):old[sprite * 4 + 1] = rng.choice((0, 252, 253, 254, 255))
        new = bytearray(old)
        for _ in range(rng.randrange(1, 10)):
            at = rng.randrange(256)
            new[at] = rng.randrange(256)
        height = rng.choice((8, 16))
        top, bottom, mode = rng.randrange(256), rng.randrange(256), rng.randrange(3)
        cases.append(('fuzz', bytes(old), bytes(new), height, height if i & 3 else 24 - height,
                      top, top if i & 7 else top ^ 8, bottom, bottom if i & 15 else bottom ^ 8,
                      mode, mode if i & 31 else (mode + 1) % 3))
    capture = ROOT / 'build/native-roster-display-v54'
    manifest = json.loads(bind(capture / 'validation.json'))
    assert manifest['passed'] and manifest['original_ROM_executed']
    # Existing executed-ROM captures only; this is not fresh ROM execution.
    seen = set()
    for config in manifest['cases']:
        path = capture / config['snapshot_file']
        if path in seen:continue
        seen.add(path)
        raw = bind(path)
        assert hashlib.sha256(raw).hexdigest() == config['sha256']
        snapshots = unpack(path)
        for at in sorted({0, max(0, len(snapshots) // 2 - 1), max(0, len(snapshots) - 2)}):
            a, b = snapshots[at], snapshots[min(at + 1, len(snapshots) - 1)]
            ma, mb = metadata(a), metadata(b)
            cases.append(('captured', a[2048:2304], b[2048:2304], ma['height_shadow'], mb['height_shadow'],
                          ma['top_scroll'], mb['top_scroll'], ma['bottom_scroll'], mb['bottom_scroll'], 2, 2))
    # Include the timing-critical Sandman transitions explicitly.
    path = capture / 'm11-pressure.snapshots.z'
    bind(path)
    snapshots = unpack(path)
    for at in (46, 47, 56):
        a, b = snapshots[at], snapshots[at + 1]
        ma, mb = metadata(a), metadata(b)
        cases.append(('Sandman-hot', a[2048:2304], b[2048:2304], ma['height_shadow'], mb['height_shadow'],
                      ma['top_scroll'], mb['top_scroll'], ma['bottom_scroll'], mb['bottom_scroll'], 2, 2))
    if args.smoke:
        cases = cases[:2] + cases[240:242] + cases[480:482] + [c for c in cases if c[0] == 'Sandman-hot']
    digest = hashlib.sha256()
    lines = 0
    for number, (kind, old, new, oh, nh, ot, nt, ob, nb, om, nm) in enumerate(cases):
        setup(old, new, om)
        assert call('PO_NativeFieldBatch_Begin', parameters(OLD, oh, ot, ob))[0]
        seed = bytes(mem[WORK + 398:WORK + 428])
        mem[WORK:WORK + 432] = b'\xa5' * 432
        put('bg_mode', nm)
        put('bg_calls', 0)
        assert call('PO_NativeFieldBatch_Begin', parameters(NEW, nh, nt, nb))[0]
        want = observable()
        tracing = kind == 'Sandman-hot'
        trace_profile.clear()
        baseline = call('PO_NativeFieldBatch_Begin', parameters(NEW, nh, nt, nb))[1]
        tracing = False
        profile = dict(trace_profile)
        if profile:assert sum(profile.values()) == baseline
        # Independent pattern fetches verify all240 actual full outputs too.
        for y in range(1, 241):
            expected = reference(new, y, nh)[bg((y - 1) >> 3, viewport(new, y - 1, nt, nb), nm) << 1] >> 1
            assert (want[0][(y - 1) >> 3] >> ((y - 1) & 7)) & 1 == expected
        mem[WORK:WORK + 432] = b'\xa5' * 432
        ok, mask_cost = call('PO_NativeMapper_Dirty240', {24: OLD & 255, 25: OLD >> 8, 22: NEW & 255,
                            23: NEW >> 8, 20: nh, 18: (WORK + 168) & 255, 19: (WORK + 168) >> 8})
        assert ok and bytes(mem[WORK + 168:WORK + 198]) == mask_reference(old, new, nh)
        changed_namespace = oh != nh or ot != nt or ob != nb or old[0] != new[0] or om != nm
        if changed_namespace:mem[WORK + 168:WORK + 198] = b'\xff' * 30
        dirty_count = sum(v.bit_count() for v in mem[WORK + 168:WORK + 198])
        mem[WORK + 138:WORK + 168] = seed
        mem[WORK + 198:WORK + 206] = struct.pack('<BBBBHBB', 215, 77, 1, nh, NEW, nt, nb)
        mem[WORK + 207] = 0
        healthy = bytes(mem)
        result, cost = call('PO_NativeFieldBorrow_Begin', parameters(NEW, nh, nt, nb))
        assert result and observable() == want, (number, kind, 'masked/full results')
        assert bytes(mem[WORK + 120:WORK + 138]) == events(new, nh)
        assert mem[WORK + 198] == 0 and mem[WORK - 1] == mem[WORK + 448] == 165
        counts[kind] += 1
        lines += 240
        timings.append(dict(kind=kind, dirty_lines=dirty_count, full=baseline, dirty_mask=mask_cost,
                            masked=cost, saved_including_mask=baseline - cost - mask_cost))
        digest.update(repr((kind, want, bytes(mem[WORK + 168:WORK + 198]))).encode())
        mem[WORK:WORK + 432] = b'\xa5' * 432
        ok, background_cost = call('PO_NativeBackgroundPrepare', parameters(NEW, nh, nt, nb))
        assert ok and mem[WORK + 198] == 215 and mem[WORK + 207] == 1
        pure_healthy = bytes(mem)
        critical_count = sum(v.bit_count() for v in mem[WORK + 168:WORK + 198])
        ok, critical_cost = call('PO_NativeFieldBorrow_Begin', parameters(NEW, nh, nt, nb))
        assert ok and observable() == want, (number, kind, 'current BG/critical lanes')
        timings[-1].update(background_prepare=background_cost, critical_lanes=critical_count,
                           critical_begin=critical_cost, critical_total_saved=baseline - background_cost - critical_cost,
                           original_instruction_profile=profile)
        digest.update(repr(('current-BG', want, bytes(mem[WORK + 168:WORK + 198]))).encode())
        if number % 64 == 0 or kind == 'Sandman-hot':
            mem[WORK:WORK + 432] = b'\xa5' * 432
            ok, full_new_cost = call('PO_NativePreparedField_Begin', parameters(NEW, nh, nt, nb))
            assert ok and observable() == want
            timings[-1]['full_new_cost'] = full_new_cost
        if (number + 1) % 128 == 0:print('PASS borrowed mapper fields', number + 1, 'lines', lines, flush=True)
    guard_cases = 0
    for at, value in ((198, 0), (199, 78), (200, 0), (201, 0), (202, 1), (203, 0), (204, nt ^ 1), (205, nb ^ 1), (207, 2)):
        mem[:] = healthy
        mem[WORK + at] = value
        before = bytes(mem[WORK:WORK + 432])
        assert not call('PO_NativeFieldBorrow_Begin', parameters(NEW, nh, nt, nb))[0]
        assert bytes(mem[WORK:WORK + 432]) == before
        guard_cases += 1
    fault_cases = 0
    recoveries = 0
    for site in ('copy', 'publish'):
        for event in ('epoch', 'close', 'owner'):
            mem[:] = pure_healthy
            fault, seen_fault = (site, event), False
            assert not call('PO_NativeFieldBorrow_Begin', parameters(NEW, nh, nt, nb))[0]
            assert seen_fault and mem[WORK + 428] == 0, (site, event)
            fault = None
            fault_cases += 1
            mem[:] = pure_healthy
            put('po_epoch', 78)
            assert call('PO_NativeBackgroundPrepare', parameters(NEW, nh, nt, nb))[0]
            assert call('PO_NativeFieldBorrow_Begin', parameters(NEW, nh, nt, nb))[0] and observable()[:2] == (want[0][:31] + bytes((78,)) + want[0][32:], want[1])
            # Epoch changes the header only; events remain byte exact too.
            assert observable()[2] == want[2]
            recoveries += 1
    preparation_fault_cases = 0
    for site in ('background', 'prepare-ready'):
        for event in ('epoch', 'close', 'owner'):
            mem[:] = pure_healthy
            fault, seen_fault = (site, event), False
            assert not call('PO_NativeBackgroundPrepare', parameters(NEW, nh, nt, nb))[0]
            assert seen_fault and mem[WORK + 428] == mem[WORK + 198] == 0, (site, event)
            fault = None
            preparation_fault_cases += 1
            mem[:] = pure_healthy
            put('po_epoch', 78)
            assert call('PO_NativeBackgroundPrepare', parameters(NEW, nh, nt, nb))[0]
            assert call('PO_NativeFieldBorrow_Begin', parameters(NEW, nh, nt, nb))[0]
            actual = observable()
            assert actual[0] == want[0][:31] + bytes((78,)) + want[0][32:] and actual[1:] == want[1:]
            recoveries += 1
    for path in (Path(__file__), ROOT / 'tools/generate_native_mapper_borrow_v129.py',
                 ROOT / 'tools/generate_native_fused_events_v124.py', ROOT / 'tools/test_native_mapper.py',
                 ROOT / 'tools/test_native_mapper_batch.py', ROOT / 'tools/test_native_fused_events_v124.py',
                 ROOT / 'tools/pose_avr_test_cpu.py'):
        bind(path)
    for path, expected in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    report = dict(passed=True, component_only=True, prototype_only=True, production_selected=False,
                  ship_eligible=False, goal_complete=False, smoke_only=args.smoke,
                  actual_AVR_and_physical_stack=True, original_full_AVR_and_independent_fetches_compared=True,
                  all_240_latches_and_foreground_groups_and_events_exact=True,
                  saved_registers_zero_register_stack_OAM_and_bounds_verified=True,
                  snapshot_protocol_integration_verified=False, actual_kernel_SPI_executed=False,
                  background_lookup_is_counted_mock=True, new_original_ROM_execution=False,
                  cases=len(cases), counts=dict(counts), latch_comparisons=lines,
                  seed_metadata_guards=guard_cases, logical_fault_cases=fault_cases,
                  preparation_fault_cases=preparation_fault_cases, fresh_epoch_recoveries=recoveries,
                  stack_bytes=dict(stacks), timings=timings, result_sha256=digest.hexdigest(), source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS borrowed mapper', len(cases), 'fields', lines, 'latches; guards', guard_cases, 'faults', fault_cases, flush=True)


if __name__ == '__main__':
    main()
