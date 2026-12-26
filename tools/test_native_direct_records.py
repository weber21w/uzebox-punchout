#!/usr/bin/env python3
"""Exhaust every direct TR47 ID through C and actual AVR/SPI consumers."""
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


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts', type=Path, required=True)
    p.add_argument('--original', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--lto', action='store_true')
    a = p.parse_args();out = a.output.resolve();out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}
    def bind(path, digest=None):
        raw = path.read_bytes();actual = hashlib.sha256(raw).hexdigest()
        assert digest is None or actual == digest, path
        bindings[str(path.resolve())] = actual;return raw
    report = json.loads(bind(a.layouts/'validation.json'))
    assert report['passed'] and report['packet_directory'] == 'PT52'
    for path,digest in report['source_bindings'].items():bind(Path(path),digest)
    fixtures = []
    for case in report['cases']:
        match = case['match'];image = bind(a.layouts/f'fight-{match:02}.bin',case['sha256'])
        ids = json.loads(bind(a.layouts/f'virtual-to-id-{match:02}.json'))
        old = json.loads(bind(a.original/f'fight-{match:02}.json'))
        original = bind(a.original/f'fight-{match:02}.bin',old['sha256'])
        records = [None]*len(ids)
        for key,index in ids.items():records[index] = original[int(key):int(key)+22]
        fixtures.append((match,image,records))
    sources = [ROOT/'src'/name for name in ('PunchOutNativeDirectRecords.c','PunchOutNativePacket.c')]
    for path in [Path(__file__),*sources,ROOT/'src/PunchOutNativeDirectRecords.h',ROOT/'src/PunchOutNativePacket.h',
        ROOT/'src/PunchOutNativeRowStorage.h',ROOT/'src/TripletAssets.h',ROOT/'src/PlayableNativeRows.c',
        ROOT/'kernel/spiram.s',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_native_packet_raster.py']:
        bind(path)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim = out/'direct.c'
    shim.write_text('''#include "PunchOutNativeDirectRecords.h"
#ifndef __AVR__
#include <string.h>
u8 image[131072],po_epoch,mode;unsigned io_calls,epoch_calls,fault_at,epoch_fault_at,faults;
u8 PO_NativeRowStorage_Epoch(void){++epoch_calls;if(epoch_fault_at && epoch_calls==epoch_fault_at){++po_epoch;++faults;}return po_epoch;}
u8 PO_NativeRowStorage_ReadPhysical(u32 a,u8 *to,u8 n){
 ++io_calls;if(!n || a>=131072UL || a+n>131072UL || (u32)(u16)a+n>65536UL)return 0;
 memcpy(to,image+a,n);
 if(mode==3 || (mode==1 && io_calls==fault_at)){++po_epoch;++faults;to[0]^=128;}
 return !(mode==2 && io_calls==fault_at);
}
#else
volatile u8 po_epoch;
#endif
u8 state_size(void){return sizeof(PO_NativeDirectRecords);}
u8 span_size(void){return sizeof(PO_NativeDirectSpan);}
u8 error_of(PO_NativeDirectRecords *s){return s->error;}
''')
    include = ['-I'+str(out),'-I'+str(ROOT/'src')]
    libfile = out/'direct.so'
    subprocess.run([host_compiler(),'-O2','-fPIC','-shared',*include,*map(str,sources),str(shim),'-o',str(libfile)],check=True)
    lib = C.CDLL(str(libfile));init = lib.PO_NativeDirectRecords_Init
    init.argtypes = [C.c_void_p,C.c_ubyte];init.restype = C.c_ubyte
    decode = lib.PO_NativeDirectRecords_Decode;decode.argtypes = [C.c_void_p,C.c_uint32,C.c_void_p];decode.restype = C.c_ubyte
    describe = lib.PO_NativeDirectRecords_Describe;describe.argtypes = decode.argtypes;describe.restype = C.c_ubyte
    error = lib.error_of;error.argtypes = [C.c_void_p];error.restype = C.c_ubyte
    assert lib.state_size() == 16 and lib.span_size() == C.sizeof(Span)
    state = (C.c_ubyte*32)();sp = C.cast(C.byref(state,8),C.c_void_p)
    data = (C.c_ubyte*24)();dp = C.cast(C.byref(data,1),C.c_void_p)
    desc = (C.c_ubyte*24)();xp = C.cast(C.byref(desc,8),C.c_void_p)
    memory = (C.c_ubyte*131072).in_dll(lib,'image')
    counters = {name:C.c_uint.in_dll(lib,name) for name in ('io_calls','epoch_calls','fault_at','epoch_fault_at','faults')}
    mode = C.c_ubyte.in_dll(lib,'mode');epoch = C.c_ubyte.in_dll(lib,'po_epoch')
    host_records = host_faults = 0
    def controls():
        mode.value = 0
        for value in counters.values():value.value = 0
    def start(image, match, success=True):
        controls();memory[:] = image;state[:] = b'\xa5'*32
        assert bool(init(sp,match)) == success, ('Host Init',match)
        assert state[:8] == state[24:] == [165]*8
        if not success:assert state[:] == [165]*32
    def get(image, index, expected=None, failure=False):
        data[:] = b'\xa5'*24;desc[:] = b'\xa5'*24
        assert bool(decode(sp,index,dp)) == (not failure), ('Host Decode',index,error(sp))
        if failure:
            assert data[:] == [165]*24 and not describe(sp,index,xp) and desc[:] == [165]*24
        else:
            assert bytes(data[1:23]) == expected
            assert describe(sp,index,xp)
            span = C.cast(xp,C.POINTER(Span)).contents
            assert span.prefix+span.length <= 22
            assert bytes(span.prefix)+image[span.address:span.address+span.length]+bytes(22-span.prefix-span.length) == expected
            if not span.length:assert span.address == 0 and span.prefix == 22
        assert data[0] == data[23] == 165 and desc[:8] == desc[-8:] == [165]*8
    for match,image,records in fixtures:
        start(image,match)
        for index,record in enumerate(records):get(image,index,record);host_records += 1
        for bad in (len(records),65535,131072,0xffffffff):get(image,bad,failure=True);assert not error(sp)
        for wrong in range(14):
            if wrong != match:start(image,wrong,False)
        print('PASS host direct',match,len(records),flush=True)
    match,valid,records = fixtures[11]
    packet = (a.layouts/'packets-11.bin').read_bytes()
    def segmented(ends,bases):
        image = bytearray(valid);directory = b'PT52'+struct.pack('<HBB',len(packet),len(ends),match);begin = 0
        for end,at in zip(ends,bases):
            n = end-begin;image[at:at+n] = packet[begin:end]
            directory += struct.pack('<H',begin)+at.to_bytes(3,'little')+struct.pack('<H',n);begin = end-21
        image[DIRECTORY:DIRECTORY+43] = directory.ljust(43,b'\0');return bytes(image)
    synthetics = [segmented([22,23,24,len(packet)],[4096,8192,16384,65536]),
        segmented([20000,len(packet)],[0,65536]),segmented([10000,len(packet)],[55536,65536])]
    for image in synthetics:
        start(image,match)
        for index in range(0,len(records),31):get(image,index,records[index])
    physical = int.from_bytes(valid[DIRECTORY+10:DIRECTORY+13],'little');malformed = []
    for label,at,raw in (
        ('old-image',32768,b'PN45'),('old-virtual-format',DIRECTORY,b'PS52'),
        ('wrong-match',DIRECTORY+7,b'\0'),('no-parts',DIRECTORY+6,b'\0'),('many-parts',DIRECTORY+6,b'\6'),
        ('first-logical',DIRECTORY+8,b'\1\0'),('zero-length',DIRECTORY+13,b'\0\0'),
        ('outside-image',DIRECTORY+10,(131072).to_bytes(3,'little')),
        ('bank-crossing',DIRECTORY+10,(65530).to_bytes(3,'little')),
        ('directory-alias',DIRECTORY+10,DIRECTORY.to_bytes(3,'little')),
        ('cache-alias',DIRECTORY+10,(33280).to_bytes(3,'little')),
        ('bad-packet',physical,b'BAD!'),('no-records',physical+4,b'\0\0'),
        ('index',physical+6,b'\0\0'),('pool',physical+8,b'\0\0'),('end',physical+10,b'\0\0')):
        image = bytearray(valid);image[at:at+len(raw)] = raw;malformed.append((label,bytes(image)))
    for label,image in malformed:start(image,match,False)
    start(valid,match);controls();assert decode(sp,31,dp);ios = counters['io_calls'].value
    for when in range(1,ios+1):
        start(valid,match);controls();mode.value = 1;counters['fault_at'].value = when
        get(valid,31,records[31]);host_faults += counters['faults'].value
        start(valid,match);controls();mode.value = 2;counters['fault_at'].value = when
        get(valid,31,failure=True);assert error(sp) == 2
        controls();get(valid,31,failure=True)
    start(valid,match);controls();get(valid,31,records[31]);epochs = counters['epoch_calls'].value
    for when in range(1,epochs+1):
        start(valid,match);controls();counters['epoch_fault_at'].value = when
        get(valid,31,records[31]);host_faults += counters['faults'].value
    start(valid,match);controls();mode.value = 3;get(valid,31,failure=True);assert error(sp) == 3
    controls();get(valid,31,records[31])

    flags = ['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections',*include,'-I'+str(ROOT/'kernel')]
    if a.lto:flags += ['-flto']
    compiler = subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    compat = []
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0]) >= 16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat = ['-include',str(out/'compat.h')];bind(out/'compat.h')
    objects = []
    for path in [*sources,ROOT/'src/PlayableNativeRows.c',ROOT/'kernel/spiram.s',shim]:
        obj = out/(path.stem+'.o');extra = ['-x','assembler-with-cpp'] if path.suffix == '.s' else compat
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    elf,binary = out/'direct.elf',out/'direct.bin'
    roots = ('PO_NativeDirectRecords_Init','PO_NativeDirectRecords_Decode','PO_NativeDirectRecords_Describe','state_size','span_size','error_of')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',*(['-flto'] if a.lto else []),
        '-Wl,--gc-sections,--relax,-e,PO_NativeDirectRecords_Init',*['-Wl,-u,'+name for name in roots],
        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    sections = subprocess.check_output([tool('avr-size'),'-A',str(elf)],text=True)
    sizes = {line.split()[0]:int(line.split()[1]) for line in sections.splitlines() if line.startswith('.')}
    assert sizes.get('.data',0) == 0 and sizes.get('.bss',0) == 1
    program,symbols = load(elf);flash = binary.read_bytes().ljust(65536,b'\0')
    mem = bytearray(65536);mem[0x5d:0x5f] = (4351).to_bytes(2,'little');mem[0x22] = 0xb5
    state_at,output_at = 0x600,0x800;epoch_at = symbols['po_epoch']&65535
    bus = TimedSPI(bytearray(valid),mem);armed = permanent = 0
    max_stack = calls = faults = receives = 0;min_gap = 999999;rng = random.Random(0x4695220)
    def io_read(at,clock):
        nonlocal armed,faults,receives
        value = bus.read(at,clock)
        if at == 0x4e:receives += 1
        if at == 0x4e and (armed or permanent):
            if armed:armed -= 1
            if permanent or not armed:mem[epoch_at] = (mem[epoch_at]+1)&255;faults += 1;value ^= 128
        return value
    def call(name,args):
        nonlocal calls,max_stack,min_gap
        registers = {i:rng.randrange(256) for i in (*range(2,18),28,29)};saved = dict(registers);registers.update(args);final = {}
        value,clocks,_,writes,_ = run(program,symbols[name],mem,0,0,0,0,registers=registers,registers_out=final,
            flash=flash,hardware_stack=True,io_read=io_read,io_write=bus.write,max_steps=1000000)
        assert final[1] == 0 and all(final[i] == value for i,value in saved.items() if i not in args)
        assert mem[0x5d]|mem[0x5e]<<8 == 4351
        assert all(0x20<=at<0x60 or state_at<=at<state_at+16 or output_at<=at<output_at+22 or 0xf00<=at<=4351 for at in writes)
        stack = [at for at in writes if 0xf00<=at<=4351]
        max_stack = max(max_stack,4352-min(stack) if stack else 0);calls += 1;min_gap = min(min_gap,bus.minimum_read_gap)
        return value,clocks
    assert call('state_size',{})[0] == 16 and call('span_size',{})[0] == 6
    def avr_start(image,match,success=True):
        nonlocal bus
        bus = TimedSPI(bytearray(image),mem);mem[state_at-1:state_at+17] = b'\xa5'*18
        value,clocks = call('PO_NativeDirectRecords_Init',{24:0,25:6,22:match})
        assert bool(value) == success
        assert mem[state_at-1] == mem[state_at+16] == 165
        if not success:assert mem[state_at:state_at+16] == b'\xa5'*16
        return clocks
    def avr_get(image,index,expected=None,failure=False):
        args = {24:0,25:6,20:index&255,21:(index>>8)&255,22:(index>>16)&255,23:(index>>24)&255,18:0,19:8}
        mem[output_at-1:output_at+23] = b'\xa5'*24
        value,dc = call('PO_NativeDirectRecords_Decode',args)
        assert bool(value) == (not failure), ('AVR Decode',index,mem[state_at+15])
        if failure:assert mem[output_at:output_at+22] == b'\xa5'*22;return dc,0
        assert mem[output_at:output_at+22] == expected
        mem[output_at-1:output_at+23] = b'\xa5'*24
        value,sc = call('PO_NativeDirectRecords_Describe',args);assert value
        address = int.from_bytes(mem[output_at:output_at+4],'little');prefix,length = mem[output_at+4:output_at+6]
        assert prefix+length <= 22
        assert bytes(prefix)+image[address:address+length]+bytes(22-prefix-length) == expected
        assert mem[output_at-1] == mem[output_at+22] == 165 and mem[output_at+6:output_at+22] == b'\xa5'*16
        return dc,sc
    timings = [];avr_records = 0
    for match,image,records in fixtures:
        ic = avr_start(image,match);dc = sc = 0
        for index,record in enumerate(records):
            d,s = avr_get(image,index,record);dc = max(dc,d);sc = max(sc,s);avr_records += 1
        for bad in (len(records),65535,131072,0xffffffff):avr_get(image,bad,failure=True);assert not mem[state_at+15]
        timings.append(dict(match=match,records=len(records),init_clocks=ic,max_decode_clocks=dc,max_describe_clocks=sc))
        print('PASS AVR direct',match,len(records),'clocks',dc,sc,flush=True)
    match,valid,records = fixtures[11]
    for image in synthetics:
        avr_start(image,match)
        for index in range(0,len(records),31):avr_get(image,index,records[index])
    for label,image in malformed:avr_start(image,match,False)
    avr_start(valid,match)
    before = receives;avr_get(valid,31,records[31]);receive_count = receives-before
    assert receive_count > 0
    for when in range(1,receive_count+1):
        armed = when;avr_get(valid,31,records[31]);assert not armed
    permanent = 1;avr_get(valid,31,failure=True);assert mem[state_at+15] == 3
    permanent = 0;avr_get(valid,31,records[31])
    for path in (shim,libfile,elf,binary,out/'uzebox.h'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result = dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=compiler,LTO=a.lto,
        host_all_records=host_records,host_faults=host_faults,AVR_all_records=avr_records,AVR_all_records_exhaustive=True,
        AVR_calls=calls,AVR_receive_faults=faults,profiles=14,malformed_initializers=len(malformed),synthetic_segmentations=len(synthetics),
        caller_state_bytes=16,caller_cache_bytes=0,new_static_SRAM_bytes=0,physical_kernel_SPI=True,timed_completed_transfers=True,
        atomic_outputs_and_ABI_guards=True,maximum_component_stack_bytes=max_stack,minimum_SPI_read_gap=min_gap,
        linked_test_text_bytes=binary.stat().st_size,per_profile_timings=timings,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS direct records',avr_records,'records;',max_stack,'stack;',binary.stat().st_size,'text',flush=True)


if __name__=='__main__':main()
