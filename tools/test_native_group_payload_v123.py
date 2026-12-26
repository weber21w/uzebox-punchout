#!/usr/bin/env python3
"""Actual C/ASM grouped payload equivalence with a logged logical-read provider.

This isolates the changed parser. It does not emulate SPI or the video ISR;
full producer tests must separately cover the real kernel SPI implementation.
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
from native_independent_codec import encode, encode_row
from native_independent_payloads import payloads
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
STATE, RAW, OUTPUT = 0x600, 0x700, 0x800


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
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    def write(name, text):
        path = out / name
        path.write_text(text)
        bind(path)
        return path

    write('uzebox.h', '#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    reference = bind(ROOT / 'src/NativeIndependentGroup.c').decode() + '''
u8 PO_GroupExpand_C(PO_NativeRowStorage *s,const u8 *raw,u8 n,PO_NativeRowProgram *to){return expand(s,raw,n,to);}
u8 PO_GroupPayload_C(PO_NativeRowStorage *s,u16 at,u8 n,u8 mask,u8 wanted,PO_NativeRowProgram *to){return payload(s,at,n,mask,wanted,to);}
'''
    reference = write('reference.c', reference)
    io = write('logical.c', '''#include <string.h>
#include "NativeIndependent.h"
volatile u8 fixture[256];volatile u16 fixture_at,fixture_bytes;
volatile u8 po_epoch;
volatile u16 read_calls,fail_at,bump_at;
volatile u8 read_log[96];
u8 PO_NativeRowStorage_Epoch(void){return po_epoch;}
__attribute__((noinline)) u8 PO_NativeIndependent_Read(PO_NativeRowStorage *s,u16 at,u8 *to,u8 n){
 u16 i=read_calls;if(i<32){read_log[i*3]=at;read_log[i*3+1]=at>>8;read_log[i*3+2]=n;}read_calls=i+1;
 if(!n || at>=s->logical_size || n>s->logical_size-at || at<fixture_at || at-fixture_at>=fixture_bytes || n>fixture_bytes-(at-fixture_at)){s->error=1;return 0;}
 if(s->error && s->error!=3)return 0;
 if(read_calls==fail_at){s->error=2;s->cache_valid=0;return 0;}
 for(u8 i=0;i<n;++i)to[i]=fixture[(u16)(at-fixture_at)+i];s->error=0;
 if(read_calls==bump_at){++po_epoch;s->cache_valid=0;s->error=3;return 0;}return 1;
}
''')
    sources = [reference, io, ROOT / 'src/NativeIndependentGroupPayload.s', ROOT / 'src/NativeIndependentDecode.s']
    version = subprocess.check_output([tool('avr-gcc'), '-dumpversion'], text=True).strip()
    flags = ['-mmcu=atmega644', '-Os', '-flto', '-mcall-prologues', '-ffunction-sections', '-fdata-sections',
             '-DPO_NATIVE_ROW_STORAGE=1', '-DPO_T3_CROWD_SLOT_BYTES=704', '-I' + str(out), '-I' + str(ROOT / 'src')]
    objects = []
    for source in sources:
        bind(source)
        obj = out / (source.stem + '.o')
        extra = ['-x', 'assembler-with-cpp'] if source.suffix == '.s' else []
        subprocess.run([tool('avr-gcc'), *flags, *extra, '-c', str(source), '-o', str(obj)], check=True)
        objects.append(obj)
    elf, binary = out / 'payload.elf', out / 'payload.bin'
    roots = ['PO_GroupExpand_C', 'PO_GroupPayload_C', 'PO_NativeIndependent_GroupExpand',
             'PO_NativeIndependent_GroupPayload', '__data_start', '__data_end', '__bss_end']
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-flto', '-mcall-prologues', '-nostdlib',
                    '-Wl,--gc-sections,--relax,-e,PO_GroupExpand_C', *['-Wl,-u,' + n for n in roots],
                    *map(str, objects), '-lc', '-lgcc', '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    bind(elf)
    flash = bind(binary).ljust(65536, b'\0')
    program, symbols = load(elf)
    rng = random.Random(0x46912301)
    counts = Counter()
    clocks = defaultdict(list)
    peak = Counter()
    checksum = hashlib.sha256()
    ds, de = (symbols[n] & 65535 for n in ('__data_start', '__bss_end'))

    def compare(family, raw, n, mask=255, wanted=255, at=200, logical=None,
                error=0, fail=0, bump=0, label='valid'):
        raw = bytes(raw)
        logical = at + max(n, len(raw)) if logical is None else logical
        memory = bytearray([165]) * 65536
        memory[ds:de] = bytes(de - ds)
        memory[0x5d:0x5f] = (4351).to_bytes(2, 'little')

        def put(name, value, width=1):
            address = symbols[name] & 65535
            memory[address:address + width] = value.to_bytes(width, 'little')

        put('po_epoch', 91)
        put('fixture_at', at, 2)
        put('fixture_bytes', len(raw), 2)
        put('fail_at', fail, 2)
        put('bump_at', bump, 2)
        fixture = symbols['fixture'] & 65535
        memory[fixture:fixture + len(raw)] = raw
        memory[RAW:RAW + len(raw)] = raw
        memory[STATE:STATE + 28] = bytes(28)
        memory[STATE:STATE + 2] = (0x650).to_bytes(2, 'little')
        memory[STATE + 12:STATE + 14] = logical.to_bytes(2, 'little')
        memory[STATE + 27] = error
        registers = {r: rng.randrange(256) for r in range(32)}
        registers[1] = 0
        registers.update({24: STATE & 255, 25: STATE >> 8, 20: n})
        if family == 'expand':
            registers.update({22: RAW & 255, 23: RAW >> 8, 18: OUTPUT & 255, 19: OUTPUT >> 8})
            names = ('PO_GroupExpand_C', 'PO_NativeIndependent_GroupExpand')
        else:
            registers.update({22: at & 255, 23: at >> 8, 18: mask, 16: wanted, 14: OUTPUT & 255, 15: OUTPUT >> 8})
            names = ('PO_GroupPayload_C', 'PO_NativeIndependent_GroupPayload')
        results, times = [], []
        for name in names:
            mem = bytearray(memory)
            final = {}
            _, cost, _, writes, reads = run(program, symbols[name], mem, 0, 0, 0, 0,
                registers=registers, registers_out=final, flash=flash, hardware_stack=True, max_steps=100000)
            assert final[1] == 0 and all(final[r] == registers[r] for r in (*range(2, 18), 28, 29)), (name, label, 'ABI')
            assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
            assert mem[STATE - 1] == mem[STATE + 28] == mem[RAW - 1] == mem[OUTPUT - 1] == mem[OUTPUT + 128] == 165
            assert mem[RAW:RAW + len(raw)] == raw and mem[fixture:fixture + len(raw)] == raw
            allowed = set(range(ds, de)) | set(range(STATE, STATE + 28)) | set(range(OUTPUT, OUTPUT + (16 if family == 'expand' else 128))) | set(range(0xf00, 4352)) | {0x5d, 0x5e, 0x5f}
            assert set(writes) <= allowed, (name, sorted(set(writes) - allowed))
            if family == 'expand' and not final[24]:
                assert mem[OUTPUT:OUTPUT + 16] == memory[OUTPUT:OUTPUT + 16], (name, 'atomic failed expansion')
            stack = [address for address in writes if address >= 0xf00]
            peak[name] = max(peak[name], 4352 - min(stack) if stack else 0)
            results.append((final[24], bytes(mem[STATE:STATE + 28]), bytes(mem[OUTPUT:OUTPUT + 128]), bytes(mem[ds:de])))
            times.append(cost)
        assert results[0] == results[1], (family, label, raw.hex(), n, mask, wanted, at, logical, error, fail, bump,
                                          [(v[0], v[1].hex(), v[2].hex()) for v in results])
        key = family + '-' + label
        counts[key] += 1
        clocks[key].append(times)
        checksum.update(repr((key, raw, n, mask, wanted, at, logical, error, fail, bump, results[0])).encode())
        if sum(counts.values()) % 1024 == 0:
            print('PASS grouped payload cases', sum(counts.values()), key, flush=True)

    for flags in range(256):
        raw = bytes((flags, 1, 2, 17, 3, 4, 21, 5, 6, 29, 7, 8))
        for n in range(14):
            compare('expand', raw, n, label='all-flags-lengths')
    for n in range(14, 256):
        compare('expand', bytes(12), n, label='large-rejected-length')
    base_row = dict(ko=True, spi=(32767, 32766, 127, True), draws=[(16383, 23), (32767, 211)])
    valid_record = encode_row(base_row)
    for where in (1, 4, 6, 9):
        for word in (0, 1, 16383, 16384, 32767, 32768, 65535):
            raw = bytearray(valid_record)
            struct.pack_into('<H', raw, where, word)
            compare('expand', raw, len(raw), label='operand-bounds')
    for _ in range(512):
        compare('expand', rng.randbytes(12), rng.randrange(256), error=rng.randrange(4), label='seeded')

    corpus = {}
    allocation = ROOT / 'build/native-immutable-reuse-allocated-v113'
    for match in range(14):
        image = bind(allocation / f'fight-{match:02}.bin')
        layout = json.loads(bind(allocation / f'fight-{match:02}.json'))
        segment = layout['native_row_lookup']['segments'][0]
        stream = image[segment['address']:segment['address'] + segment['bytes']]
        for at, size, count in payloads(stream):
            raw = stream[20 + at:20 + at + size]
            corpus.setdefault((raw, count), match)
    assert len(corpus) == 1771
    by_count = {}
    for (raw, count), match in sorted(corpus.items()):
        mask = (1 << count) - 1
        compare('payload', raw, len(raw), mask, mask, at=200 + match * 2048, label='all-unique-catalog')
        by_count.setdefault(count, raw)
    print('PASS all1771 unique current metadata payloads', flush=True)
    for mask in range(1, 256):
        raw = by_count[mask.bit_count()]
        for wanted in (0, mask, rng.randrange(256)):
            compare('payload', raw, len(raw), mask, wanted, label='all-masks')
    for trial in range(512):
        (original, count), _ = rng.choice(list(corpus.items()))
        raw = bytearray(original)
        for _ in range(rng.randrange(1, 4)):
            raw[rng.randrange(len(raw))] = rng.randrange(256)
        mask = (1 << count) - 1
        compare('payload', raw, len(raw), mask, rng.randrange(256), label='mutated')
    for count in range(1, 9):
        mask = (1 << count) - 1
        original = encode([dict(ko=False, draws=[(1234, 88)], spi=None)] * count)
        for n in (105, 106, 127, 128, 254, 255):
            raw = original + bytes(n - len(original))
            for wanted in (0, mask, mask & 127, mask >> 1):
                compare('payload', raw, n, mask, wanted, label='scalar-large')
                for event in ('fail', 'bump'):
                    compare('payload', raw, n, mask, wanted, **{event: 2}, label='scalar-large-' + event)
    for count, raw in by_count.items():
        mask = (1 << count) - 1
        for fail in (1, 2, 3):
            compare('payload', raw, len(raw), mask, mask, fail=fail, label='read-fault')
            compare('payload', raw, len(raw), mask, mask, bump=fail, label='read-interruption')
        for error in range(4):
            compare('payload', raw, len(raw), mask, mask, error=error, label='prior-errors')
        for at, logical in ((0, 0), (200, 200), (200, 201), (65530, 65535)):
            compare('payload', raw, len(raw), mask, mask, at=at, logical=logical, label='logical-bounds')
        compare('payload', raw, len(raw), 0, 255, label='zero-mask')
        compare('payload', raw, 0, mask, mask, label='zero-size')
    ranges = {group: dict(old_min=min(a for a, b in times), old_max=max(a for a, b in times),
                          new_min=min(b for a, b in times), new_max=max(b for a, b in times),
                          saving_min=min(a - b for a, b in times), saving_max=max(a - b for a, b in times))
              for group, times in clocks.items()}
    for path in (Path(__file__), ROOT / 'tools/pose_avr_test_cpu.py', ROOT / 'tools/native_independent_codec.py',
                 ROOT / 'tools/native_independent_payloads.py', ROOT / 'src/NativeIndependent.h',
                 ROOT / 'src/NativeIndependentGroup.h', ROOT / 'src/PunchOutNativeRowStorage.h'):
        bind(path)
    for path, h in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == h, path
    result = dict(passed=True, component_only=True, ship_eligible=False, actual_AVR=True,
                  compiler=version, logged_logical_reads=True, actual_kernel_SPI_executed=False,
                  actual_frame_preparation_executed=False, cases=sum(counts.values()), counts=dict(counts),
                  all_1771_unique_current_payloads=True, all_flags_and_short_lengths=True,
                  scalar_large_payload_fallback_preserved=True, exact_results_state_IO_and_caller_ABI=True,
                  failed_expand_destination_atomic=True, maximum_stack_bytes=dict(peak), clock_ranges=ranges,
                  result_sha256=checksum.hexdigest(), source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
    print('PASS grouped payload ASM:', result['cases'], 'cases;', dict(peak), json.dumps(ranges), flush=True)


if __name__ == '__main__':
    main()
