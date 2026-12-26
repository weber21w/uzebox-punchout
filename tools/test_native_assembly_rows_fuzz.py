#!/usr/bin/env python3
"""Deterministic differential tests of executed C and ASM coordinators.

Both targets use the real kernel SPI, metadata, mapper and graphics adapters.
This checks coordinator equivalence, not new original-ROM movement coverage.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack, metadata
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
STATE, SOURCE, OAM, WORK, OUTPUT = 0x640, 0x680, 0x900, 0xa20, 0x700


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('reference', 'prepared', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--synthetic-fields', type=int, default=64)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    (a.output / 'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}
    rng = random.Random(0x4697801)

    def bind(path, expected=None):
        path = path.resolve()
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == actual, path
        assert bindings.get(str(path), actual) == actual, path
        bindings[str(path)] = actual
        return raw

    def report(path):
        v = json.loads(bind(path))
        assert v['passed'], path
        for path, expected in v['source_bindings'].items():
            bind(Path(path), expected)
        return v

    class Target:
        def __init__(self, path, entry):
            self.report = report(path / 'validation.json')
            self.entry = entry
            bind(path / 'rows.elf')
            self.program, self.symbols = load(path / 'rows.elf')
            self.flash = bind(path / 'rows.bin').ljust(65536, b'\0')
            self.mem = bytearray(65536)
            self.bus = None
            self.stack = self.row_stack = self.calls = 0

        def put(self, name, value):
            self.mem[self.symbols[name] & 65535] = value

        def call(self, name, args, output_at=OUTPUT):
            saved = {r: rng.randrange(256) for r in (*range(2, 18), 28, 29)}
            saved.update(args)
            final = {}
            _, clocks, _, writes, _ = run(self.program, self.symbols[name], self.mem, 0, 0, 0, 0,
                registers=saved, registers_out=final, flash=self.flash, hardware_stack=True,
                io_read=self.bus.read, io_write=self.bus.write, max_steps=2000000)
            assert final[1] == 0 and all(final[r] == saved[r] for r in (*range(2, 18), 28, 29))
            assert self.mem[0x5d] | self.mem[0x5e] << 8 == 4351
            assert self.bus.port & 16 and self.bus.pending is None and not self.bus.stores
            assert not self.mem[self.symbols['po_error'] & 65535]
            start = self.symbols['__data_start'] & 65535
            end = self.symbols['__bss_end'] & 65535
            allowed = set(range(0x20, 0x60)) | set(range(start, end)) | set(range(0xf00, 4352))
            allowed |= set(range(STATE, STATE + 28)) | set(range(WORK, WORK + 448))
            allowed |= set(range(output_at, output_at + 11))
            assert set(writes) <= allowed, (name, set(writes) - allowed)
            stack = [at for at in writes if at >= 0xf00]
            used = 4352 - min(stack) if stack else 0
            self.stack = max(self.stack, used)
            if name == self.entry:
                self.row_stack = max(self.row_stack, used)
            self.calls += 1
            return final[24], clocks

        def prepare(self, image, match, oam, height, top, bottom):
            self.mem = bytearray(65536)
            self.mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
            self.mem[0x22] = 0xb5
            start, end = (self.symbols[n] & 65535 for n in ('__data_start', '__data_end'))
            if end > start:
                self.mem[start:end] = self.flash[self.symbols['__data_load_start']:self.symbols['__data_load_end']]
            self.mem[WORK-1:WORK+449] = b'\xa5' * 450
            self.mem[OAM-1:OAM+257] = b'\xa5' + oam + b'\xa5'
            self.put('po_opponent', match)
            self.put('po_epoch', 77)
            self.put('po_native_prepare_open', 1)
            self.bus = CacheSPI(bytearray(image), self.mem)
            self.call('PO_TableReset', {})
            assert self.call('PO_NativeMapperBatch_Begin', {
                24: WORK & 255, 25: WORK >> 8, 22: 448 & 255, 23: 448 >> 8,
                20: OAM & 255, 21: OAM >> 8, 18: height, 16: top, 14: bottom})[0]
            assert self.call('PO_NativeDirectMetadata_Init', {
                24: STATE & 255, 25: STATE >> 8, 22: (WORK+432) & 255, 23: (WORK+432) >> 8})[0]
            return bytes(self.mem)

    targets = [Target(a.reference, 'PO_NativeFightRows_MemoMapperBuild'),
               Target(a.prepared, 'PO_NativeFightRows_AssemblyBuild')]
    assert targets[1].report['assembly_row_coordinator']
    positions = shadow_addresses()
    captures = report(ROOT / 'build/native-roster-display-v54/validation.json')
    selected = []
    snapshots = {}
    images = {}
    for c in captures['cases']:
        path = ROOT / 'build/native-roster-display-v54' / c['snapshot_file']
        bind(path, c['sha256'])
        snaps = snapshots[c['match'], c['profile']] = unpack(path)
        for index in (0, rng.randrange(len(snaps))):
            selected.append((c['match'], c['profile'], index, None))
        images[c['match']] = bind(ROOT / f'build/native-referee-ready-allocated-v75/fight-{c["match"]:02}.bin')
    captured_fields = len(selected)
    for i in range(a.synthetic_fields):
        match = i % 14
        profile = 'pressure' if i & 1 else 'defense'
        snaps = snapshots[match, profile]
        selected.append((match, profile, rng.randrange(len(snaps)), i))

    accepted = rejected = compared = mutated = 0
    kinds = {}
    warm_calls = 0
    last_contexts = None
    last_args = None
    last_image = None

    def compare(contexts, image, args, source, kind, changes=(), poison=True, warm=False):
        nonlocal accepted, rejected, compared, warm_calls
        results = []
        for t, context in zip(targets, contexts):
            if not warm:
                t.mem[:] = context
                t.bus = CacheSPI(bytearray(image), t.mem)
            t.mem[SOURCE:SOURCE+8] = source
            for name, value in changes:
                t.put(name, value)
            out_at = args[8] | args[9] << 8
            if poison:
                t.mem[out_at:out_at+11] = b'\xa5' * 11
            before = bytes(t.mem[out_at:out_at+11])
            protected = bytes(t.mem[SOURCE:SOURCE+8]), bytes(t.mem[OAM:OAM+256])
            ok, _ = t.call(t.entry, args, out_at)
            wire = bytes(t.mem[out_at:out_at+11])
            assert ok or wire == before, (kind, 'failure wrote output')
            assert bytes(t.bus.image) == image
            # An accepted output is explicitly allowed to alias work and
            # adjacent caller RAM; the entry itself rejects source/OAM aliases.
            assert protected == (bytes(t.mem[SOURCE:SOURCE+8]), bytes(t.mem[OAM:OAM+256]))
            results.append((bool(ok), wire))
        assert results[0] == results[1], (compared, kind, source.hex(), args, results)
        accepted += results[0][0]
        rejected += not results[0][0]
        compared += 1
        warm_calls += warm
        kinds[kind] = kinds.get(kind, 0) + 1

    for field, (match, profile, index, synth) in enumerate(selected):
        snap = snapshots[match, profile][index]
        m = metadata(snap)
        oam = bytearray(snap[2048:2304])
        height = 16 if m['control'] & 32 else 8
        top, bottom = m['top_scroll'], m['bottom_scroll']
        low, high = m['low_fe'], m['high_fe']
        image = bytearray(images[match])
        image[7962:8173] = bytes(snap[at-8192] for at in positions)
        if synth is not None:
            height = (8, 16)[synth & 1]
            top, bottom = rng.randrange(256), rng.randrange(256)
            # Exercise active/inactive, flipped, invisible-X, first-eight
            # helper effects and sprite-zero splits at 255/256/257.
            for at in range(0, 256, 4):
                oam[at:at+4] = bytes((rng.choice((rng.randrange(256), 79, 80, 87, 88, 127, 215, 223, 254, 255)),
                    rng.choice((rng.randrange(256), 253, 254, 255)), rng.randrange(256),
                    rng.choice((rng.randrange(256), 0, 8, 9, 15, 16, 239, 240, 255))))
            low, high = rng.randrange(32), rng.randrange(4)
            mutated += 1
        image = bytes(image)
        contexts = [t.prepare(image, match, oam, height, top, bottom) for t in targets]
        args = {24:STATE & 255,25:STATE >> 8,22:SOURCE & 255,23:SOURCE >> 8,20:top,18:0,
            16:0,17:0,14:104,12:WORK & 255,13:WORK >> 8,10:448 & 255,11:448 >> 8,
            8:OUTPUT & 255,9:OUTPUT >> 8}
        # Cold then warm rows cross actor/viewport/height boundaries; never
        # assume a field is called only in one particular row order.
        ys = [80, 87, 88, 135, 136, 183, 191, 192, 215, 216, 223, rng.randrange(80, 224)]
        for row, y in enumerate(ys):
            call_args = dict(args)
            call_args[18] = row & 1
            source = struct.pack('<H6B', OAM, y, height, low, high, match, bottom)
            compare(contexts, image, call_args, source, 'synthetic' if synth is not None else 'captured', warm=row != 0)
        if field % 14 == 0:
            print('PASS C/ASM coordinator fuzz fields', field + 1, 'rows', compared, flush=True)
        if match == 11 and synth is None:
            last_contexts, last_args, last_image = contexts, args, image
            last_source = struct.pack('<H6B', OAM, 95, height, low, high, match, bottom)
    assert last_contexts is not None
    # Distances include overlap interiors, touching endpoints, and offsets
    # around both ends. Output-in-work is legal; output-in-reader is not.
    alias_cases = 0
    for anchor, n in ((STATE, 28), (SOURCE, 8), (OAM, 256), (WORK+432, 16), (WORK, 432)):
        offsets = sorted(set(range(-11, 2)) | set(range(n-2, n+2)) | {n//2})
        for offset in offsets:
            args = dict(last_args)
            at = anchor + offset
            args[8], args[9] = at & 255, at >> 8
            compare(last_contexts, last_image, args, last_source, 'output-alias', poison=False)
            alias_cases += 1
    for anchor, n in ((STATE, 28), (SOURCE, 8), (OAM, 256), (WORK+432, 16)):
        for offset in (-432, -431, -1, 0, 1, n-1, n, n+1):
            args = dict(last_args)
            at = anchor + offset
            args[12], args[13] = at & 255, at >> 8
            compare(last_contexts, last_image, args, last_source, 'work-alias')
            alias_cases += 1
    for offset, values in ((2,(0,79,224,255)),(3,(0,7,9,15,17,255)),(4,(32,255)),(5,(4,31,255)),(6,(14,255))):
        for value in values:
            source = bytearray(last_source)
            source[offset] = value
            compare(last_contexts, last_image, last_args, source, 'invalid-source')
    for register, values in ((18,(2,255)),(14,(0,15,16,31,32,143,144,255)),(16,(32768,65535)),(10,(0,348,431,432,65535))):
        for value in values:
            args = dict(last_args)
            args[register] = value & 255
            if register in (10,16):
                args[register+1] = value >> 8
            compare(last_contexts, last_image, args, last_source, 'argument-boundary')
    for register in (24,22,12,8):
        args = dict(last_args)
        args[register] = args[register+1] = 0
        compare(last_contexts, last_image, args, last_source, 'null-pointer', poison=False)
    for changes in ((('po_native_prepare_open',0),), (('po_epoch',78),), (('po_epoch',0),)):
        compare(last_contexts, last_image, last_args, last_source, 'cache-admission', changes)
    for path in (Path(__file__), ROOT/'tools/pose_avr_test_cpu.py', ROOT/'tools/native_cache_spi.py'):
        bind(path)
    for path, expected in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    value = dict(passed=True, component_only=True, runtime_integrated=False, ship_eligible=False,
        compiler=targets[1].report['compiler'], seed=0x4697801, captured_fields=captured_fields,
        synthetic_OAM_fields=mutated, compared_rows=compared, accepted_rows=accepted, rejected_rows=rejected,
        warm_row_calls=warm_calls, alias_boundary_cases=alias_cases, cases_by_kind=kinds,
        actual_C_and_ASM_AVR_and_kernel_SPI=True, ABI_and_memory_guards=True,
        unchanged_SPI_and_OAM=True, failure_output_unchanged=True,
        maximum_component_stack_bytes=targets[1].stack,
        maximum_reference_component_stack_bytes=targets[0].stack,
        maximum_row_stack_bytes=targets[1].row_stack,
        maximum_reference_row_stack_bytes=targets[0].row_stack,
        original_ROM_movement_coverage_added=False, field469_verified=False,
        whole_bout_pacing_verified=False, source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(value,indent=2)+'\n')
    print('PASS C/ASM coordinator fuzz', compared, 'rows', accepted, 'accepted', rejected, 'rejected', flush=True)


if __name__ == '__main__':
    main()
