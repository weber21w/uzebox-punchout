#!/usr/bin/env python3
"""Verify the real handoff adapter/seed reader with host faults and AVR SPI."""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from allocate_native_video_seed import REGISTERS
from avr_tools import host_compiler, tool
from capture_bout_intros import capture
from pose_avr_test_cpu import load, run
from test_native_packet_raster import TimedSPI

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = 31232+480


def unpack_seed(image):
    size, count, match = struct.unpack_from('<HBB', image, DIRECTORY+4)
    raw = bytearray()
    for i in range(count):
        at = DIRECTORY+8+i*5
        address = int.from_bytes(image[at:at+3], 'little')
        length = struct.unpack_from('<H', image, at+3)[0]
        raw += image[address:address+length]
    assert len(raw) == size == 292 and raw[:4] == b'VH50'
    return match, raw


def relocated(image, pieces, bases=None):
    match, seed = unpack_seed(image)
    assert sum(pieces) == 292 and 1 <= len(pieces) <= 4
    bases = bases or [0x11000+i*0x1000 for i in range(len(pieces))]
    result = bytearray(image)
    directory = b'NV51'+struct.pack('<HBB', 292, len(pieces), match)
    start = 0
    for at, count in zip(bases, pieces):
        result[at:at+count] = seed[start:start+count]
        directory += at.to_bytes(3, 'little')+struct.pack('<H', count)
        start += count
    result[DIRECTORY:DIRECTORY+32] = directory.ljust(32, b'\0')
    return bytes(result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--lto', action='store_true')
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path, digest=None):
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        assert digest is None or actual == digest, path
        bindings[str(path.resolve())] = actual
        return raw

    manifest = json.loads(bind(a.layouts/'validation.json'))
    assert manifest['passed'] and manifest['extension'] == 'NV51'
    for path, digest in manifest['source_bindings'].items():
        bind(Path(path), digest)
    sources = [ROOT/'src'/name for name in ('PunchOutNativeVideoSeed.c',
        'PlayableNativeVideoSeed.c', 'PlayableNativeRows.c')]
    for path in [Path(__file__), *sources, ROOT/'src/PunchOutNativeVideoSeed.h',
                 ROOT/'src/PunchOutNativeVideo.h', ROOT/'src/PunchOutNativeRowStorage.h',
                 ROOT/'src/TripletAssets.h', ROOT/'kernel/spiram.s',
                 ROOT/'tools/pose_avr_test_cpu.py', ROOT/'tools/test_native_packet_raster.py']:
        bind(path)
    images = []
    for match in range(14):
        layout = json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        image = bind(a.layouts/f'fight-{match:02}.bin', layout['sha256'])
        encoded_match, seed = unpack_seed(image)
        entry = capture(match)['handoff_ram']
        assert encoded_match == match and seed[4:36] == bytes(entry[x] for x in REGISTERS)
        assert seed[36:] == entry[512:768]
        images.append(image)
    (out/'avr').mkdir(exist_ok=True)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    (out/'avr/pgmspace.h').write_text('''#pragma once
#ifdef __AVR__
#include_next <avr/pgmspace.h>
#else
#define PROGMEM
#define pgm_read_byte(p) (*(const unsigned char *)(p))
#endif
''')
    host = out/'host.c'
    host.write_text('''#include <string.h>
#include "PunchOutNativeVideo.h"
u8 image[131072],test_epoch,po_error,mode;
unsigned io_calls,epoch_calls,fault_at,epoch_fault_at,faults;
u8 *working;
u8 *PO_NativeVideo_Working(void){return working;}
u8 PO_NativeRowStorage_Epoch(void){
 ++epoch_calls;if(epoch_fault_at && epoch_calls==epoch_fault_at){++test_epoch;++faults;}
 return test_epoch;
}
u8 PO_NativeRowStorage_ReadPhysical(u32 a,u8 *to,u8 n){
 ++io_calls;
 if(!n || a>=131072UL || a+n>131072UL || (u32)(u16)a+n>65536UL)return 0;
 memcpy(to,image+a,n);
 if(mode==3 || (mode==1 && io_calls==fault_at)){++test_epoch;++faults;to[0]^=128;}
 if(mode==2 && io_calls==fault_at){to[0]^=128;return 0;}
 return 1;
}
u8 handoff(u8 match,u8 *ram,u16 size,u8 *oam){working=oam;return PO_NativeVideo_Handoff(match,ram,size);}
''')
    libpath = out/'seed.so'
    include = ['-I'+str(out), '-I'+str(ROOT/'src')]
    subprocess.run([host_compiler(), '-std=c99', '-O2', '-fPIC', '-shared', *include,
        *map(str, sources[:2]), str(host), '-o', str(libpath)], check=True)
    lib = C.CDLL(str(libpath))
    api = lib.handoff
    api.argtypes = [C.c_ubyte, C.c_void_p, C.c_uint16, C.c_void_p]
    api.restype = C.c_ubyte
    host_image = (C.c_ubyte*131072).in_dll(lib, 'image')
    controls = {name: C.c_uint.in_dll(lib, name) for name in
                ('io_calls', 'epoch_calls', 'fault_at', 'epoch_fault_at', 'faults')}
    byte_controls = {name: C.c_ubyte.in_dll(lib, name) for name in ('test_epoch', 'po_error', 'mode')}
    rng = random.Random(0x4695100)
    host_calls = host_faults = 0

    def host_call(image, match, physical=816, expected=0, mode=0, fault_at=0,
                  epoch_fault_at=0, start_epoch=0, size=2048, null_ram=False, null_oam=False):
        nonlocal host_calls, host_faults
        host_image[:] = image
        for value in controls.values():
            value.value = 0
        controls['fault_at'].value = fault_at
        controls['epoch_fault_at'].value = epoch_fault_at
        byte_controls['mode'].value = mode
        byte_controls['test_epoch'].value = start_epoch
        byte_controls['po_error'].value = 0
        before = rng.randbytes(physical)
        ram = (C.c_ubyte*(physical+2)).from_buffer_copy(b'\xa5'+before+b'\xa5')
        prior_oam = rng.randbytes(256)
        oam = (C.c_ubyte*258).from_buffer_copy(b'\xa5'+prior_oam+b'\xa5')
        result = api(match, None if null_ram else C.byref(ram, 1), size,
                     None if null_oam else C.byref(oam, 1))
        assert result == expected, ('host status', result, expected, match, mode, fault_at, epoch_fault_at)
        assert byte_controls['po_error'].value == (33 if expected else 0)
        want = bytearray(before)
        if not expected:
            _, seed = unpack_seed(image)
            for address, value in zip(REGISTERS, seed[4:36]):
                want[address] = value
            assert bytes(oam[1:257]) == seed[36:]
        assert bytes(ram[1:physical+1]) == want, ('RAM changed outside successful graphics commit', expected)
        assert ram[0] == ram[physical+1] == oam[0] == oam[257] == 165
        if expected in (1, 2):
            assert bytes(oam[1:257]) == prior_oam
        host_calls += 1
        host_faults += controls['faults'].value
        return controls['io_calls'].value, controls['epoch_calls'].value

    for match, image in enumerate(images):
        for physical in (816, 2048):
            host_call(image, match, physical)
        for wrong in range(14):
            if wrong != match:
                host_call(image, wrong, expected=2)
    valid = images[11]
    synthetics = [relocated(valid, lengths) for lengths in
        ((1, 1, 1, 289), (4, 31, 1, 256), (35, 1, 128, 128), (1, 34, 128, 129))]
    synthetics += [relocated(valid, (4, 288), [65532, 65536])]
    for _ in range(32):
        cuts = sorted(rng.sample(range(1, 292), 3))
        lengths = [right-left for left, right in zip([0, *cuts], [*cuts, 292])]
        synthetics.append(relocated(valid, lengths))
    for image in synthetics:
        host_call(image, 11)

    malformed = []
    def bad(label, at, value, image=valid):
        result = bytearray(image)
        result[at:at+len(value)] = value
        malformed.append((label, bytes(result)))
    for label, at, value in (
        ('image-magic', 32768, b'BAD!'), ('old-untagged-extension', DIRECTORY, b'NV50'),
        ('seed-size-small', DIRECTORY+4, struct.pack('<H', 291)),
        ('seed-size-large', DIRECTORY+4, struct.pack('<H', 293)),
        ('no-parts', DIRECTORY+6, b'\0'), ('too-many-parts', DIRECTORY+6, b'\5'),
        ('wrong-match', DIRECTORY+7, b'\0'), ('zero-part', DIRECTORY+11, b'\0\0'),
        ('too-long-part', DIRECTORY+11, struct.pack('<H', 293)),
        ('short-total', DIRECTORY+16, struct.pack('<H', 127)),
        ('outside-image', DIRECTORY+8, (131072).to_bytes(3, 'little')),
        ('u24-overflow', DIRECTORY+8, (0xffffff).to_bytes(3, 'little')),
        ('end-outside-image', DIRECTORY+8, (131000).to_bytes(3, 'little')),
        ('cross-bank', DIRECTORY+8, (65530).to_bytes(3, 'little')),
        ('directory-alias', DIRECTORY+8, DIRECTORY.to_bytes(3, 'little')),
        ('header-alias', DIRECTORY+8, (32768).to_bytes(3, 'little')),
        ('cache-alias', DIRECTORY+8, (33280).to_bytes(3, 'little'))):
        bad(label, at, value)
    first_at = int.from_bytes(valid[DIRECTORY+8:DIRECTORY+11], 'little')
    bad('overlapping-parts', DIRECTORY+13, (first_at+1).to_bytes(3, 'little'))
    bad('payload-magic', first_at, b'VH49')
    bad('height', first_at+4+13, b'\x09')
    bad('stride', first_at+4+14, b'\x01')
    bad('negative-stride', first_at+4+15, b'\0')
    bad('control-height-disagreement', first_at+4, bytes([valid[first_at+4]^32]))
    for label, image in malformed:
        host_call(image, 11, expected=2)
    io, epochs = host_call(valid, 11)
    for fault in range(1, io+1):
        host_call(valid, 11, mode=1, fault_at=fault)
        host_call(valid, 11, mode=2, fault_at=fault, expected=3)
    for fault in range(1, epochs+1):
        host_call(valid, 11, epoch_fault_at=fault)
    host_call(valid, 11, mode=1, fault_at=1, start_epoch=255)
    assert host_call(valid, 11, mode=3, expected=4)[0] == 3
    for kwargs in (dict(match=14), dict(match=255), dict(size=2047), dict(null_ram=True), dict(null_oam=True)):
        options = dict(match=11, expected=1)
        options.update(kwargs)
        assert host_call(valid, **options)[0] == 0
    print('PASS host', host_calls, 'calls;', host_faults, 'epoch faults', flush=True)

    shim = out/'avr.c'
    shim.write_text('''#include <uzebox.h>
volatile u8 po_epoch,po_error;
u8 *PO_NativeVideo_Working(void){return (u8*)0x400;}
''')
    flags = ['-mmcu=atmega644', '-Os', '-ffunction-sections', '-fdata-sections', *include,
             '-I'+str(ROOT/'kernel')]
    if a.lto:
        flags += ['-flto']
    compiler = subprocess.check_output([tool('avr-gcc'), '--version'], text=True).splitlines()[0]
    compat = []
    if int(subprocess.check_output([tool('avr-gcc'), '-dumpversion'], text=True).split('.')[0]) >= 16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat = ['-include', str(out/'compat.h')]
        bind(out/'compat.h')
    objects = []
    for path in [*sources, ROOT/'kernel/spiram.s', shim]:
        obj = out/(path.stem+'.o')
        extra = ['-x', 'assembler-with-cpp'] if path.suffix == '.s' else compat
        subprocess.run([tool('avr-gcc'), *flags, *extra, '-c', str(path), '-o', str(obj)], check=True)
        objects.append(obj)
    elf, binary = out/'seed.elf', out/'seed.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', *(['-flto'] if a.lto else []),
        '-Wl,--gc-sections,--relax,-e,PO_NativeVideoSeed_Load,-u,PO_NativeVideo_Handoff',
        *map(str, objects), '-lc', '-lgcc', '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    sections = subprocess.check_output([tool('avr-size'), '-A', str(elf)], text=True)
    sizes = {line.split()[0]: int(line.split()[1]) for line in sections.splitlines() if line.startswith('.')}
    assert sizes.get('.data', 0) == 0 and sizes.get('.bss', 0) == 2
    program, symbols = load(elf)
    flash = binary.read_bytes().ljust(65536, b'\0')
    mem = bytearray(65536)
    epoch_at, error_at = symbols['po_epoch'] & 65535, symbols['po_error'] & 65535
    max_stack = max_clocks = avr_calls = receive_faults = instruction_faults = 0
    minimum_gap = 999999
    ram_at, oam_at = 0x600, 0x400

    def avr_call(image, match, physical=816, expected=0, receive_fault=0,
                 step_fault=None, persistent=False, start_epoch=0, direct=None):
        nonlocal max_stack, max_clocks, avr_calls, receive_faults, instruction_faults, minimum_gap
        before = rng.randbytes(physical)
        mem[ram_at-1:ram_at+physical+1] = b'\xa5'+before+b'\xa5'
        prior_oam = rng.randbytes(256)
        mem[oam_at-1:oam_at+257] = b'\xa5'+prior_oam+b'\xa5'
        mem[0x5d:0x5f] = (4351).to_bytes(2, 'little')
        mem[0x22] = 0xb5
        mem[epoch_at], mem[error_at] = start_epoch, 0
        bus = TimedSPI(bytearray(image), mem)
        receives = steps = faults = 0
        last_receive_step = first_commit_step = None
        def read(at, clock):
            nonlocal receives, faults, last_receive_step
            value = bus.read(at, clock)
            if at == 0x4e:
                receives += 1
                last_receive_step = steps
                if persistent or receives == receive_fault:
                    mem[epoch_at] = (mem[epoch_at]+1) & 255
                    faults += 1
                    value ^= 128
            return value
        def hook(pc, cycles, registers, memory):
            nonlocal steps, faults, first_commit_step
            if steps == step_fault:
                memory[epoch_at] = (memory[epoch_at]+1) & 255
                faults += 1
            if first_commit_step is None and memory[ram_at+0x10] != before[0x10]:
                first_commit_step = steps
            steps += 1
        regs = {i: rng.randrange(256) for i in (*range(2, 18), 28, 29)}
        saved = dict(regs)
        regs.update({24: match, 22: ram_at&255, 23: ram_at>>8, 20: 0, 21: 8})
        name = 'PO_NativeVideo_Handoff'
        if direct is not None:
            name = 'PO_NativeVideoSeed_Load'
            regs.update({18: 0, 19: 4})
            regs.update(direct)
        final = {}
        result, clocks, _, writes, _ = run(program, symbols[name], mem, 0, 0, 0, 0,
            registers=regs, registers_out=final, flash=flash, hardware_stack=True,
            io_read=read, io_write=bus.write, instruction_hook=hook, max_steps=1000000)
        assert result == expected, ('AVR status', result, expected, match, receive_fault, step_fault)
        assert final[1] == 0 and all(final[i] == value for i, value in saved.items())
        assert mem[0x5d] | mem[0x5e] << 8 == 4351
        assert mem[error_at] == ((33 if expected else 0) if direct is None else 0)
        want = bytearray(before)
        if not expected:
            _, seed = unpack_seed(image)
            for address, value in zip(REGISTERS, seed[4:36]):
                want[address] = value
            assert mem[oam_at:oam_at+256] == seed[36:]
        assert mem[ram_at:ram_at+physical] == want, ('AVR RAM changed incorrectly', expected)
        assert mem[ram_at-1] == mem[ram_at+physical] == mem[oam_at-1] == mem[oam_at+256] == 165
        if expected in (1, 2):
            assert mem[oam_at:oam_at+256] == prior_oam
        allowed_ram = {ram_at+x for x in REGISTERS} if not expected else set()
        allowed = lambda at: at in allowed_ram or at == error_at or 0x20 <= at < 0x60 or \
            oam_at <= at < oam_at+256 or 0xf00 <= at <= 4351
        assert all(allowed(at) for at in writes), ('Unexpected AVR writes', [hex(at) for at in writes if not allowed(at)][:8])
        stack = [at for at in writes if 0xf00 <= at <= 4351]
        max_stack = max(max_stack, 4352-min(stack) if stack else 0)
        max_clocks = max(max_clocks, clocks)
        minimum_gap = min(minimum_gap, bus.minimum_read_gap)
        avr_calls += 1
        receive_faults += faults if step_fault is None else 0
        instruction_faults += faults if step_fault is not None else 0
        assert bytes(bus.image) == image
        return receives, steps, last_receive_step, first_commit_step, clocks, faults

    timings = []
    for match, image in enumerate(images):
        for physical in (816, 2048):
            call = avr_call(image, match, physical)
            timings.append(dict(match=match, physical_RAM_bytes=physical, clocks=call[4]))
        for wrong in range(14):
            if wrong != match:
                avr_call(image, wrong, expected=2)
    for image in synthetics:
        avr_call(image, 11)
    for label, image in malformed:
        avr_call(image, 11, expected=2)
    receives, steps, last_receive, commit, _, _ = avr_call(valid, 11)
    for fault in range(1, receives+1):
        assert avr_call(valid, 11, receive_fault=fault)[5] == 1
    late_steps = sorted(set(range(max(0, last_receive-4), min(steps, last_receive+32))) |
                        set(range(max(0, commit-4), steps)))
    for at in late_steps:
        assert avr_call(valid, 11, step_fault=at)[5] == 1
    avr_call(valid, 11, receive_fault=1, start_epoch=255)
    avr_call(valid, 11, persistent=True, expected=4)
    for replacement in ({24: 14}, {22: 0, 23: 0}, {20: 255, 21: 7}, {18: 0, 19: 0}):
        assert avr_call(valid, 11, expected=1, direct=replacement)[0] == 0
    for path in (host, shim, libpath, elf, binary, out/'uzebox.h', out/'avr/pgmspace.h'):
        bind(path)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    report = dict(passed=True, component_only=True, runtime_integrated=False, ship_eligible=False,
        compiler=compiler, LTO=a.lto, format='NV51/VH50', seed_bytes=292,
        host_calls=host_calls, host_epoch_faults=host_faults,
        AVR_calls=avr_calls, AVR_receive_faults=receive_faults,
        AVR_late_instruction_faults=instruction_faults, malformed_images=len(malformed),
        valid_synthetic_fragmentations=len(synthetics), profiles=14,
        physical_RAM_bytes_tested=[816, 2048], all_failures_preserve_all_RAM=True,
        OAM_may_be_partial_on_IO_or_interruption=True, real_kernel_SPI=True,
        completed_transfer_SPI_model=True, physical_AVR_stack=True,
        ABI_and_write_guards_verified=True, new_static_SRAM_bytes=0,
        caller_owned_OAM_bytes=256, provider_epoch_and_error_bytes=2,
        maximum_component_stack_bytes=max_stack, maximum_call_clocks=max_clocks,
        minimum_SPI_read_gap=minimum_gap, linked_test_text_bytes=binary.stat().st_size,
        per_profile_timings=timings, field469_and_full_target_timing_verified=False,
        source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS', {k: v for k, v in report.items() if k not in ('source_bindings', 'per_profile_timings')}, flush=True)


if __name__ == '__main__':
    main()
