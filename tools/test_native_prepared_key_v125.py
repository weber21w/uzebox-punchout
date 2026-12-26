#!/usr/bin/env python3
"""Execute prepared compact keys against old AVR and independent Python keys."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import tool
from capture_native_display import unpack, metadata
from generate_native_fused_events_v124 import mapper
from native_foreground import normalize
from native_row_inputs import foreground_key
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
SOURCE, OAM, WORK, OLD = 0x500, 0x600, 0x900, 0xc00


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    def write(name, text):
        path = out / name
        path.write_text(text)
        bind(path)
        return path

    write('NativeFieldFusedEvents.inc', mapper(bind(ROOT / 'src/NativeFieldBitplanes.inc').decode()))
    asm = write('mapper.s', '#include "NativeFieldFusedEvents.inc"\n')
    text = bind(ROOT / 'src/NativeFieldForeground.s').decode()
    assert text.count(' ori r25,192') == 1
    fg = write('field.s', text.replace(' ori r25,192', ' ori r25,224'))
    shim = write('shim.c', '''typedef unsigned char u8;
volatile u8 po_epoch,po_native_prepare_open,po_error;
u8 PO_NativeMapper_BackgroundHigh(u8 band,u8 scroll){return 1;}
''')
    sources = [asm, fg, ROOT / 'src/NativeForegroundPreparedKey.s', ROOT / 'src/NativeForegroundKeyFast.s']
    for path in sources:
        bind(path)
    elf, binary = out / 'keys.elf', out / 'keys.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-nostdlib', '-I' + str(out), '-I' + str(ROOT / 'src'),
                    '-Wl,-e,PO_NativeForegroundPrepared_Key', '-x', 'assembler-with-cpp', *map(str, sources),
                    '-x', 'c', str(shim), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    bind(elf)
    flash = bind(binary).ljust(65536, b'\0')
    program, symbols = load(elf)
    rng = random.Random(0x46912501)
    cases = []
    # Dense fields retain all61 sprite contributors and all attribute bits.
    for height in (8, 16):
        for attr in range(256):
            y = 80 + (attr & 7)
            oam = bytearray((255, 0, 0, 0)) * 64
            for i in range(3, 64):
                oam[i * 4:i * 4 + 4] = bytes((y - 1 - i % height, (attr + i) & 255, attr, (9, 16, 232, 239)[i % 4]))
            cases.append(('dense-all-attributes', bytes(oam), y, height, 31, 30, 13, attr, None))
    for i in range(512):
        y, height = rng.randrange(80, 224), rng.choice((8, 16))
        oam = bytearray(rng.randbytes(256))
        for sprite in range(3, 64):
            if rng.randrange(3):
                oam[sprite * 4] = (y - 1 - rng.randrange(height)) & 255
                oam[sprite * 4 + 3] = rng.choice((0, 8, 9, 15, 16, 232, 239, 240, 255))
        cases.append(('fuzz', bytes(oam), y, height, rng.randrange(32), rng.randrange(32), rng.randrange(14), rng.randrange(256), None))
    for height in (8, 16):
        for y in range(80, 224):
            oam = bytearray((255, 0, 0, 0)) * 64
            for i in range(3, 19):
                oam[i * 4:i * 4 + 4] = bytes(((y - 1 - i % height) & 255, i, (i * 31) & 255, 9 if i & 1 else 239))
            cases.append(('all-body-Y', bytes(oam), y, height, 1, 2, 0, 176, None))
    capture = ROOT / 'build/native-roster-display-v54'
    manifest = json.loads(bind(capture / 'validation.json'))
    assert manifest['passed'] and manifest['original_ROM_executed']
    for path, digest in manifest['source_bindings'].items():
        bind(path, digest)
    for case in manifest['cases']:
        path = capture / case['snapshot_file']
        snapshots = unpack(Path(path))
        bind(path, case['sha256'])
        for index in sorted({0, len(snapshots) - 1, *[rng.randrange(len(snapshots)) for _ in range(3)]}):
            snapshot = snapshots[index]
            m = metadata(snapshot)
            oam = snapshot[2048:2304]
            events = sorted({oam[i] + 1 for i in range(12, 256, 4) if 80 <= oam[i] + 1 < 224})
            ys = sorted({80, 223, *events[::max(1, len(events) // 3)][:3]})
            for y in ys:
                cases.append(('captured', oam, y, 16 if m['control'] & 32 else 8, m['low_fe'], m['high_fe'], case['match'], m['bottom_scroll'], None))
    empty = bytes((255, 0, 0, 0)) * 64
    for height in (8, 16):
        cases.append(('empty', empty, 80, height, 1, 2, 0, 176, None))
    base = ('invalid-source', empty, 100, 8, 1, 2, 0, 176, None)
    for slot, values in ((2, (0, 79, 224, 255)), (3, (0, 7, 9, 15, 17, 255)),
                         (4, (32, 255)), (5, (32, 255)), (6, (14, 255)), (8, ('source', 'oam'))):
        for value in values:
            row = list(base)
            row[slot] = value
            cases.append(tuple(row))
    if args.smoke:
        cases = cases[:4] + cases[512:516] + cases[-20:]
    counters, clocks, stacks = Counter(), defaultdict(list), defaultdict(int)
    digest = hashlib.sha256()
    mem = bytearray(65536)

    def put(name, value):
        mem[symbols[name] & 65535] = value

    def call(name, parameters):
        saved = {r: rng.randrange(256) for r in (*range(2, 18), 28, 29)}
        registers = {**saved, **parameters}
        saved = {r: registers[r] for r in saved}
        final = {}
        _, cost, _, writes, reads = run(program, symbols[name], mem, 0, 0, 0, 0,
            registers=registers, registers_out=final, flash=flash, hardware_stack=True, max_steps=200000)
        assert final[1] == 0 and all(final[r] == value for r, value in saved.items()), (name, 'register ABI')
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        allowed = set(range(0x20, 0x60)) | set(range(0x1000, 4352))
        if name.endswith('Begin'):
            allowed |= set(range(WORK, WORK + 432))
        elif name == 'PO_NativeForegroundPrepared_Key':
            allowed |= set(range(WORK + 18, WORK + 328))
        else:
            allowed |= set(range(OLD, OLD + 249))
        assert set(writes) <= allowed, (name, set(writes) - allowed)
        stack = [address for address in writes if address >= 0x1000]
        stacks[name] = max(stacks[name], 4352 - min(stack) if stack else 0)
        return (final[24] if name.endswith('Begin') else final[24] | final[25] << 8), cost

    def begin(oam, height):
        mem[:] = bytes(65536)
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
        mem[OAM:OAM + 256] = oam
        mem[WORK - 1:WORK + 449] = b'\xa5' * 450
        mem[OLD - 1:OLD + 250] = b'\xa5' * 251
        for name, value in (('po_epoch', 77), ('po_native_prepare_open', 1), ('po_error', 0)):
            put(name, value)
        assert call('PO_NativeFieldBatch_Begin', {24: WORK & 255, 25: WORK >> 8, 22: 432 & 255, 23: 432 >> 8,
            20: OAM & 255, 21: OAM >> 8, 18: height, 16: 176, 14: 176})[0] == 1

    for index, (kind, oam, y, height, low, high, match, scroll, invalid) in enumerate(cases):
        begin(oam, height if height in (8, 16) else 8)
        mem[SOURCE:SOURCE + 8] = struct.pack('<H6B', 0 if invalid == 'oam' else OAM, y, height, low, high, match, scroll)
        source = 0 if invalid == 'source' else SOURCE
        before = bytes(mem[WORK:WORK + 448])
        want = 65535
        content = None
        if not invalid and 80 <= y < 224 and height in (8, 16) and low < 32 and high < 32 and match < 14:
            anchor, shift, raw = normalize(foreground_key(oam, height, low, high, y))
            content = bytes((anchor, shift)) + raw if raw else b''
            want = len(content)
        old, oldcost = call('PO_NativeForeground_Key', {24: source & 255, 25: source >> 8,
            22: OLD & 255, 23: OLD >> 8, 20: 249, 21: 0})
        assert old == want and mem[OLD:OLD + len(content or b'')] == (content or b''), (index, kind, 'old key')
        new, newcost = call('PO_NativeForegroundPrepared_Key', {24: source & 255, 25: source >> 8, 22: WORK & 255, 23: WORK >> 8})
        assert new == want, (index, kind, 'length', new, want)
        assert mem[WORK + 18:WORK + 18 + len(content or b'')] == (content or b''), (index, kind, 'content')
        assert mem[WORK:WORK + 18] == before[:18] and mem[WORK + 328:WORK + 448] == before[328:]
        assert mem[WORK - 1] == mem[WORK + 448] == mem[OLD - 1] == mem[OLD + 249] == 165
        assert mem[OAM:OAM + 256] == oam
        if want == 65535:
            assert mem[WORK:WORK + 448] == before
        clocks[kind].append((oldcost, newcost))
        counters[kind] += 1
        counters['invalid' if want == 65535 else 'nonempty' if want else 'empty-result'] += 1
        digest.update(repr((kind, new, content, oldcost, newcost)).encode())
        if (index + 1) % 256 == 0:
            print('PASS prepared keys', index + 1, flush=True)
    guards = 0
    for kind, offset, value in (('cache', 428, 8 | 192), ('cache', 429, 78), ('cache', 430, 1),
                                ('global', 0, 0), ('global', 1, 78), ('work', 0, 0), ('work', 0, 65535)):
        begin(empty, 8)
        mem[SOURCE:SOURCE + 8] = struct.pack('<H6B', OAM, 80, 8, 1, 2, 0, 176)
        if kind == 'cache':
            mem[WORK + offset] = value
        elif kind == 'global':
            put('po_epoch' if offset else 'po_native_prepare_open', value)
        before = bytes(mem[WORK:WORK + 448])
        work = value if kind == 'work' else WORK
        assert call('PO_NativeForegroundPrepared_Key', {24: SOURCE & 255, 25: SOURCE >> 8, 22: work & 255, 23: work >> 8})[0] == 65535
        assert mem[WORK:WORK + 448] == before
        guards += 1
    for path in (Path(__file__), ROOT / 'src/NativeForegroundKey.s', ROOT / 'tools/native_foreground.py',
                 ROOT / 'tools/native_row_inputs.py', ROOT / 'tools/pose_avr_test_cpu.py', ROOT / 'tools/generate_native_fused_events_v124.py'):
        bind(path)
    for path, expected in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    ranges = {kind: dict(old_min=min(a for a, b in rows), old_max=max(a for a, b in rows),
                        new_min=min(b for a, b in rows), new_max=max(b for a, b in rows),
                        saved_min=min(a - b for a, b in rows), saved_max=max(a - b for a, b in rows))
              for kind, rows in clocks.items()}
    result = dict(passed=True, component_only=True, ship_eligible=False, smoke_only=args.smoke,
                  actual_AVR=True, cases=len(cases), counters=dict(counters), additional_cache_guards=guards,
                  exact_old_AVR_and_independent_Python_keys=True, OAM_events_and_mapper_cache_preserved=True,
                  physical_stack_and_caller_ABI_verified=True, maximum_stack_bytes=dict(stacks),
                  clock_ranges=ranges, result_sha256=digest.hexdigest(), new_static_SRAM_bytes=0,
                  new_SPI_bytes=0, source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
    print('PASS prepared key equivalence', len(cases), 'cases', ranges, flush=True)


if __name__ == '__main__':
    main()
