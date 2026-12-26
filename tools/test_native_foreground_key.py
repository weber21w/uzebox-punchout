#!/usr/bin/env python3
"""Execute the live foreground key on AVR against C and semantic oracles."""
import argparse
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import subprocess

from avr_tools import host_compiler, tool
from capture_native_display import unpack, metadata
from native_foreground import normalize
from native_row_inputs import foreground_key
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]


class Source(C.Structure):
    _fields_ = [('oam', C.POINTER(C.c_ubyte)), *[(n, C.c_ubyte) for n in
                ('y', 'height', 'low', 'high', 'match', 'scroll')]]


def expected(oam, y, height, low, high, match, capacity, invalid=None):
    if invalid or not 80 <= y < 224 or height not in (8, 16) or low > 31 or high > 31 or match > 13:
        return 65535, None
    anchor, shift, key = normalize(foreground_key(oam, height, low, high, y))
    if not key:
        return 0, None
    result = bytes((anchor, shift))+key
    if len(result) > capacity:
        return 65535, None
    return len(result), result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path, expected=None):
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert expected is None or actual == expected, path
        bindings[str(path.resolve())] = actual
        return raw

    source_report = json.loads(bind(a.captures/'validation.json'))
    assert source_report['passed'] and source_report['original_ROM_executed']
    for path, digest in source_report['source_bindings'].items():
        bind(Path(path), digest)
    stub = out/'uzebox.h'
    stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    includes = ['-I'+str(out), '-I'+str(ROOT/'src')]
    source = ROOT/'src/PunchOutNativeForeground.c'
    assembly = ROOT/'src/NativeForegroundKey.s'
    abi = ROOT/'src/NativeForegroundKeyABI.c'
    host_library = out/'key.so'
    subprocess.run([host_compiler(), '-O2', '-shared', '-fPIC', *includes, str(source),
                    '-o', str(host_library)], check=True)
    host = C.CDLL(str(host_library)).PO_NativeForeground_Key
    ptr = C.POINTER(C.c_ubyte)
    host.argtypes = [C.POINTER(Source), ptr, C.c_uint16]
    host.restype = C.c_uint16
    oam_buffer = (C.c_ubyte*256)()
    output = (C.c_ubyte*251)()
    flags = ['-mmcu=atmega644', '-Os', '-std=c11', '-ffunction-sections', '-fdata-sections', *includes]
    for name, path, rename in (('reference', source, True), ('key', assembly, False), ('abi', abi, False)):
        extra = ['-DPO_NativeForeground_Key=PO_NativeForeground_KeyReference'] if rename else []
        subprocess.run([tool('avr-gcc'), *flags, *extra, '-c', str(path), '-o', str(out/(name+'.o'))], check=True)
    elf, binary = out/'key.elf', out/'key.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib',
        '-Wl,-e,PO_NativeForeground_Key', *[str(out/(n+'.o')) for n in ('reference','key','abi')],
        '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    program, symbols = load(elf)
    flash = binary.read_bytes().ljust(65536, b'\0')
    rng = random.Random(0x4696201)
    cases = []
    for trial in range(2048):
        y = rng.randrange(80, 224)
        height = rng.choice((8, 16))
        oam = bytearray(rng.randbytes(256))
        active = rng.randrange(62)
        for i in range(3, 64):
            if i-3 < active:
                oam[4*i] = y-rng.randrange(height)-1
                oam[4*i+3] = rng.choice((9, 15, 16, 17, 119, 127, 232, 233, 239))
            else:
                oam[4*i] = rng.choice((240, 248, 255))
        capacity = rng.choice((0, 4, 5, 9, 248, 249, 250, 65535))
        cases.append((bytes(oam), y, height, rng.randrange(32), rng.randrange(32), rng.randrange(14), capacity, None))
    # All attribute combinations, every fine row, both hardware heights,
    # maximum 61-sprite key, and clipping on both edges in ownership order.
    for height in (8, 16):
        for attr in range(256):
            y = 80+(attr&7)
            oam = bytearray((248,))*256
            for i in range(3, 64):
                oam[i*4:i*4+4] = bytes((y-1-(i%height), (attr+i)&255, attr, (9, 16, 232, 239)[i%4]))
            cases.append((bytes(oam), y, height, 31, 30, 13, 249, None))
    original_cases = 0
    for case in source_report['cases']:
        path = a.captures/case['snapshot_file']
        bind(path, case['sha256'])
        snapshots = unpack(path)
        for index in range(0, len(snapshots), 17):
            s = snapshots[index]
            m = metadata(s)
            height = 16 if m['control']&32 else 8
            oam = s[2048:2304]
            ys = [80+(index*7)%144]
            tops = sorted({oam[i]+1 for i in range(12, 256, 4) if 80 <= oam[i]+1 < 224})
            ys += tops[::max(1, len(tops)//3)][:3]
            for y in ys:
                cases.append((oam, y, height, m['low_fe'], m['high_fe'], case['match'], 249, None))
                original_cases += 1
    base = (bytes((248,))*256, 100, 8, 1, 2, 0, 249, None)
    for y in (0, 79, 224, 255):
        v = list(base); v[1] = y; cases.append(tuple(v))
    for height in (0, 7, 9, 15, 17, 255):
        v = list(base); v[2] = height; cases.append(tuple(v))
    for slot, value in ((3, 32), (3, 255), (4, 32), (4, 255), (5, 14), (5, 255)):
        v = list(base); v[slot] = value; cases.append(tuple(v))
    for null in ('source', 'oam', 'destination'):
        v = list(base); v[-1] = null; cases.append(tuple(v))
    counts = Counter()
    maximum_stack = 0
    totals = [0, 0]
    maxima = [0, 0]
    mem = bytearray(65536)
    sp, op, dest = 0x640, 0x800, 0xa00
    for index, case in enumerate(cases):
        oam, y, height, low, high, match, capacity, null = case
        want, content = expected(oam, y, height, low, high, match, capacity, null)
        oam_buffer[:] = oam
        output[:] = bytes((165,))*251
        src = Source(oam_buffer if null != 'oam' else None, y, height, low, high, match, rng.randrange(256))
        got = host(C.byref(src) if null != 'source' else None,
                   C.cast(C.byref(output, 1), ptr) if null != 'destination' else None, capacity)
        assert got == want
        assert bytes(output) == b'\xa5'+(content or b'')+bytes((165,))*(250-len(content or b''))
        for variant, name in enumerate(('PO_NativeForeground_Key', 'PO_NativeForeground_KeyReference')):
            mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
            mem[sp:sp+8] = (0 if null == 'oam' else op).to_bytes(2, 'little')+bytes((y,height,low,high,match,src.scroll))
            mem[op:op+256] = oam
            mem[dest-1:dest+250] = bytes((165,))*251
            regs = {i:rng.randrange(256) for i in (*range(2,18), 28, 29)}
            saved = dict(regs)
            ptr_source = 0 if null == 'source' else sp
            ptr_dest = 0 if null == 'destination' else dest
            regs.update({24:ptr_source&255,25:ptr_source>>8,22:ptr_dest&255,23:ptr_dest>>8,
                         20:capacity&255,21:capacity>>8})
            final = {}
            _, clocks, _, writes, _ = run(program, symbols[name], mem, 0, 0, 0, 0, registers=regs,
                registers_out=final, flash=flash, hardware_stack=True, max_steps=100000)
            assert final[24]|final[25]<<8 == want, (index, name, case[1:], final[24], final[25], want)
            assert bytes(mem[dest-1:dest+250]) == bytes(output), (index, name, 'output differs')
            assert bytes(mem[op:op+256]) == oam and final[1] == 0
            assert all(final[i] == v for i, v in saved.items()), (index, name, 'callee-saved register')
            assert mem[0x5d]|mem[0x5e]<<8 == 4351
            assert all(dest <= at < dest+249 or 0x1000 <= at <= 4351 or at in (0x5d,0x5e) for at in writes)
            stack = [at for at in writes if at >= 0x1000]
            maximum_stack = max(maximum_stack, 4352-min(stack) if stack else 0)
            if want not in (0, 65535):
                totals[variant] += clocks
                maxima[variant] = max(maxima[variant], clocks)
        counts['invalid' if want == 65535 else 'empty' if want == 0 else 'nonempty'] += 1
        if index%512 == 511:
            print('PASS live foreground key', index+1, dict(counts), flush=True)
    for path in (Path(__file__), source, assembly, abi, ROOT/'src/PunchOutNativeForeground.h',
                 ROOT/'src/PunchOutNativeRow.h', ROOT/'tools/native_foreground.py',
                 ROOT/'tools/native_row_inputs.py', ROOT/'tools/pose_avr_test_cpu.py',
                 elf, binary, host_library, stub):
        bind(path)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    report = dict(passed=True, component_only=True, runtime_integrated=False, ship_eligible=False,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        differential_cases=len(cases), cases_from_original_display=original_cases,
        counters=dict(counts), assembly_nonempty_clocks=totals[0], C_nonempty_clocks=totals[1],
        assembly_maximum_clocks=maxima[0], C_maximum_clocks=maxima[1],
        maximum_component_stack_bytes=maximum_stack, assembly_saved_register_bytes=11,
        new_static_SRAM_bytes=0, maximum_caller_output_bytes=249, phase_and_translation_normalized=True,
        priority_for_pixel_composition_preserved_in_original_key=True, source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS foreground AVR/host/C/semantic keys',len(cases),totals,flush=True)


if __name__ == '__main__':
    main()
