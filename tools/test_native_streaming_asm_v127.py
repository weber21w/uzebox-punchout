#!/usr/bin/env python3
"""Differential linked C/ASM streaming state, ordered keys, ABI and interruptions.

Mapper, full OAM selector and normalizer execute real AVR instructions.
Foreground-vector resolution uses a deterministic logged mock; kernel SPI and
original-C foreground pixels remain the separate full-producer test's scope.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import tool
from pose_avr_test_cpu import load, run
from test_native_fused_events_v124 import events

ROOT = Path(__file__).resolve().parents[1]
A, INDEX, FRAME, SOURCE, JOB, STREAM, OAM, WORK, OUTPUT, ROW = 0x200, 0x400, 0x420, 0x440, 0x460, 0x480, 0x600, 0x900, 0xc00, 0xd50
M = A + 331


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--smoke', action='store_true')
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

    def write(name, raw):
        path = out / name
        path.write_bytes(raw.encode() if isinstance(raw, str) else raw)
        bind(path)
        return path

    previous = ROOT / 'build/native-streaming-foreground-avr-v126'
    for name in ('uzebox.h', 'NativeReusedFight.h', 'NativeFieldFusedEvents.inc', 'NativeFieldFusedEvents.s',
                 'FusedNativeFieldForeground.s', 'NativeStreamingNormalize.s'):
        write(name, bind(previous / name))
    reference = write('reference.c', '#define PO_NativeStreamingForeground_RowSlow PO_StreamRow_C\n'
                      '#define PO_NativeStreamingForeground_FullKey PO_StreamKey_C\n' + bind(ROOT / 'src/NativeStreamingForeground.c').decode())
    shim = write('shim.c', '''#include "NativeStreamingForeground.h"
volatile u8 po_epoch,po_native_prepare_open,po_native_source_front,po_error;
volatile u8 mock_valid,mock_x,mock_error,mock_mutation;
volatile u16 mock_base;
u8 PO_NativeSourceCache_IsOpen(void){return po_native_prepare_open;}
u8 PO_NativeSourceCache_Epoch(void){return po_epoch;}
u8 PO_NativeSourcePair_Front(void){return po_native_source_front;}
u8 PO_NativeMapper_BackgroundHigh(u8 band,u8 scroll){return 1;}
u8 PO_NativeForegroundVector_Find(PO_NativeForegroundIndex *s,const u8 *key,u16 length,PO_NativeForegroundSelection *to){
 if(mock_error){s->error=mock_error;return 0;}
 for(u8 i=0;i<8;++i){to[i].record=(mock_valid&(1<<i))?mock_base+i:65535;to[i].x=(mock_valid&(1<<i))?mock_x:0;}
 if(mock_mutation==1)++po_epoch;else if(mock_mutation==2)po_native_prepare_open=0;else if(mock_mutation==3)po_native_source_front^=1;
 return mock_valid;
}
''')
    assembly = ROOT / 'src/NativeStreamingCoordinator.s'
    bind(assembly)
    compat = write('compat.h', '#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
    version = subprocess.check_output([tool('avr-gcc'), '-dumpversion'], text=True).strip()
    flags = ['-mmcu=atmega644', '-Os', '-mcall-prologues', '-ffunction-sections', '-fdata-sections',
             '-I' + str(out), '-I' + str(ROOT / 'src')]
    objects = []
    for path in (out / 'NativeFieldFusedEvents.s', out / 'FusedNativeFieldForeground.s', out / 'NativeStreamingNormalize.s', assembly, reference, shim):
        obj = out / (path.stem + '.o')
        extra = ['-x', 'assembler-with-cpp'] if path.suffix == '.s' else (['-include', str(compat)] if int(version.split('.')[0]) >= 16 else [])
        subprocess.run([tool('avr-gcc'), *flags, *extra, '-c', str(path), '-o', str(obj)], check=True)
        objects.append(obj)
    elf, binary = out / 'stream.elf', out / 'stream.bin'
    roots = ('PO_NativeStreamingForeground_Row', 'PO_NativeStreamingForeground_FullKey', 'PO_StreamRow_C', 'PO_StreamKey_C', 'PO_NativeFieldBatch_Begin')
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-mcall-prologues',
                    '-Wl,--gc-sections,-e,PO_NativeStreamingForeground_Row', *['-Wl,-u,' + name for name in roots],
                    *map(str, objects), '-lc', '-lgcc', '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    bind(elf)
    flash = bind(binary).ljust(65536, b'\0')
    program, symbols = load(elf)
    rng = random.Random(0x46912701)
    globals_ = ('po_epoch', 'po_native_prepare_open', 'po_native_source_front', 'po_error', 'mock_valid', 'mock_x', 'mock_error', 'mock_mutation', 'mock_base')
    global_spans = [(symbols[name] & 65535, 2 if name == 'mock_base' else 1) for name in globals_]
    assert max(at + size for at, size in global_spans) < A
    spans = ((A, 349), (INDEX, 22), (FRAME, 4), (SOURCE, 8), (JOB, 21), (STREAM, 31), (OAM, 256), (WORK, 432), (OUTPUT, 307), (ROW, 11))
    owned = set(range(0x20, 0x60)) | set(range(0x1000, 4352))
    for at, size in spans + tuple(global_spans):
        owned.update(range(at, at + size))
    clocks, stacks, counts = defaultdict(list), defaultdict(int), Counter()
    digest = hashlib.sha256()

    def put(mem, name, value):
        at = symbols[name] & 65535
        mem[at:at + (2 if name == 'mock_base' else 1)] = value.to_bytes(2 if name == 'mock_base' else 1, 'little')

    def call(name, memory, parameters, interrupt=None):
        regs = {r: rng.randrange(256) for r in (*range(2, 18), 28, 29)}
        regs.update(parameters)
        saved = dict(regs)
        final, calls = {}, []
        seen = False

        def hook(pc, clock, r, mem):
            nonlocal seen
            if pc == symbols['PO_NativeFieldForeground']:
                at = r[24] | r[25] << 8
                calls.append(('full', bytes(mem[at:at + 8])))
            if pc == symbols['PO_NativeStreamingForeground_Normalize']:
                at, n = r[24] | r[25] << 8, r[22] | r[23] << 8
                calls.append(('normalize', n, bytes(mem[at:at + n])))
            if pc == symbols['PO_NativeForegroundVector_Find']:
                at, n = r[22] | r[23] << 8, r[20] | r[21] << 8
                calls.append(('vector', n, bytes(mem[at:at + n])))
            if interrupt and not seen:
                op, operands = program[pc][:2]
                if op in ('st', 'std'):
                    destination = operands[0]
                    base = 26 if destination.startswith('X') else 28 if destination.startswith('Y') else 30
                    at = (r[base] | r[base + 1] << 8) + (int(destination[2:]) if len(destination) > 2 and destination[1] == '+' else 0)
                    if at == OUTPUT + interrupt[0]:
                        seen = True
                        if interrupt[1] == 'epoch':put(mem, 'po_epoch', 78)
                        elif interrupt[1] == 'close':put(mem, 'po_native_prepare_open', 0)
                        else:put(mem, 'po_native_source_front', 0)

        _, cost, _, writes, reads = run(program, symbols[name], memory, 0, 0, 0, 0, registers=regs,
            registers_out=final, flash=flash, hardware_stack=True, instruction_hook=hook, max_steps=300000)
        assert final[1] == 0 and all(final[r] == saved[r] for r in (*range(2, 18), 28, 29)), (name, 'ABI')
        assert memory[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        assert set(writes) <= owned and set(reads) <= owned, (name, 'bounds', set(writes) - owned, set(reads) - owned)
        allowed = set(range(0x20, 0x60)) | set(range(0x1000, 4352))
        for at, size in global_spans:
            allowed.update(range(at, at + size))
        if name in ('PO_StreamKey_C', 'PO_NativeStreamingForeground_FullKey'):
            allowed.update(range(OUTPUT, OUTPUT + 307))
        elif name.endswith('Begin'):
            allowed.update(range(WORK, WORK + 432))
        else:
            for at, size in ((A, 349), (INDEX, 22), (FRAME, 4), (WORK, 432), (ROW, 11)):
                allowed.update(range(at, at + size))
        assert set(writes) <= allowed, (name, 'write scope', set(writes) - allowed)
        stack = [at for at in writes if at >= 0x1000]
        stacks[name] = max(stacks[name], 4352 - min(stack) if stack else 0)
        if interrupt:
            assert seen, (name, interrupt, 'fault did not execute')
        result = final[24] | (final[25] << 8 if name in ('PO_StreamKey_C', 'PO_NativeStreamingForeground_FullKey') else 0)
        state = tuple(bytes(memory[at:at + size]) for at, size in spans + tuple(global_spans))
        return result, cost, state, calls

    def setup(oam, y=100, height=16, cached=False, low=1, high=2, match=0):
        mem = bytearray(65536)
        for at, size in spans:
            mem[at:at + size] = b'\xa5' * size
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
        for name, value in (('po_epoch', 77), ('po_native_prepare_open', 1), ('po_native_source_front', 1),
                            ('po_error', 0), ('mock_valid', 255), ('mock_x', 88), ('mock_error', 0), ('mock_mutation', 0), ('mock_base', 10)):
            put(mem, name, value)
        mem[OAM:OAM + 256] = oam
        mem[SOURCE:SOURCE + 8] = struct.pack('<H6B', OAM, y, height, low, high, match, 176)
        mem[FRAME:FRAME + 4] = struct.pack('<HBB', A, 77, 214)
        mem[JOB:JOB + 21] = struct.pack('<8H5B', STREAM, 0x500, INDEX, FRAME, 0x540, SOURCE, WORK, 448, 176, 0, 0, 48, 0)
        mem[INDEX:INDEX + 22] = bytes(22)
        struct.pack_into('<HHH', mem, INDEX + 12, 500, 1, 7)
        mem[INDEX + 19:INDEX + 22] = bytes((match, 77, 0))
        mem[STREAM:STREAM + 31] = bytes(31)
        struct.pack_into('<HH4B', mem, STREAM, 0x500, FRAME, 77, 0, 0, 1)
        mem[STREAM + 8:STREAM + 26] = events(oam, height)
        mem[M:M + 18] = struct.pack('<HH6B', 2, JOB, 80 if not cached else y, 80 if not cached else y + 1, 77, 1, 214 if cached else 0, 255) + bytes(mem[SOURCE:SOURCE + 8])
        mem[A:A + 2] = bytes((match, 176))
        for fine in range(8):
            struct.pack_into('<HB', mem, A + 307 + fine * 3, 10 + fine, 88)
        assert call('PO_NativeFieldBatch_Begin', mem, {24: WORK & 255, 25: WORK >> 8, 22: 432 & 255, 23: 432 >> 8,
            20: OAM & 255, 21: OAM >> 8, 18: height, 16: 176, 14: 176})[0] == 1
        return mem

    def compare(kind, state, c_name, asm_name, parameters, interrupt=None):
        c = call(c_name, bytearray(state), parameters, interrupt)
        a = call(asm_name, bytearray(state), parameters, interrupt)
        assert (c[0], c[2], c[3]) == (a[0], a[2], a[3]), (kind, 'C/ASM mismatch', c[0], a[0],
            [(i, next((j for j, (x, y) in enumerate(zip(p, q)) if x != y), None)) for i, (p, q) in enumerate(zip(c[2], a[2])) if p != q], c[3], a[3])
        digest.update(repr((kind, a[0], a[2], a[3])).encode())
        clocks[kind].append((c[1], a[1]))
        counts[kind] += 1

    empty = bytes((255, 0, 0, 0)) * 64
    row_cases = []
    for height in (8, 16):
        for attr in range(256):
            y = 80 + (attr & 7)
            oam = bytearray(empty)
            for sprite in range(3, 64):
                oam[sprite * 4:sprite * 4 + 4] = bytes((y - 1 - sprite % height, (attr + sprite) & 255, attr, (9, 16, 232, 239)[sprite % 4]))
            row_cases.append(('row-dense', bytes(oam), y, height, False, 31, 30, 13))
        for y in range(80, 224):
            oam = bytearray(empty)
            for sprite in range(3, 19):
                oam[sprite * 4:sprite * 4 + 4] = bytes((y - 1 - sprite % height, sprite, (sprite * 31) & 255, (9, 239)[sprite & 1]))
            row_cases.append(('row-all-Y', bytes(oam), y, height, False, 1, 2, 0))
        for y in range(80, 224):
            row_cases.append(('row-cached', empty, y, height, True, 1, 2, 0))
        for y in (80, 87, 100, 223):
            row_cases.append(('row-empty', empty, y, height, False, 1, 2, 0))
    for i in range(256):
        y, height = rng.randrange(80, 224), rng.choice((8, 16))
        oam = bytearray(rng.randbytes(256))
        for sprite in range(3, 64):
            if rng.randrange(3):
                oam[sprite * 4] = (y - 1 - rng.randrange(height)) & 255
                oam[sprite * 4 + 3] = rng.choice((0, 8, 9, 15, 16, 232, 239, 240, 255))
        row_cases.append(('row-fuzz', bytes(oam), y, height, False, rng.randrange(32), rng.randrange(32), rng.randrange(14)))
    if args.smoke:
        row_cases = row_cases[:2] + row_cases[400:402] + row_cases[-2:]
    for number, (kind, oam, y, height, cached, low, high, match) in enumerate(row_cases):
        state = setup(oam, y, height, cached, low, high, match)
        compare(kind, state, 'PO_StreamRow_C', 'PO_NativeStreamingForeground_Row',
                {24: STREAM & 255, 25: STREAM >> 8, 22: y, 20: ROW & 255, 21: ROW >> 8})
        if (number + 1) % 128 == 0:
            print('PASS streaming C/ASM rows', number + 1, flush=True)
    active = bytearray(empty)
    active[12:16] = bytes((99, 42, 0, 88))
    base = setup(bytes(active), 100)
    parameters = {24: STREAM & 255, 25: STREAM >> 8, 22: 100, 20: ROW & 255, 21: ROW >> 8}
    mutations = [('arg', 24, 0), ('arg', 20, 0), ('arg', 22, 79), ('arg', 22, 224), ('arg', 22, 255),
                 ('word', STREAM + 2, 0), ('byte', FRAME + 3, 0), ('word', FRAME, 0), ('word', M + 2, 0),
                 ('word', JOB, 0), ('byte', STREAM + 4, 78), ('byte', M + 6, 78), ('byte', M + 7, 0),
                 ('global', 'po_native_prepare_open', 0), ('global', 'po_epoch', 78), ('global', 'po_native_source_front', 0),
                 ('byte', WORK + 428, 16 | 192), ('byte', WORK + 429, 78),
                 ('global', 'mock_valid', 0), ('global', 'mock_valid', 1), ('global', 'mock_x', 15), ('global', 'mock_x', 144),
                 ('global', 'mock_base', 500), ('global', 'mock_error', 1), ('global', 'mock_error', 2),
                 ('global', 'mock_mutation', 1), ('global', 'mock_mutation', 2), ('global', 'mock_mutation', 3)]
    for kind, offset, value in mutations:
        state, params = bytearray(base), dict(parameters)
        if kind == 'arg':
            params[offset] = value & 255
            if offset != 22:params[offset + 1] = value >> 8
        elif kind == 'word':struct.pack_into('<H', state, offset, value)
        elif kind == 'byte':state[offset] = value
        else:put(state, offset, value)
        compare('row-guard-or-fault', state, 'PO_StreamRow_C', 'PO_NativeStreamingForeground_Row', params)
    state = bytearray(base)
    state[STREAM + 8:STREAM + 26] = b'\1' + bytes(17)
    compare('row-long-nonempty-span', state, 'PO_StreamRow_C', 'PO_NativeStreamingForeground_Row', parameters)
    key_parameters = {24: SOURCE & 255, 25: SOURCE >> 8, 22: OUTPUT & 255, 23: OUTPUT >> 8,
                      20: 307 & 255, 21: 307 >> 8, 18: WORK & 255, 19: WORK >> 8}
    base = setup(empty, 100, cached=True)
    base[M + 4:M + 6] = bytes((80, 224))
    base[WORK + 18:WORK + 20] = A.to_bytes(2, 'little')
    for length in range(2, 308):
        state = bytearray(base)
        state[A:A + length] = rng.randbytes(length)
        struct.pack_into('<H', state, M, length)
        state[SOURCE + 7] = (length * 17) & 255
        compare('key-all-bounded-lengths', state, 'PO_StreamKey_C', 'PO_NativeStreamingForeground_FullKey', key_parameters)
    key_mutations = [('arg', 24, 0), ('arg', 22, 0), ('arg', 18, 0), ('arg', 20, 306),
                     ('byte', M + 8, 0), ('byte', M + 6, 78), ('byte', M + 7, 0),
                     ('word', JOB + 12, WORK + 1), ('byte', SOURCE + 2, 79), ('byte', SOURCE + 2, 224),
                     ('word', SOURCE, OAM + 1), ('byte', SOURCE + 3, 8), ('byte', SOURCE + 4, 3),
                     ('byte', SOURCE + 5, 3), ('byte', SOURCE + 6, 1), ('word', M, 0), ('word', M, 1), ('word', M, 308),
                     ('word', M, 65535), ('word', WORK + 18, 0), ('global', 'po_native_prepare_open', 0),
                     ('global', 'po_epoch', 78), ('global', 'po_native_source_front', 0)]
    for kind, offset, value in key_mutations:
        state, params = bytearray(base), dict(key_parameters)
        if kind == 'arg':params[offset] = value & 255;params[offset + 1] = value >> 8
        elif kind == 'word':struct.pack_into('<H', state, offset, value)
        elif kind == 'byte':state[offset] = value
        else:put(state, offset, value)
        compare('key-guard', state, 'PO_StreamKey_C', 'PO_NativeStreamingForeground_FullKey', params)
    for offset in (0, 2, 128, 306):
        for event in ('epoch', 'close', 'owner'):
            state = bytearray(base)
            state[A:A + 307] = rng.randbytes(307)
            struct.pack_into('<H', state, M, 307)
            compare('key-copy-interruption', state, 'PO_StreamKey_C', 'PO_NativeStreamingForeground_FullKey', key_parameters, (offset, event))
    for path in (Path(__file__), ROOT / 'src/NativeStreamingForeground.h', ROOT / 'src/NativeFieldEventsCopy.s',
                 ROOT / 'tools/test_native_fused_events_v124.py', ROOT / 'tools/pose_avr_test_cpu.py'):
        bind(path)
    for path, expected in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    ranges = {kind: dict(C_min=min(c for c, a in rows), C_max=max(c for c, a in rows),
                        ASM_min=min(a for c, a in rows), ASM_max=max(a for c, a in rows),
                        saved_min=min(c - a for c, a in rows), saved_max=max(c - a for c, a in rows)) for kind, rows in clocks.items()}
    result = dict(passed=True, component_only=True, ship_eligible=False, smoke_only=args.smoke,
                  actual_AVR=True, actual_kernel_SPI_executed=False, vector_lookup_is_logged_mock=True,
                  mapper_full_selector_and_normalizer_execute_actual_AVR=True,
                  cases=sum(counts.values()), counts=dict(counts), clock_ranges=ranges,
                  exact_C_return_state_outputs_ordered_keys_and_helper_calls=True,
                  source_OAM_job_and_caller_ABI_preserved=True, actual_stack_bytes=dict(stacks),
                  result_sha256=digest.hexdigest(), source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
    print('PASS streaming ASM differential', dict(counts), ranges, flush=True)


if __name__ == '__main__':
    main()
