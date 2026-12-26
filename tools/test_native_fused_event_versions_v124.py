#!/usr/bin/env python3
"""Execute both0xC0/0xE0 mapper consumers and reject mixed cache versions."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import tool
from generate_native_fused_events_v124 import mapper
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
WORK, OAM, SOURCE, OUTPUT = 0x900, 0x600, 0x500, 0xb00


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path):
        path = Path(path).resolve()
        raw = path.read_bytes()
        h = hashlib.sha256(raw).hexdigest()
        assert bindings.get(str(path), h) == h
        bindings[str(path)] = h
        return raw

    def write(name, text):
        path = out / name
        path.write_text(text)
        bind(path)
        return path

    original = bind(ROOT / 'src/NativeFieldBitplanes.inc').decode()
    write('NativeFieldFusedEvents.inc', mapper(original))
    old = write('old.s', '#define PO_NativeFieldBatch_Begin PO_OldField_Begin\n#define PO_NativeFieldBatch_LineHigh PO_OldField_LineHigh\n#include "NativeFieldBitplanes.inc"\n')
    new = write('new.s', '#include "NativeFieldFusedEvents.inc"\n')
    fg = bind(ROOT / 'src/NativeFieldForeground.s').decode()
    oldfg = write('old-fg.s', '#define PO_NativeFieldForeground PO_OldField_Foreground\n' + fg)
    assert fg.count(' ori r25,192') == 1
    newfg = write('new-fg.s', fg.replace(' ori r25,192', ' ori r25,224'))
    shim = write('shim.c', '''typedef unsigned char u8;
volatile u8 po_epoch,po_native_prepare_open,po_error;
u8 PO_NativeMapper_BackgroundHigh(u8 band,u8 scroll){return 1;}
''')
    sources = [old, new, oldfg, newfg, ROOT / 'src/NativeFieldEventsCopy.s', shim]
    for path in sources:
        bind(path)
    elf, binary = out / 'versions.elf', out / 'versions.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-nostdlib', '-I' + str(out), '-I' + str(ROOT / 'src'),
                    '-Wl,-e,PO_NativeFieldBatch_Begin', '-x', 'assembler-with-cpp', *map(str, sources[:-1]),
                    '-x', 'c', str(shim), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    bind(elf)
    flash = bind(binary).ljust(65536, b'\0')
    program, symbols = load(elf)
    rng = random.Random(0x46912402)
    cases = 0
    digest = hashlib.sha256()
    for height in (8, 16):
        for old_version in (False, True):
            memory = bytearray([165]) * 65536
            memory[0x5d:0x5f] = (4351).to_bytes(2, 'little')
            for name, value in (('po_epoch', 77), ('po_native_prepare_open', 1), ('po_error', 0)):
                memory[symbols[name] & 65535] = value
            memory[OAM:OAM + 256] = bytes((255, 0, 0, 0)) * 64
            memory[SOURCE:SOURCE + 8] = struct.pack('<H6B', OAM, 80, height, 0, 0, 0, 176)
            final = {}
            builder = 'PO_OldField_Begin' if old_version else 'PO_NativeFieldBatch_Begin'
            run(program, symbols[builder], memory, 0, 0, 0, 0, registers={24: WORK & 255, 25: WORK >> 8,
                22: 448 & 255, 23: 448 >> 8, 20: OAM & 255, 21: OAM >> 8, 18: height, 16: 176, 14: 176},
                registers_out=final, flash=flash, hardware_stack=True)
            assert final[24] == 1 and memory[WORK + 428] == (height | (192 if old_version else 224))
            for name, compatible, kind in (
                ('PO_OldField_LineHigh', old_version, 'query'),
                ('PO_NativeFieldBatch_LineHigh', not old_version, 'query'),
                ('PO_OldField_Foreground', old_version, 'key'),
                ('PO_NativeFieldForeground', not old_version, 'key'),
                ('PO_NativeFieldEvents_Copy', not old_version, 'events')):
                mem = bytearray(memory)
                regs = {r: rng.randrange(256) for r in range(32)}
                regs[1] = 0
                if kind == 'query':
                    regs.update({24: WORK & 255, 25: WORK >> 8, 22: OAM & 255, 23: OAM >> 8, 20: 80, 18: height, 16: 176, 14: 176})
                elif kind == 'key':
                    regs.update({24: SOURCE & 255, 25: SOURCE >> 8, 22: OUTPUT & 255, 23: OUTPUT >> 8,
                                 20: 307 & 255, 21: 307 >> 8, 18: WORK & 255, 19: WORK >> 8})
                else:
                    regs.update({24: SOURCE & 255, 25: SOURCE >> 8, 22: WORK & 255, 23: WORK >> 8})
                    mem[WORK:WORK + 18] = b'\xa5' * 18
                saved = dict(regs)
                final = {}
                _, clocks, _, writes, reads = run(program, symbols[name], mem, 0, 0, 0, 0, registers=regs,
                    registers_out=final, flash=flash, hardware_stack=True)
                assert final[1] == 0 and all(final[r] == saved[r] for r in (*range(2, 18), 28, 29))
                assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
                if kind == 'query':
                    assert final[24] == (1 if compatible else 255)
                elif kind == 'key':
                    assert final[24] | final[25] << 8 == (2 if compatible else 65535)
                    assert mem[OUTPUT:OUTPUT + 307] == (b'\0\xb0' + b'\xa5' * 305 if compatible else b'\xa5' * 307)
                else:
                    assert final[24] == compatible
                    assert mem[WORK:WORK + 18] == (b'\1' + bytes(17) if compatible else b'\xa5' * 18)
                digest.update(repr((height, old_version, name, compatible, clocks)).encode())
                cases += 1
    for path in (Path(__file__), ROOT / 'tools/generate_native_fused_events_v124.py', ROOT / 'tools/pose_avr_test_cpu.py'):
        bind(path)
    for path, h in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    result = dict(passed=True, component_only=True, ship_eligible=False, actual_AVR=True, cases=cases,
                  old_and_new_builder_caches_executed=True, both_heights=True,
                  old_new_query_and_foreground_consumers_reject_mixed_versions=True,
                  prepared_event_consumer_rejects_old_version=True, ABI_preserved=True,
                  result_sha256=digest.hexdigest(), source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
    print('PASS fused cache versions:', cases, 'actual builder/consumer combinations', flush=True)


if __name__ == '__main__':
    main()
