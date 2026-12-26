#!/usr/bin/env python3
"""Run the unchanged pixel/input differential through the C lookup and reader.

The adapter only translates the C result's calibrated operands for the existing
independent pixel oracle. Host tests use exact allocated PN45 images. A separate
AVR pass links the physical SPI provider and exercises the same resolve path.
The predictor uses caller-owned reader state; publication remains a test shim.
"""
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import sys

from avr_tools import host_compiler,tool
from native_row_packed import UnknownRow
from pose_avr_test_cpu import load,run
from test_triplet_video import Bus
import test_native_row_packed as shared

ROOT=Path(__file__).resolve().parents[1]


def main():
    # Additional options are consumed here; the shared oracle sees exactly its
    # original --packed/--output arguments and unchanged reference algorithm.
    lto='--lto' in sys.argv
    if lto:sys.argv.remove('--lto')
    argv=list(sys.argv);position=argv.index('--layouts');layouts=Path(argv[position+1]);del sys.argv[position:position+2]
    packed=Path(sys.argv[sys.argv.index('--packed')+1]);out=Path(sys.argv[sys.argv.index('--output')+1]).resolve();out.mkdir(parents=True,exist_ok=True)
    bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    layout_manifest=json.loads(bind(layouts/'validation.json'));assert layout_manifest['passed'] and layout_manifest['image_ABI']=='PN45'
    for path,digest in layout_manifest['source_bindings'].items():assert hashlib.sha256(bind(Path(path))).hexdigest()==digest
    sources=[ROOT/'src'/name for name in ('PunchOutNativeRowStorage.c','PunchOutNativeRowLookup.c','PunchOutNativeRowPredict.c')]
    for path in sources:bind(path)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    wrapper=out/'resolve.c';wrapper.write_text('''#include <string.h>
#include "PunchOutNativeRowLookup.h"
#include "PunchOutNativeRowPredict.h"
#ifndef __AVR__
u8 image[131072];u8 po_epoch;
u8 PO_NativeRowStorage_Epoch(void){return po_epoch;}
u8 PO_NativeRowStorage_ReadPhysical(u32 at,u8 *to,u8 n){
 if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)return 0;
 memcpy(to,image+at,n);return 1;
}
#else
volatile u8 po_epoch;
#endif
volatile u8 test_stage;
u8 resolve(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,u16 length,PO_NativeRowProgram *to){
 PO_NativeRowSelection selected;PO_NativeRowProgram value={0};
 test_stage=1;
 if(!PO_NativeRowLookup_Find(s,key,fg,length,&selected)){test_stage=0;return 0;}
 test_stage=2;
 u8 ok=(selected.flags&PO_ROW_SELECTION_BLANK) || PO_NativeRowPredict_DecodeStorage(s,selected.address,selected.bytes,selected.count,selected.index,&value);
 test_stage=0;
 if(!ok || s->error)return 0;
 *to=value;return 1;
}
u8 stream_rows(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,u16 length,PO_NativeRowProgram *to){
 PO_NativeRowSelection selected;PO_NativeRowPredictState state;
 if(!PO_NativeRowLookup_Find(s,key,fg,length,&selected))return 0;
 if(selected.flags&PO_ROW_SELECTION_BLANK){memset(to,0,8*sizeof(*to));return 8;}
 if(!PO_NativeRowPredict_BeginStorage(&state,s,selected.address,selected.bytes,selected.count))return 0;
 for(u8 i=0;i<selected.count;++i)if(!PO_NativeRowPredict_Next(&state,to+i))return 0;
 return selected.count;
}
u8 predictor_size(void){return sizeof(PO_NativeRowPredictState);}
u8 error_of(PO_NativeRowStorage *s){return s->error;}
u8 storage_size(void){return sizeof(PO_NativeRowStorage);}
''')
    flags=['-I'+str(out),'-I'+str(ROOT/'src'),'-DPO_T3_CROWD_SLOT_BYTES=704','-DPO_NATIVE_ROW_STORAGE=1']
    library=out/'lookup.so'
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared',*flags,*map(str,sources),str(wrapper),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));init=lib.PO_NativeRowStorage_Init;init.argtypes=[C.c_void_p,C.c_void_p];init.restype=C.c_ubyte
    read=lib.PO_NativeRowStorage_Read;read.argtypes=[C.c_void_p,C.c_uint16,C.c_void_p];read.restype=C.c_ubyte
    resolve=lib.resolve;resolve.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_uint16,C.c_void_p];resolve.restype=C.c_ubyte
    error=lib.error_of;error.argtypes=[C.c_void_p];error.restype=C.c_ubyte
    find=lib.PO_NativeRowLookup_Find;find.argtypes=resolve.argtypes;find.restype=C.c_ubyte
    image_memory=(C.c_ubyte*131072).in_dll(lib,'image');queries={};host_count=0

    class LookupRows:
        def __init__(self,raw):
            self.match=raw[4];self.size=int.from_bytes(raw[8:10],'little')
            self.classes=int.from_bytes(raw[6:8],'little');self.block_loads=self.physical_reads=0
            self.state=(C.c_ubyte*80)();self.cache=(C.c_ubyte*18)();self.output=(C.c_ubyte*32)();self.key=(C.c_ubyte*7)();self.fg=(C.c_ubyte*307)()
            self.state_pointer=C.cast(C.byref(self.state,8),C.c_void_p);self.cache_pointer=C.cast(C.byref(self.cache,1),C.c_void_p)
            self.output_pointer=C.cast(C.byref(self.output,8),C.c_void_p)
            data=bind(layouts/f'fight-{self.match:02}.bin');assert hashlib.sha256(data).hexdigest()==layout_manifest['cases'][self.match]['sha256']
            image_memory[:]=data;self.state[:]=b'\xa5'*80;self.cache[:]=b'\xa5'*18
            assert init(self.state_pointer,self.cache_pointer)
            queries.setdefault(self.match,{})

        def byte(self,at):
            outbyte=C.c_ubyte(165)
            if not read(self.state_pointer,at,C.byref(outbyte)):raise ValueError('C metadata read failed')
            return outbyte.value

        def word(self,at):return self.byte(at)|(self.byte(at+1)<<8)

        def lookup(self,key,foreground=b'',scroll=176):
            nonlocal host_count
            if len(key)!=7 or not 0<=scroll<=255 or len(foreground)>307 or (foreground and foreground[:2]!=bytes((self.match,scroll))):raise UnknownRow('Invalid input')
            self.key[:]=key;self.fg[:len(foreground)]=foreground;self.output[:]=b'\xa5'*32
            result=resolve(self.state_pointer,self.key,self.fg,len(foreground),self.output_pointer)
            assert self.cache[0]==self.cache[17]==165
            assert bytes(self.key)==key and bytes(self.fg[:len(foreground)])==foreground
            if not result:
                assert bytes(self.output)==b'\xa5'*32
                if error(self.state_pointer):raise ValueError(('C lookup metadata error',self.match,key.hex(),error(self.state_pointer)))
                raise UnknownRow('Unknown C row input')
            assert bytes(self.output[:8])==bytes(self.output[24:])==b'\xa5'*8
            raw=bytes(self.output[8:24]);normal,tired,a,b,ax,bx,sx,flags=struct.unpack('<IIHH4B',raw)
            mac,ref,fine,mo,ro=struct.unpack('<HHBBB',key);anchor=mo if mac else ro;delta=176-scroll
            draws=[]
            if flags&2:draws.append((a,((anchor*8+ax)&255)+delta))
            if flags&4:draws.append((b,((anchor*8+bx)&255)+delta))
            spi=(normal,tired,((anchor*8+sx)&255)+(delta if flags&16 else 0)) if flags&1 else None
            queries[self.match][key,foreground]=raw;host_count+=1
            return dict(ko=bool(flags&8),draws=draws,spi=spi)

    shared.PackedRows=LookupRows
    shared.main()
    strict_cases=0;negative_queries={};stream_cases={}
    for match in range(14):
        data=bind(packed/f'lookup-{match:02}.bin');logical=data[20:];model=LookupRows(data)
        widths=logical[2*(model.classes+1):3*(model.classes+1)]
        refs=[i for i in range(1,model.classes+1) if widths[i]&128]
        negatives=[]
        for glyph in range(1,model.classes+1):
            pointer=struct.unpack_from('<H',logical,glyph*2)[0]
            if not pointer&32768:continue
            if widths[glyph]&64 and refs:
                key=struct.pack('<HHBBB',glyph,refs[0],0,11,16)
            elif widths[glyph]&128:
                key=struct.pack('<HHBBB',0,glyph,0,0,32)
            else:continue
            try:model.lookup(key)
            except UnknownRow:strict_cases+=1;negatives.append(key)
            else:raise AssertionError(('Direct root accepted an unsupported actor/clip',match,key.hex()))
        negative_queries[match]=negatives
        logical=data[20:];stream_cases[match]=[]
        from native_row_predict import decode
        from test_native_row_predict_avr import result_bytes
        info=(C.c_ubyte*24)();info_pointer=C.cast(C.byref(info,8),C.c_void_p)
        for (key,fg),expected in list(queries[match].items())[:256]:
            model.key[:]=key;model.fg[:len(fg)]=fg
            assert find(model.state_pointer,model.key,model.fg,len(fg),info_pointer)
            at,size,count,index,mask,blank=struct.unpack('<H5B',bytes(info[8:15]))
            all_rows=bytes(128) if blank else b''.join(result_bytes(row) for row in decode(logical[at:at+size],count))
            stream_cases[match].append((key,fg,all_rows,count,size))
            if len(stream_cases[match])>=8 and any(v[4]>=32 for v in stream_cases[match]):break
    # shared.main creates the report after comparing all normal/tired pixels;
    # it does not exercise a physical AVR SPI device. Add that pass below.
    report_path=out/'validation.json';report=json.loads(report_path.read_text());assert report['passed']
    report_path.write_text('{"passed":false,"status":"AVR pass pending"}\n')
    objects=[];avr_flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections',*flags,'-I'+str(ROOT/'kernel')]
    if lto:avr_flags.append('-flto')
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    c_only=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        compat=out/'compiler_compat.h'
        compat.write_text('#include <stdint.h>\ntypedef __int24 int24_t;\ntypedef __uint24 uint24_t;\n')
        bind(compat);c_only=['-include',str(compat)]
    for path in (*sources,ROOT/'src/PlayableNativeRows.c',ROOT/'kernel/spiram.s',wrapper):
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else c_only
        subprocess.run([tool('avr-gcc'),*avr_flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj);bind(path)
    elf=out/'lookup.elf';binary=out/'lookup.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',*(['-flto'] if lto else []),'-Wl,--gc-sections,--relax,-e,PO_NativeRowStorage_Init,-u,resolve,-u,stream_rows,-u,predictor_size',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');rng=random.Random(0x4694510)
    mem=bytearray(65536);mem[0x5d]=255;mem[0x5e]=16;mem[0x22]=0xb5
    epoch_at=symbols['po_epoch']&65535;bss_start=symbols['__bss_start']&65535;bss_end=symbols['__bss_end']&65535
    data_end=symbols.get('__data_end',symbols['_edata'])&65535;data_start=symbols.get('__data_start',data_end)&65535
    if data_end>data_start:mem[data_start:data_end]=flash[symbols['__data_load_start']:symbols['__data_load_end']]
    maximum=maximum_stack=cases=interrupts=stream_total=0;armed=False;predict_fault=False;image=bytearray(131072);bus=Bus(image,mem)
    stage_at=symbols['test_stage']&65535
    def io_read(at,clock):
        nonlocal armed,interrupts
        value=bus.read(at,clock)
        if at==0x4e and (armed or (predict_fault and mem[stage_at]==2)):
            armed=False;interrupts+=1;mem[epoch_at]=(mem[epoch_at]+1)&255;mem[0xa00:0xa10]=b'\xcd'*16
            return value^128
        return value
    def call(name,registers):
        nonlocal maximum_stack
        bus.last=None;final={}
        value,clocks,steps,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=registers,registers_out=final,
            flash=flash,io_read=io_read,io_write=bus.write,hardware_stack=True,max_steps=1000000)
        assert mem[0x5d]|mem[0x5e]<<8==0x10ff
        assert all(0x20<=at<0x60 or bss_start<=at<bss_end or 0x700<=at<0x71c or 0xa00<=at<0xa10 or 0xb00<=at<0xb10 or 0xc00<=at<0xc80 or 0xf00<=at<0x1100 for at in writes)
        stack=[at for at in writes if 0xf00<=at<0x1100]
        if stack:maximum_stack=max(maximum_stack,0x1100-min(stack))
        return value,clocks
    value,_=call('predictor_size',{});assert value==27
    predictor_failures=0
    for match in range(14):
        image=bytearray(bind(layouts/f'fight-{match:02}.bin'));bus=Bus(image,mem)
        mem[0x6ff:0x71d]=b'\xa5'*30;mem[0x9ff:0xa11]=b'\xa5'*18
        value,_=call('PO_NativeRowStorage_Init',{24:0,25:7,22:0,23:10});assert value
        entries=list(queries[match].items());sample=rng.sample(entries,min(64 if match<2 else 12,len(entries)))
        for index,((key,fg),expected) in enumerate(sample):
            mem[0x780:0x787]=key;mem[0x800:0x800+len(fg)]=fg;mem[0xaff:0xb11]=b'\xa5'*18
            armed=index%7==0
            value,clocks=call('resolve',{24:0,25:7,22:0x80,23:7,20:0,21:8,18:len(fg)&255,19:len(fg)>>8,16:0,17:11})
            assert value and mem[0xaff:0xb11]==b'\xa5'+expected+b'\xa5',(match,key.hex(),fg.hex(),value)
            assert mem[0x780:0x787]==key and mem[0x800:0x800+len(fg)]==fg
            assert mem[0x6ff]==mem[0x71c]==mem[0x9ff]==mem[0xa10]==165
            armed=False;cases+=1;maximum=max(maximum,clocks)
        for key in negative_queries[match][:2]:
            mem[0x780:0x787]=key;mem[0xaff:0xb11]=b'\xa5'*18
            value,_=call('resolve',{24:0,25:7,22:0x80,23:7,20:0,21:8,18:0,19:0,16:0,17:11})
            assert not value and mem[0xaff:0xb11]==b'\xa5'*18
        for key,fg,expected,count,size in stream_cases[match][:8]:
            mem[0x780:0x787]=key;mem[0x800:0x800+len(fg)]=fg;mem[0xbff:0xc81]=b'\xa5'*130
            value,_=call('stream_rows',{24:0,25:7,22:0x80,23:7,20:0,21:8,18:len(fg)&255,19:len(fg)>>8,16:0,17:12})
            assert value==count and mem[0xbff:0xc81]==b'\xa5'+expected+b'\xa5'*(129-len(expected))
            stream_total+=1
        # Force persistent SPI interruptions only after Find has completed.
        # A failed byte read must remain latched by the predictor; subsequent
        # reads cannot clear it and publish a fabricated/partial row.
        fault_case=next((q for q in stream_cases[match] if q[4]>=32),None)
        if fault_case:
            key,fg,_,_,_=fault_case;mem[0x780:0x787]=key;mem[0x800:0x800+len(fg)]=fg;mem[0xaff:0xb11]=b'\xa5'*18
            predict_fault=True;before=interrupts
            value,_=call('resolve',{24:0,25:7,22:0x80,23:7,20:0,21:8,18:len(fg)&255,19:len(fg)>>8,16:0,17:11})
            predict_fault=False
            assert interrupts>before and not value and mem[0xaff:0xb11]==b'\xa5'*18
            predictor_failures+=1
            value,_=call('resolve',{24:0,25:7,22:0x80,23:7,20:0,21:8,18:len(fg)&255,19:len(fg)>>8,16:0,17:11})
            assert value and mem[0xb00:0xb10]==queries[match][key,fg]
        print('AVR C lookup',match,len(sample),'SPI-resolved rows PASS',flush=True)
    for path in (Path(__file__),ROOT/'src/PunchOutNativeRowStorage.h',ROOT/'src/PunchOutNativeRowLookup.h',ROOT/'src/PunchOutNativeRowPredict.h',ROOT/'tools/pose_avr_test_cpu.py',elf):bind(path)
    report['source_bindings'].update(bindings)
    for path,digest in report['source_bindings'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report.update(format='NR45',allocated=True,all14_allocated_images=True,compiler=compiler,
        selection_runs_in_C=True,operand_decoder_runs_in_C=True,physical_SPI_AVR_lookup=True,
        host_C_resolves=host_count,AVR_C_resolves=cases,AVR_SPI_epoch_events=interrupts,maximum_resolve_clocks=maximum,
        maximum_resolve_stack_bytes=maximum_stack,linked_test_text_bytes=len(binary.read_bytes()),
        live_native_frontend=False,whole_bout_pacing_verified=False,host_decoder_only=False,LTO=lto,
        strict_direct_root_rejections=strict_cases,AVR_context_stream_batches=stream_total,
        AVR_context_predictor_state_bytes=27,AVR_predictor_SPI_abort_recoveries=predictor_failures)
    report_path.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
