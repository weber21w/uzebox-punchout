#!/usr/bin/env python3
"""Execute PN52 virtual-record resolution and physical trimmed spans on AVR."""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import host_compiler, tool
from pose_avr_test_cpu import load, run
from test_native_packet_raster import TimedSPI

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = 31232+437


class Span(C.Structure):
    _fields_ = [('address', C.c_uint32), ('prefix', C.c_ubyte), ('length', C.c_ubyte)]


def stream(image):
    size, count = struct.unpack_from('<HB', image, DIRECTORY+4)
    out = bytearray(size)
    for i in range(count):
        at = DIRECTORY+8+i*7
        logical = struct.unpack_from('<H', image, at)[0]
        physical = int.from_bytes(image[at+2:at+5], 'little')
        n = struct.unpack_from('<H', image, at+5)[0]
        out[logical:logical+n] = image[physical:physical+n]
    return bytes(out)


def resegment(image, ends, bases):
    raw = stream(image)
    assert ends[-1] == len(raw) and len(ends) == len(bases)
    result = bytearray(image)
    directory = b'PS52'+struct.pack('<HBB', len(raw), len(ends), image[DIRECTORY+7])
    begin = 0
    for end, physical in zip(ends, bases):
        n = end-begin
        assert n >= 22 and physical//65536 == (physical+n-1)//65536
        result[physical:physical+n] = raw[begin:end]
        directory += struct.pack('<H', begin)+physical.to_bytes(3, 'little')+struct.pack('<H', n)
        begin = end-21
    result[DIRECTORY:DIRECTORY+43] = directory.ljust(43, b'\0')
    return bytes(result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts', type=Path, required=True)
    p.add_argument('--original', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--lto', action='store_true')
    a = p.parse_args()
    out = a.output.resolve();out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}
    def bind(path, digest=None):
        raw = path.read_bytes();actual = hashlib.sha256(raw).hexdigest()
        assert digest is None or actual == digest, path
        bindings[str(path.resolve())] = actual
        return raw
    manifest = json.loads(bind(a.layouts/'validation.json'))
    assert manifest['passed'] and manifest['image_ABI'] == 'PN52'
    for path, digest in manifest['source_bindings'].items():bind(Path(path), digest)
    sources = [ROOT/'src'/name for name in ('PunchOutNativePackedRecords.c', 'PunchOutNativePacket.c')]
    for path in [Path(__file__), *sources, ROOT/'src/PunchOutNativePackedRecords.h',
        ROOT/'src/PunchOutNativePacket.h', ROOT/'src/PunchOutNativeRowStorage.h',
        ROOT/'src/TripletAssets.h', ROOT/'src/PlayableNativeRows.c', ROOT/'kernel/spiram.s',
        ROOT/'tools/pose_avr_test_cpu.py', ROOT/'tools/test_native_packet_raster.py']:
        bind(path)
    fixtures = []
    for case in manifest['cases']:
        match = case['match']
        image = bind(a.layouts/f'fight-{match:02}.bin', case['sha256'])
        keys = json.loads(bind(a.layouts/f'keys-{match:02}.json'))
        original_layout = json.loads(bind(a.original/f'fight-{match:02}.json'))
        original = bind(a.original/f'fight-{match:02}.bin', original_layout['sha256'])
        fixtures.append((match, image, keys, {key: original[key:key+22] for key in keys}))
    (out/'avr').mkdir(exist_ok=True)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim = out/'records.c'
    shim.write_text('''#include "PunchOutNativePackedRecords.h"
#ifndef __AVR__
#include <string.h>
u8 image[131072],po_epoch,mode;unsigned io_calls,epoch_calls,fault_at,epoch_fault_at,faults;
u8 *poison;
static void fault(void){++po_epoch;++faults;if(poison)memset(poison,205,16);}
u8 PO_NativeRowStorage_Epoch(void){++epoch_calls;if(epoch_fault_at && epoch_calls==epoch_fault_at)fault();return po_epoch;}
u8 PO_NativeRowStorage_ReadPhysical(u32 at,u8 *to,u8 n){
 ++io_calls;if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)return 0;
 memcpy(to,image+at,n);
 if(mode==3 || (mode==1 && io_calls==fault_at)){fault();to[0]^=128;}
 if(mode==2 && io_calls==fault_at)return 0;
 return 1;
}
#else
volatile u8 po_epoch;
#endif
u8 state_size(void){return sizeof(PO_NativePackedRecords);}
u8 span_size(void){return sizeof(PO_NativePackedSpan);}
u8 error_of(PO_NativePackedRecords *s){return s->error;}
void invalidate(PO_NativePackedRecords *s){s->cache_valid=0;}
''')
    include = ['-I'+str(out), '-I'+str(ROOT/'src')]
    libfile = out/'records.so'
    subprocess.run([host_compiler(), '-O2', '-fPIC', '-shared', *include,
        *map(str, sources), str(shim), '-o', str(libfile)], check=True)
    lib = C.CDLL(str(libfile))
    init = lib.PO_NativePackedRecords_Init;init.argtypes = [C.c_void_p, C.c_void_p, C.c_ubyte];init.restype = C.c_ubyte
    decode = lib.PO_NativePackedRecords_Decode;decode.argtypes = [C.c_void_p, C.c_uint32, C.c_void_p];decode.restype = C.c_ubyte
    describe = lib.PO_NativePackedRecords_Describe;describe.argtypes = decode.argtypes;describe.restype = C.c_ubyte
    error = lib.error_of;error.argtypes = [C.c_void_p];error.restype = C.c_ubyte
    invalidate = lib.invalidate;invalidate.argtypes = [C.c_void_p]
    size = lib.state_size();assert size <= 64 and lib.span_size() == C.sizeof(Span)
    state = (C.c_ubyte*80)();sp = C.cast(C.byref(state, 8), C.c_void_p)
    cache = (C.c_ubyte*18)();cp = C.cast(C.byref(cache, 1), C.c_void_p)
    data = (C.c_ubyte*24)();dp = C.cast(C.byref(data, 1), C.c_void_p)
    desc = (C.c_ubyte*(C.sizeof(Span)+16))();xp = C.cast(C.byref(desc, 8), C.c_void_p)
    image_memory = (C.c_ubyte*131072).in_dll(lib, 'image')
    values = {name: C.c_uint.in_dll(lib, name) for name in ('io_calls', 'epoch_calls', 'fault_at', 'epoch_fault_at', 'faults')}
    mode = C.c_ubyte.in_dll(lib, 'mode');po_epoch = C.c_ubyte.in_dll(lib, 'po_epoch')
    poison = C.c_void_p.in_dll(lib, 'poison')
    host_records = host_faults = 0
    def controls():
        mode.value = 0
        for value in values.values():value.value = 0
    def start(image, match, success=True):
        controls();poison.value = None;image_memory[:] = image
        state[:] = b'\xa5'*80;cache[:] = b'\xa5'*18
        ok = init(sp, cp, match)
        assert bool(ok) == success, ('Host Init', match, ok)
        assert bytes(state[:8]) == bytes(state[8+size:])[:8] == b'\xa5'*8
        assert cache[:] == [165]*18
        if not success:assert state[:] == [165]*80
        poison.value = cp.value
    def get(image, key, want=None, failure=False):
        data[:] = b'\xa5'*24;desc[:] = b'\xa5'*len(desc)
        ok = decode(sp, key, dp)
        assert bool(ok) == (not failure), ('Host Decode', key, ok, error(sp))
        if failure:
            assert data[:] == [165]*24
            assert not describe(sp, key, xp)
            assert desc[:] == [165]*len(desc)
        else:
            assert bytes(data[1:23]) == want
            assert describe(sp, key, xp)
            span = C.cast(xp, C.POINTER(Span)).contents
            assert span.prefix+span.length <= 22
            raw = bytes(span.prefix)+image[span.address:span.address+span.length]+bytes(22-span.prefix-span.length)
            assert raw == want
            if not span.length:assert span.address == 0 and span.prefix == 22
        assert data[0] == data[23] == cache[0] == cache[17] == 165
        assert desc[:8] == desc[-8:] == [165]*8
    for match, image, keys, records in fixtures:
        start(image, match)
        for key in keys:
            get(image, key, records[key]);host_records += 1
        for key in (0, 131071, 131072, 0xffffffff):
            if key not in records:get(image, key, failure=True);assert not error(sp)
        for wrong in range(14):
            if wrong != match:start(image, wrong, False)
        print('PASS host records', match, len(keys), flush=True)
    match, valid, keys, records = fixtures[11]
    raw = stream(valid);packet_at = struct.unpack_from('<H', raw, 12)[0]
    synthetics = [resegment(valid, [22, 23, 24, len(raw)], [4096, 8192, 16384, 65536]),
        resegment(valid, [20000, len(raw)], [0, 65536]),
        resegment(valid, [10000, len(raw)], [55536, 65536])]
    for image in synthetics:
        start(image, match)
        for key in keys[::31]:get(image, key, records[key])
    malformed = []
    def bad(label, at, replacement):
        image = bytearray(valid);image[at:at+len(replacement)] = replacement
        malformed.append((label, bytes(image)))
    physical = int.from_bytes(valid[DIRECTORY+10:DIRECTORY+13], 'little')
    for label, at, replacement in (
        ('legacy-image', 32768, b'PN45'), ('bad-directory', DIRECTORY, b'BAD!'),
        ('wrong-profile', DIRECTORY+7, b'\0'), ('no-segments', DIRECTORY+6, b'\0'),
        ('many-segments', DIRECTORY+6, b'\6'), ('nonzero-first-logical', DIRECTORY+8, b'\1\0'),
        ('short-segment', DIRECTORY+13, b'\x15\0'),
        ('outside-image', DIRECTORY+10, (131072).to_bytes(3, 'little')),
        ('cross-bank', DIRECTORY+10, (65530).to_bytes(3, 'little')),
        ('directory-alias', DIRECTORY+10, DIRECTORY.to_bytes(3, 'little')),
        ('cache-alias', DIRECTORY+10, (33280).to_bytes(3, 'little')),
        ('bad-wrapper', physical, b'BAD!'), ('bad-wrapper-match', physical+4, b'\0'),
        ('wrong-shift', physical+5, b'\6'), ('zero-rows', physical+6, b'\0\0'),
        ('wrong-map', physical+8, b'\x15\0'), ('wrong-delta', physical+10, b'\0\0'),
        ('wrong-packet', physical+12, b'\0\0'), ('wrong-total', physical+14, b'\0\0'),
        ('wrong-blocks', physical+16, b'\0\0'), ('reserved', physical+18, b'\1\0'),
        ('first-key-outside', physical+20, (131072).to_bytes(3, 'little')),
        ('first-offset', physical+23, b'\1\0'), ('checkpoint-order', physical+25, b'\0\0\0'),
        ('checkpoint-offset-order', physical+28, b'\0\0'),
        ('bad-packet', physical+packet_at, b'BAD!'),
        ('packet-row-count', physical+packet_at+4, b'\1\0'),
        ('packet-directory', physical+packet_at+6, b'\0\0'),
        ('packet-pool', physical+packet_at+8, b'\0\0'),
        ('packet-end', physical+packet_at+10, b'\0\0')):
        bad(label, at, replacement)
    for label, image in malformed:start(image, match, False)
    # Every selected operation is atomic, including corrupted caches after an
    # IRQ. Permanent IO/format is sticky; interruption can recover on retry.
    selected = keys[31]
    start(valid, match);controls();data[:] = b'\xa5'*24
    assert decode(sp, selected, dp)
    io = values['io_calls'].value
    for when in range(1, io+1):
        start(valid, match);mode.value = 1;values['io_calls'].value = 0;values['fault_at'].value = when
        get(valid, selected, records[selected]);host_faults += values['faults'].value
        start(valid, match);mode.value = 2;values['io_calls'].value = 0;values['fault_at'].value = when
        data[:] = b'\xa5'*24
        assert not decode(sp, selected, dp) and data[:] == [165]*24 and error(sp) == 2, ('IO fault', when, error(sp))
        controls();get(valid, selected, failure=True)
    start(valid, match);controls();get(valid, selected, records[selected]);epochs = values['epoch_calls'].value
    for when in range(1, epochs+1):
        start(valid, match);values['epoch_calls'].value = 0;values['epoch_fault_at'].value = when
        get(valid, selected, records[selected]);host_faults += values['faults'].value
    start(valid, match);mode.value = 3
    data[:] = b'\xa5'*24;assert not decode(sp, selected, dp) and error(sp) == 3 and data[:] == [165]*24
    controls();get(valid, selected, records[selected])
    print('PASS host faults', host_faults, flush=True)

    compiler = subprocess.check_output([tool('avr-gcc'), '--version'], text=True).splitlines()[0]
    flags = ['-mmcu=atmega644', '-Os', '-ffunction-sections', '-fdata-sections', *include, '-I'+str(ROOT/'kernel')]
    if a.lto:flags += ['-flto']
    compat = []
    if int(subprocess.check_output([tool('avr-gcc'), '-dumpversion'], text=True).split('.')[0]) >= 16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat = ['-include', str(out/'compat.h')];bind(out/'compat.h')
    objects = []
    for source in [*sources, ROOT/'src/PlayableNativeRows.c', ROOT/'kernel/spiram.s', shim]:
        obj = out/(source.stem+'.o')
        extra = ['-x', 'assembler-with-cpp'] if source.suffix == '.s' else compat
        subprocess.run([tool('avr-gcc'), *flags, *extra, '-c', str(source), '-o', str(obj)], check=True);objects.append(obj)
    elf, binary = out/'records.elf', out/'records.bin'
    roots = ['PO_NativePackedRecords_Init', 'PO_NativePackedRecords_Decode', 'PO_NativePackedRecords_Describe', 'state_size', 'span_size', 'error_of', 'invalidate']
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', *(['-flto'] if a.lto else []),
        '-Wl,--gc-sections,--relax,-e,PO_NativePackedRecords_Init', *['-Wl,-u,'+x for x in roots],
        *map(str, objects), '-lc', '-lgcc', '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    sections = subprocess.check_output([tool('avr-size'), '-A', str(elf)], text=True)
    sizes = {line.split()[0]: int(line.split()[1]) for line in sections.splitlines() if line.startswith('.')}
    assert sizes.get('.data', 0) == 0 and sizes.get('.bss', 0) == 1
    program, symbols = load(elf);flash = binary.read_bytes().ljust(65536, b'\0')
    mem = bytearray(65536);mem[0x5d:0x5f] = (4351).to_bytes(2, 'little');mem[0x22] = 0xb5
    state_at, cache_at, output_at = 0x600, 0x700, 0x800
    epoch_at = symbols['po_epoch'] & 65535
    rng = random.Random(0x4695200)
    maximum_stack = maximum_clocks = calls = receive_faults = minimum_gap = 0
    minimum_gap = 999999
    bus = TimedSPI(bytearray(valid), mem)
    armed = permanent = 0
    def read(at, clock):
        nonlocal armed, receive_faults
        value = bus.read(at, clock)
        if at == 0x4e and (armed or permanent):
            if armed:armed -= 1
            if permanent or not armed:
                mem[epoch_at] = (mem[epoch_at]+1)&255
                mem[cache_at:cache_at+16] = b'\xcd'*16
                receive_faults += 1;return value^128
        return value
    def call(name, arguments):
        nonlocal maximum_stack, maximum_clocks, calls, minimum_gap
        registers = {i: rng.randrange(256) for i in (*range(2, 18), 28, 29)}
        saved = dict(registers);registers.update(arguments);final = {}
        result, clocks, _, writes, _ = run(program, symbols[name], mem, 0, 0, 0, 0,
            registers=registers, registers_out=final, flash=flash, hardware_stack=True,
            io_read=read, io_write=bus.write, max_steps=1000000)
        assert final[1] == 0 and all(final[i] == value for i, value in saved.items() if i not in arguments)
        assert mem[0x5d] | mem[0x5e]<<8 == 4351
        allowed = lambda at:0x20<=at<0x60 or state_at<=at<state_at+27 or cache_at<=at<cache_at+16 or output_at<=at<output_at+22 or 0xf00<=at<=4351
        assert all(allowed(at) for at in writes), ('Unexpected writes', name, [hex(at) for at in writes if not allowed(at)][:8])
        stack = [at for at in writes if 0xf00<=at<=4351]
        maximum_stack = max(maximum_stack, 4352-min(stack) if stack else 0)
        maximum_clocks = max(maximum_clocks, clocks);calls += 1
        minimum_gap = min(minimum_gap, bus.minimum_read_gap)
        return result, clocks
    assert call('state_size', {})[0] == 27 and call('span_size', {})[0] == 6
    def avr_start(image, match, success=True):
        nonlocal bus
        bus = TimedSPI(bytearray(image), mem)
        mem[state_at-1:state_at+28] = b'\xa5'*29;mem[cache_at-1:cache_at+17] = b'\xa5'*18
        ok, clocks = call('PO_NativePackedRecords_Init', {24:0,25:6,22:0,23:7,20:match})
        assert bool(ok) == success, ('AVR Init', match, ok)
        assert mem[state_at-1] == mem[state_at+27] == mem[cache_at-1] == mem[cache_at+16] == 165
        if not success:assert mem[state_at:state_at+27] == b'\xa5'*27
        return clocks
    def avr_get(image, key, expected=None, failure=False):
        args = {24:0,25:6,20:key&255,21:(key>>8)&255,22:(key>>16)&255,23:(key>>24)&255,18:0,19:8}
        mem[output_at-1:output_at+23] = b'\xa5'*24
        ok, clocks = call('PO_NativePackedRecords_Decode', args)
        assert bool(ok) == (not failure), ('AVR Decode', key, ok, mem[state_at+26])
        assert mem[output_at-1] == mem[output_at+22] == mem[cache_at-1] == mem[cache_at+16] == 165
        if failure:
            assert mem[output_at:output_at+22] == b'\xa5'*22;return clocks
        assert mem[output_at:output_at+22] == expected, ('AVR pixels', key)
        mem[output_at-1:output_at+23] = b'\xa5'*24
        assert call('PO_NativePackedRecords_Describe', args)[0]
        address = int.from_bytes(mem[output_at:output_at+4], 'little')
        prefix, length = mem[output_at+4:output_at+6]
        assert prefix+length <= 22
        assert bytes(prefix)+image[address:address+length]+bytes(22-prefix-length) == expected
        assert mem[output_at+6:output_at+22] == b'\xa5'*16
        assert mem[output_at-1] == mem[output_at+22] == 165
        return clocks
    avr_records = 0;timings = []
    for match, image, keys, records in fixtures:
        init_clocks = avr_start(image, match)
        # Every checkpoint boundary/last delta plus deterministic random rows.
        chosen = set(keys[::32]) | set(keys[31::32]) | {keys[-1]}
        chosen.update(rng.sample(keys, min(64, len(keys))))
        maximum = 0
        for key in sorted(chosen):maximum = max(maximum, avr_get(image, key, records[key]));avr_records += 1
        for key in (0, 131071, 131072, 0xffffffff):
            if key not in records:avr_get(image, key, failure=True);assert mem[state_at+26] == 0
        timings.append(dict(match=match, records=len(chosen), initialization_clocks=init_clocks, maximum_decode_clocks=maximum))
        print('PASS AVR records', match, len(chosen), flush=True)
    match, valid, keys, records = fixtures[11]
    for image in synthetics:
        avr_start(image, match)
        for key in keys[::97]:avr_get(image, key, records[key])
    for label, image in malformed:avr_start(image, match, False)
    avr_start(valid, match)
    for when in (1, 4, 16, 32):
        call('invalidate', {24:0,25:6});armed = when
        avr_get(valid, keys[31], records[keys[31]]);assert not armed
    permanent = 1;call('invalidate', {24:0,25:6});avr_get(valid, keys[31], failure=True)
    assert mem[state_at+26] == 3
    permanent = 0;avr_get(valid, keys[31], records[keys[31]])
    for path in (shim, libfile, elf, binary, out/'uzebox.h'):bind(path)
    for path, digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    report = dict(passed=True, component_only=True, runtime_integrated=False, ship_eligible=False,
        compiler=compiler, LTO=a.lto, host_all_records=host_records, host_epoch_faults=host_faults,
        AVR_sampled_records=avr_records, AVR_calls=calls, AVR_receive_faults=receive_faults,
        AVR_all_records_exhaustive=False, profiles=14, malformed_initializers=len(malformed),
        synthetic_segmentations=len(synthetics), physical_kernel_SPI=True, timed_completed_transfers=True,
        ABI_stack_and_guards_verified=True, output_atomic_on_failure=True,
        caller_state_bytes=27, caller_cache_bytes=16, new_static_SRAM_bytes=0,
        maximum_component_stack_bytes=maximum_stack, maximum_call_clocks=maximum_clocks,
        minimum_SPI_read_gap=minimum_gap, linked_test_text_bytes=binary.stat().st_size,
        per_profile_timings=timings, source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS', {k:v for k,v in report.items() if k not in ('source_bindings','per_profile_timings')}, flush=True)


if __name__ == '__main__':main()
