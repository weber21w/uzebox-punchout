#!/usr/bin/env python3
"""Check native command coordinates and prefetch skew on host C and AVR.

Covers every allocated predictive payload, normal/tired addresses, malformed
programs, coordinate/bank boundaries, atomic rejection, and aliased row pairs.
No live OAM/erase/publication or complete field/bout pacing is claimed here.
"""
import argparse,ctypes as C,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import host_compiler,tool
from native_row_predict import decode
from test_native_row_predict_avr import result_bytes
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1]


def payloads(raw):
    """Walk all stored vectors/exceptions, independent of the C lookup."""
    logical=raw[20:];word=lambda at:struct.unpack_from('<H',logical,at)[0]
    vectors=set();exceptions=set();classes=struct.unpack_from('<H',raw,6)[0]
    for root in range(classes+1):
        p=word(root*2)
        if p&32768:vectors.add(p&32767);continue
        if not p:continue
        n=logical[p];p+=1
        for _ in range(n):
            other=logical[p];p+=1
            if other==255:p+=2
            flags=logical[p];p+=1+bool(flags&1)+bool(flags&2)+bool(flags&4)
            vectors.add(word(p));p+=2
            if flags&8:exceptions.add(word(p));p+=2
    selected=[]
    for p in sorted(vectors-{0,32767}):
        tag=logical[p];p+=1;mode=tag>>6;size=tag&63
        if size==63:size=logical[p];p+=1
        if mode<2:mask=255
        elif mode==2:mask=255;p+=1
        else:mask=logical[p];p+=2
        selected.append((logical[p:p+size],mask.bit_count()))
    for p in sorted(exceptions):
        n=logical[p];p+=1
        for _ in range(n):
            mask,size=logical[p+2:p+4];p+=4
            selected.append((logical[p:p+size],mask.bit_count()));p+=size
    return set(selected)


