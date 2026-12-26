#!/usr/bin/env python3
"""Exact C/ASM grouped-cache decode, including IRQ epoch changes during loads."""
import argparse,hashlib,json,random,re,subprocess
from pathlib import Path
from collections import Counter
from avr_tools import tool
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
STATE,WORK,CACHE,OUTPUT=0x200,0x400,0x800,0xa00

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(stub)
    shim=out/'epoch.c';shim.write_text('#include <uzebox.h>\nvolatile u8 po_epoch;\nu8 PO_NativeRowStorage_Epoch(void){return po_epoch;}\n');bind(shim)
    compiler=subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).strip();flags=['-mmcu=atmega644','-Os','-mcall-prologues','-flto','-ffunction-sections','-fdata-sections','-DPO_NATIVE_ROW_STORAGE=1','-I'+str(out),'-I'+str(ROOT/'src')];targets=[]
    for kind in ('C','ASM'):
        folder=out/kind;folder.mkdir(exist_ok=True);sources=[ROOT/'src/NativeIndependentGroupCache.c',shim]
        if kind=='ASM':sources.append(ROOT/'src/NativeIndependentCachedDecode.s')
        objects=[]
        for path in sources:
            bind(path);obj=folder/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else []
            if kind=='ASM' and path.name=='NativeIndependentGroupCache.c':extra+=['-DPO_NativeIndependent_CachedDecode=PO_NativeIndependent_CachedDecodeUnused']
            subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
        elf=folder/'decode.elf';binary=folder/'decode.bin';subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-mcall-prologues','-flto','-nostdlib','-Wl,--gc-sections,--relax,-e,PO_NativeIndependent_CachedDecode,-u,__data_start,-u,__data_end,-u,__bss_end',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True);bind(elf);flash=bind(binary).ljust(65536,b'\0');program,symbols=load(elf);targets.append((kind,program,symbols,flash))
    rng=random.Random(0x46911202);counts=Counter();stack=Counter();digest=hashlib.sha256();timings=[]
    def compare(label,fine=0,address=None,n=0,count=1,index=0,changes=(),state_changes=(),epoch=91,null=0,event=None,expected=None):
        payload=rng.randbytes(128);header=bytearray((182,91))+rng.randbytes(6)+bytes((255,fine))+STATE.to_bytes(2,'little');cache=bytearray(payload+header)
        for at,v in changes:cache[at:at+len(v)]=v
        state=bytearray(b'\xa5'*28);state[26]=1;state[27]=0
        for at,v in state_changes:state[at:at+len(v)]=v
        result=[];costs=[]
        for kind,program,symbols,flash in targets:
            mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[STATE-1:STATE+29]=b'\xa5'*30;mem[STATE:STATE+28]=state;mem[WORK-1:WORK+449]=b'\xa5'*450;mem[WORK+16:WORK+18]=CACHE.to_bytes(2,'little');mem[CACHE-1:CACHE+141]=b'\xa5'*142;mem[CACHE:CACHE+140]=cache;mem[OUTPUT-1:OUTPUT+17]=b'\xa5'*18
            ds,de,bss=(symbols[s]&65535 for s in ('__data_start','__data_end','__bss_end'));mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds];mem[symbols['po_epoch']&65535]=epoch
            before_work=bytes(mem[WORK:WORK+448]);args={24:STATE&255,25:STATE>>8,22:((0x7f00+fine) if address is None else address)&255,23:((0x7f00+fine) if address is None else address)>>8,20:n,18:count,16:index,14:OUTPUT&255,15:OUTPUT>>8,12:WORK&255,13:WORK>>8}
            if null:lo={1:24,2:14,3:12}[null];args[lo]=args[lo+1]=0
            regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};regs.update(args);final={};loads=0;seen=False
            def instruction(pc,t,r,m):
                nonlocal loads,seen
                if event is None:return
                op,aa,_,_=program[pc]
                if op not in ('ld','ldd'):return
                operand=aa[1];match=re.fullmatch(r'(-?)([XYZ])(?:\+(\d*))?',operand)
                if not match:return
                base={'X':26,'Y':28,'Z':30}[match[2]];at=r[base]|r[base+1]<<8
                if match[1]:at-=1
                if match[3]:at+=int(match[3])
                if CACHE+fine*16<=at<CACHE+(fine+1)*16:
                    loads+=1
                    if not seen and loads==event:seen=True;m[symbols['po_epoch']&65535]=(epoch+1)&255
            _,cost,_,writes,reads=run(program,symbols['PO_NativeIndependent_CachedDecode'],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=10000,instruction_hook=instruction)
            assert final[1]==0 and all(final[r]==regs[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(label,kind,'ABI')
            assert bytes(mem[WORK:WORK+448])==before_work and bytes(mem[CACHE:CACHE+140])==cache
            for at,k in ((STATE,28),(WORK,448),(CACHE,140),(OUTPUT,16)):assert mem[at-1]==mem[at+k]==165
            allowed=set(range(0x20,0x60))|set(range(ds,bss))|set(range(STATE,STATE+28))|set(range(OUTPUT,OUTPUT+16))|set(range(0xf00,4352));readable=allowed|set(range(WORK,WORK+448))|set(range(CACHE,CACHE+140))
            assert set(writes)<=allowed and set(reads)<=readable,(label,kind,'bounds',sorted(set(writes)-allowed),sorted(set(reads)-readable))
            used=[at for at in writes if at>=0xf00];stack[kind]=max(stack[kind],4352-min(used) if used else 0)
            ok=final[24]
            if not ok:assert mem[OUTPUT:OUTPUT+16]==b'\xa5'*16
            if event:assert seen and not ok,(label,kind,'epoch injection')
            result.append((ok,bytes(mem[STATE:STATE+28]),bytes(mem[OUTPUT:OUTPUT+16])));costs.append(cost)
        assert result[0]==result[1],(label,fine,address,n,count,index,changes,state_changes,epoch,null,event,[(r[0],r[1].hex(),r[2].hex()) for r in result])
        if expected is not None:assert result[0][0]==expected
        if result[0][0]:assert result[0][2]==payload[fine*16:(fine+1)*16]
        counts[label]+=1;digest.update(repr((label,fine,address,n,count,index,changes,state_changes,epoch,null,event,result[0])).encode())
        if label=='valid':timings.append((fine,*costs))
    for fine in range(8):
        for _ in range(128):compare('valid',fine,expected=1)
    for address in (0,0x7eff,0x7f00,0x7f07,0x7f08,0x7fff,0x8000,65535):compare('address',address=address)
    for offset in (128,129,136,137,138,139):
        for value in range(256):compare('header-byte',changes=((offset,bytes((value,))),))
    for error in range(256):compare('reader-status',state_changes=((27,bytes((error,))),))
    for value in (0,1,2,8,255):
        compare('byte-count',n=value);compare('count',count=value);compare('index',index=value)
    for null in (1,2,3):compare('NULL',null=null,expected=0)
    for epoch in range(256):compare('epoch',epoch=epoch)
    for fine in range(8):
        for when in (1,8,16):compare('epoch-during-program-load',fine,event=when,expected=0)
    for path in (Path(__file__),ROOT/'src/NativeIndependentGroupCache.h',ROOT/'src/NativeIndependentGroup.h',ROOT/'src/NativeIndependent.h',ROOT/'src/PunchOutNativeRowStorage.h',ROOT/'src/PunchOutNativeRowPredict.h',ROOT/'src/PunchOutNativeRowLookup.h',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=compiler,actual_AVR=True,exact_C_ASM=True,counts=dict(counts),cases=sum(counts.values()),maximum_stack_bytes=dict(stack),valid_case_clocks=timings,result_sha256=digest.hexdigest(),new_static_SRAM_bytes=0,per_call_SPI_transfers=0,physical_preempting_ISR_executed=False,field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS cached decode ASM',dict(counts),dict(stack),digest.hexdigest(),flush=True)
if __name__=='__main__':main()