def expected(wire):
    normal,tired,a,b,ax,bx,sx,flags=struct.unpack('<IIHH4B',wire[:16])
    blank,origin,scroll,is_tired=struct.unpack('<H3B',wire[16:21]);fallback=wire[21:24]
    if not 0<blank<32768 or origin>32 or is_tired>1 or flags&224 or (flags&4 and not flags&2) or (flags&8 and flags&3!=3) or (flags&16 and not flags&1):return None
    def physical(value):return value<131072 and (value&65535)<=65514
    if flags&1:
        address=tired if is_tired else normal
        x=(origin*8+sx)&255
        if flags&16:x+=176-scroll
        if not physical(address) or not 24<=x<=151:return None
        op=struct.pack('<HB',address&65535,(x-24)|((address>>16)<<7))
    else:
        address=int.from_bytes(fallback[:2],'little')|((fallback[2]&128)<<9)
        if not physical(address):return None
        op=fallback
    draws=[]
    for mask,pc,x,limit in [(2,a,ax,16384),(4,b,bx,32768)]:
        if flags&mask:
            x=((origin*8+x)&255)+176-scroll
            if not 0<pc<limit or not 0<=x<=255:return None
        else:pc,x=blank,88
        draws.append(struct.pack('<HB',pc,x))
    return op+b''.join(draws)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--packed',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--lto',action='store_true');args=p.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);(out/'validation.json').write_text('{"passed":false}\n');bindings={}
    def bind(path):
        path=Path(path);raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    manifest=json.loads(bind(args.packed/'validation.json'));assert manifest['passed'] and manifest['format']=='NR45'
    for name,digest in manifest['source_bindings'].items():assert hashlib.sha256(bind(name)).hexdigest()==digest
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    wrapper=out/'command.c';wrapper.write_text('''#include <string.h>
#include "PunchOutNativeRowCommand.h"
u8 test_command(const u8 *wire,PO_NativeRowCommand *out){
 PO_NativeRowProgram row;memcpy(&row,wire,16);
 PO_NativeRowView view={wire[16]|((u16)wire[17]<<8),wire[18],wire[19],wire[20]};
 return PO_NativeRowCommand_Build(&row,&view,wire+21,out);
}
''')
    source=R/'src/PunchOutNativeRowCommand.c';include_flags=['-I'+str(out),'-I'+str(R/'src')];libpath=out/'command.so'
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared',*include_flags,str(source),str(wrapper),'-o',str(libpath)],check=True)
    lib=C.CDLL(str(libpath));command=lib.test_command;command.argtypes=[C.c_void_p,C.c_void_p];command.restype=C.c_ubyte
    pair=lib.PO_NativeRowCommand_Record;pair.argtypes=[C.c_void_p]*3;pair.restype=C.c_ubyte
    build=lib.PO_NativeRowCommand_Build;build.argtypes=[C.c_void_p]*4;build.restype=C.c_ubyte
    rng=random.Random(0x4694600);queries={};accepted=rejected=rows=0;wire_memory=(C.c_ubyte*26)();output=(C.c_ubyte*11)()
    def check(wire):
        nonlocal accepted,rejected
        want=expected(wire);wire_memory[:]=b'\xa5'+wire+b'\xa5';output[:]=b'\xa5'*11
        ok=command(C.byref(wire_memory,1),C.byref(output,1));assert bool(ok)==(want is not None)
        assert bytes(wire_memory)==b'\xa5'+wire+b'\xa5'
        assert bytes(output)==(b'\xa5'+want+b'\xa5' if want is not None else b'\xa5'*11),(wire.hex(),want,bytes(output).hex())
        if want is None:rejected+=1
        else:accepted+=1
        queries[wire]=want
    seen=set()
    for item in manifest['cases']:
        raw=bind(args.packed/f"lookup-{item['match']:02}.bin");assert hashlib.sha256(raw).hexdigest()==item['sha256']
        blank=struct.unpack_from('<H',raw,16)[0]
        for encoded,count in sorted(payloads(raw)):
            if (encoded,count) in seen:continue
            seen.add((encoded,count))
            for row in decode(encoded,count):
                rows+=1;program=result_bytes(row)
                for tired in (0,1):
                    for origin,scroll in ((rng.randrange(9,17),rng.randrange(160,193)),(rng.choice((0,7,16,24,32)),rng.randrange(256))):
                        check(program+struct.pack('<H3B',blank,origin,scroll,tired)+b'\x34\x12\x40')
    # Field bounds and bank endings, including exactly the last valid22B row.
    directed=[]
    for address in (0,65514,65515,65535,65536,131050,131051,131071,131072):
        for flags in (0,1,3,7,11,15,17,19,23,27,31):
            for x in (0,23,24,151,152,255):
                wire=struct.pack('<IIHH4B',address,address,1,16384,0,0,x,flags)+struct.pack('<H3B',1,0,176,0)+struct.pack('<HB',address&65535,128 if address&65536 else 0)
                check(wire);directed.append((wire,expected(wire)))
    for _ in range(8192):
        program=struct.pack('<IIHH4B',rng.randrange(131100),rng.randrange(131100),rng.randrange(65536),rng.randrange(65536),*[rng.randrange(256) for _ in range(4)])
        check(program+struct.pack('<H3B',rng.randrange(65536),rng.randrange(256),rng.randrange(256),rng.randrange(4))+rng.randbytes(3))
    # Nulls cannot write output. Valid SPI programs need no fallback pointer.
    view=(C.c_ubyte*6).from_buffer_copy(struct.pack('<H3Bx',1,0,176,0));program=(C.c_ubyte*16).from_buffer_copy(struct.pack('<IIHH4B',0,0,0,0,0,0,24,1))
    output[:]=b'\xa5'*11
    assert not build(None,view,None,C.byref(output,1)) and bytes(output)==b'\xa5'*11
    assert not build(program,None,None,C.byref(output,1)) and bytes(output)==b'\xa5'*11
    assert not build(program,view,None,None)
    assert build(program,view,None,C.byref(output,1)) and bytes(output)==b'\xa5'+bytes(3)+struct.pack('<HBHB',1,88,1,88)+b'\xa5'
    pair_memory=(C.c_ubyte*38)();pair_queries=[]
    for _ in range(1024):
        current=rng.randbytes(9);previous=rng.randbytes(9);pair_queries.append((current,previous))
        for target in (1,10,19):
            initial=b'\xa5'+current+previous+b'\xa5'*19;pair_memory[:]=initial;want=bytearray(initial);want[target:target+9]=current[:3]+previous[3:]
            assert pair(C.byref(pair_memory,1),C.byref(pair_memory,10),C.byref(pair_memory,target))
            assert bytes(pair_memory)==want
    # Physical AVR stack and callee-saved registers, independent of host ABI.
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0];objects=[]
    avr_flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections',*include_flags,*(['-flto'] if args.lto else [])]
    for path in (source,wrapper):
        obj=out/(path.stem+'.o');subprocess.run([tool('avr-gcc'),*avr_flags,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj);bind(path)
    elf=out/'command.elf';binary=out/'command.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',*(['-flto'] if args.lto else []),'-Wl,--gc-sections,--relax,-e,test_command,-u,PO_NativeRowCommand_Record,-u,PO_NativeRowCommand_Build',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True);program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');memory=bytearray(65536);memory[0x5d]=255;memory[0x5e]=16
    data_end=symbols.get('__data_end',symbols['_edata'])&65535;data_start=symbols.get('__data_start',data_end)&65535;assert data_end==data_start
    assert symbols.get('__bss_start',data_end)==symbols.get('__bss_end',data_end),'No static SRAM may be added'
    maximum=maximum_stack=avr_cases=0;measurements={}
    def call(name,regs):
        nonlocal maximum,maximum_stack
        preserved={reg:rng.randrange(256) for reg in (*range(2,18),28,29)};preserved.update(regs);before={k:v for k,v in preserved.items() if k not in regs};final={}
        value,clocks,_,writes,_=run(program,symbols[name],memory,0,0,0,0,registers=preserved,registers_out=final,flash=flash,hardware_stack=True,max_steps=100000)
        assert all(final[k]==v for k,v in before.items()) and final[1]==0
        assert memory[0x5d]|memory[0x5e]<<8==0x10ff
        assert all(0x20<=at<0x60 or 0x800<=at<0x80b or 0x900<=at<0x926 or 0xf00<=at<0x1100 for at in writes)
        stack=[at for at in writes if 0xf00<=at<0x1100]
        depth=0x1100-min(stack) if stack else 0
        maximum_stack=max(maximum_stack,depth)
        measured=measurements.setdefault(name,dict(calls=0,maximum_clocks=0,maximum_stack_bytes=0))
        measured['calls']+=1;measured['maximum_clocks']=max(measured['maximum_clocks'],clocks);measured['maximum_stack_bytes']=max(measured['maximum_stack_bytes'],depth)
        maximum=max(maximum,clocks);return value
    good=[(wire,want) for wire,want in queries.items() if want is not None];bad=[(wire,want) for wire,want in queries.items() if want is None]
    samples=rng.sample(good,min(512,len(good)))+rng.sample(bad,min(512,len(bad)))
    # Always execute every directed bank/coordinate boundary on AVR too.
    samples+=directed
    for wire,want in samples:
        memory[0x700:0x71a]=b'\xa5'+wire+b'\xa5';memory[0x800:0x80b]=b'\xa5'*11
        ok=call('test_command',{24:1,25:7,22:1,23:8})
        assert bool(ok)==(want is not None) and memory[0x700:0x71a]==b'\xa5'+wire+b'\xa5'
        assert memory[0x800:0x80b]==(b'\xa5'+want+b'\xa5' if want is not None else b'\xa5'*11)
        avr_cases+=1
        memory[0x800:0x80b]=b'\xa5'*11
        ok=call('PO_NativeRowCommand_Build',{24:1,25:7,22:17,23:7,20:22,21:7,18:1,19:8})
        assert bool(ok)==(want is not None) and memory[0x700:0x71a]==b'\xa5'+wire+b'\xa5'
        assert memory[0x800:0x80b]==(b'\xa5'+want+b'\xa5' if want is not None else b'\xa5'*11)
        avr_cases+=1
    avr_pairs=0
    for current,previous in pair_queries[:128]:
        for target in (1,10,19):
            initial=b'\xa5'+current+previous+b'\xa5'*19;memory[0x900:0x926]=initial;want=bytearray(initial);want[target:target+9]=current[:3]+previous[3:]
            ok=call('PO_NativeRowCommand_Record',{24:1,25:9,22:10,23:9,20:target,21:9})
            assert ok and memory[0x900:0x926]==want;avr_pairs+=1
    for path in (Path(__file__),R/'src/PunchOutNativeRowCommand.h',R/'src/PunchOutNativeRowPredict.h',R/'tools/native_row_predict.py',R/'tools/test_native_row_predict_avr.py',R/'tools/pose_avr_test_cpu.py',stub,elf):bind(path)
    for name,h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==h
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=compiler,LTO=args.lto,seed=0x4694600,distinct_allocated_payloads=len(seen),decoded_allocated_rows=rows,host_accepted=accepted,host_rejected=rejected,AVR_command_cases=avr_cases,AVR_public_Build_API_cases=len(samples),host_pipeline_pairs=len(pair_queries)*3,AVR_pipeline_pairs=avr_pairs,output_atomic_on_failure=True,prefetch_one_row_skew_verified=True,normal_and_tired_addresses=True,callee_saved_registers_verified=True,physical_AVR_stack=True,maximum_call_clocks=maximum,maximum_stack_bytes=maximum_stack,per_entry_measurements=measurements,linked_test_text_bytes=len(binary.read_bytes()),new_static_SRAM_bytes=0,live_OAM_and_erase_provider=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='source_bindings'},indent=2))

if __name__=='__main__':main()
