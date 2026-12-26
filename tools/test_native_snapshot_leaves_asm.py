#!/usr/bin/env python3
"""Direct AVR C/ASM checksum and private callback checks.

The callback's emitter is a recording stub here; real emission, SPI faults,
full field production and publication are covered by separate live suites.
"""
import argparse,hashlib,json,random,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
STREAM,REUSE,FG,FGROWS,ROW,DATA=0x200,0x280,0x300,0x400,0x600,0x700
SPANS=((STREAM,31),(REUSE,34),(FG,4),(FGROWS,432),(ROW,11),(DATA,1024))
def main():
    p=argparse.ArgumentParser();p.add_argument('--prepared',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();d=hashlib.sha256(raw).hexdigest();assert bindings.get(str(path),d)==d,path;bindings[str(path)]=d;return raw
    prepared=a.prepared.resolve();bind(prepared/'NativeReusedFight.h')
    text=bind(ROOT/'src/NativeImmutableReusedFight.c').decode();start=text.index('u8 PO_NativeImmutableReusedFight_Visit(');end=text.index('\nu8 PO_NativeImmutableReusedFight_Run(',start)
    callback=text[start:end].replace('PO_NativeImmutablePatch_Row(s,y,row)','PO_NativeImmutableBatchPatch_Row(s,v->commands,y,row)')
    reference=out/'reference.c';reference.write_text('#include "NativeReusedFight.h"\n#include "NativeImmutableBatchPatch.h"\n'+callback+'\nu16 PO_NativeSnapshot_Sum(const u8 *p,u16 n){u16 s=0;while(n--)s+=*p++;return s;}\n');bind(reference)
    shim=out/'shim.c';shim.write_text('''#include "NativeImmutableBatchPatch.h"
volatile u8 emit_result,emit_calls;volatile u16 emit_arguments[4];
u8 PO_NativeImmutableBatchPatch_Row(PO_NativeImmutableReuse*s,PO_NativeImmutableCommands*c,u8 y,const PO_NativeDirectRow*r){
 emit_calls++;emit_arguments[0]=(u16)s;emit_arguments[1]=(u16)c;emit_arguments[2]=y;emit_arguments[3]=(u16)r;return emit_result;
}
''');bind(shim)
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-ffunction-sections','-fdata-sections','-fno-lto','-DPO_NATIVE_ROW_STORAGE=1','-I'+str(prepared),'-I'+str(ROOT/'src')]
    compat=['-include',str(prepared/'compat.h')] if (prepared/'compat.h').is_file() else []
    targets=[]
    for kind in ('C','ASM'):
        folder=out/kind;folder.mkdir(exist_ok=True);objects=[];sources=[shim,reference] if kind=='C' else [shim,ROOT/'src/NativeSnapshotSum.s',ROOT/'src/NativeImmutableSnapshotVisit.s']
        for source in sources:
            bind(source);obj=folder/(source.stem+'.o');subprocess.run([tool('avr-gcc'),*flags,*(['-x','assembler-with-cpp'] if source.suffix=='.s' else compat),'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
        elf=folder/'leaves.elf';binary=folder/'leaves.bin';subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--gc-sections,--relax,-e,PO_NativeSnapshot_Sum,-u,PO_NativeImmutableReusedFight_Visit,-u,__data_start,-u,__data_end,-u,__bss_end',*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True);program,symbols=load(elf);bind(elf);flash=bind(binary).ljust(65536,b'\0');targets.append((kind,program,symbols,flash))
    rng=random.Random(0x46911501);counts=Counter();digest=hashlib.sha256();stack=Counter();times=[]
    def compare(label,state,args,name,result_value=1):
        outputs=[];costs=[]
        for kind,program,symbols,flash in targets:
            mem=bytearray(state);ds,de,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'));mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
            mem[symbols['emit_result']&65535]=result_value;mem[symbols['emit_calls']&65535]=0
            for i in range(8):mem[(symbols['emit_arguments']&65535)+i]=0
            registers={r:rng.randrange(256) for r in (*range(2,18),28,29)};registers.update(args);final={}
            _,cost,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=registers,registers_out=final,flash=flash,hardware_stack=True,max_steps=100000)
            assert final[1]==0 and all(final[r]==registers[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(label,kind,'ABI')
            allowed=set(range(0x20,0x60))|set(range(ds,bss))|set(range(0xf00,4352));readable=set(allowed)
            for at,n in SPANS:readable.update(range(at,at+n));assert mem[at-1]==mem[at+n]==165,(label,kind,'guard',at)
            allowed.update(range(STREAM,STREAM+31));allowed.update(range(ROW,ROW+11))
            assert set(writes)<=allowed and set(reads)<=readable,(label,kind,'bounds',sorted(set(writes)-allowed),sorted(set(reads)-readable))
            for at,n in ((REUSE,34),(FG,4),(FGROWS,432),(DATA,1024)):assert mem[at:at+n]==state[at:at+n],(label,'input changed')
            used=[at for at in writes if at>=0xf00];stack[kind]=max(stack[kind],4352-min(used) if used else 0)
            value=final[24]|(final[25]<<8) if name.endswith('_Sum') else final[24]
            emit=bytes(mem[(symbols['emit_arguments']&65535):(symbols['emit_arguments']&65535)+8]);calls=mem[symbols['emit_calls']&65535]
            outputs.append((value,bytes(mem[STREAM:STREAM+31]),bytes(mem[ROW:ROW+11]),calls,emit));costs.append(cost)
        assert outputs[0]==outputs[1],(label,args,result_value,'C/ASM',[(o[0],o[1].hex(),o[2].hex(),o[3],o[4].hex()) for o in outputs])
        counts[label]+=1;digest.update(repr((label,args,result_value,outputs[0])).encode());times.append((label,*costs))
        return outputs[0]
    def base(y=80,phase=0):
        state=bytearray(65536);state[0x5d:0x5f]=(4351).to_bytes(2,'little')
        for at,n in SPANS:state[at-1:at+n+1]=b'\xa5'*(n+2)
        state[STREAM:STREAM+2]=(0xa00).to_bytes(2,'little');state[STREAM+2:STREAM+4]=FG.to_bytes(2,'little');state[STREAM+4:STREAM+8]=bytes((91,y-80 if phase else 0,0,1));state[STREAM+28:STREAM+30]=REUSE.to_bytes(2,'little');state[STREAM+30]=7
        state[REUSE+9]=91;state[REUSE+11]=2;state[REUSE+15]=3;state[REUSE+16:REUSE+34]=b'\xff'*18;state[FG:FG+4]=FGROWS.to_bytes(2,'little')+bytes((91,0))
        state[FGROWS:FGROWS+432]=rng.randbytes(432);state[ROW:ROW+11]=rng.randbytes(11)
        args={24:STREAM&255,25:STREAM>>8,22:y,20:phase,18:ROW&255,19:ROW>>8};return state,args
    for n in (*range(513),529,533,767,1023,1024):
        state,args=base();data=rng.randbytes(1024);state[DATA:DATA+1024]=data
        got=compare('sum',state,{24:DATA&255,25:DATA>>8,22:n&255,23:n>>8},'PO_NativeSnapshot_Sum');assert got[0]==sum(data[:n])&65535
    for n in (256,257,258,512,1024):
        state,args=base();state[DATA:DATA+1024]=b'\xff'*1024;assert compare('sum-wrap',state,{24:DATA&255,25:DATA>>8,22:n&255,23:n>>8},'PO_NativeSnapshot_Sum')[0]==255*n&65535
    state,args=base();assert compare('sum-null-empty',state,{24:0,25:0,22:0,23:0},'PO_NativeSnapshot_Sum')[0]==0
    for y in range(80,224):
        state,args=base(y);o=compare('fallback',state,args,'PO_NativeImmutableReusedFight_Visit');i=y-80;p=state[FGROWS+i*3:FGROWS+i*3+3];assert o[0]==1 and o[1][5]==i and o[2][:4]==p[:2]+bytes(2) and o[2][8]==p[2] and not o[3]
        for value in (0,1,255):
            state,args=base(y,1);o=compare('emit',state,args,'PO_NativeImmutableReusedFight_Visit',value);assert o[0]==bool(value) and o[3]==1 and o[4]==REUSE.to_bytes(2,'little')+(0xa00).to_bytes(2,'little')+y.to_bytes(2,'little')+ROW.to_bytes(2,'little')
    for at in (STREAM+5,STREAM+6,STREAM+7,REUSE+11,REUSE+15,FG+2):
        for value in range(256):
            state,args=base(115);state[at]=value;compare('state-byte',state,args,'PO_NativeImmutableReusedFight_Visit')
    for value in range(256):
        state,args=base();args[22]=value;compare('Y-byte',state,args,'PO_NativeImmutableReusedFight_Visit')
        state,args=base();args[20]=value;compare('phase-byte',state,args,'PO_NativeImmutableReusedFight_Visit')
    for reg in (24,18):
        state,args=base();args[reg]=args[reg+1]=0;assert not compare('NULL',state,args,'PO_NativeImmutableReusedFight_Visit')[0]
    state,args=base();state[STREAM+28:STREAM+30]=bytes(2);assert not compare('NULL-reuse',state,args,'PO_NativeImmutableReusedFight_Visit')[0]
    for i in range(1024):
        y=rng.randrange(80,224);phase=i&1;state,args=base(y,phase);state[STREAM+5]=rng.randrange(256);state[STREAM+30]=rng.randrange(256);state[REUSE+16:REUSE+34]=rng.randbytes(18);compare('seeded-callback',state,args,'PO_NativeImmutableReusedFight_Visit',rng.randrange(2))
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'src/NativeImmutableBatchPatch.h',ROOT/'src/NativeImmutableReuse.h'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,actual_AVR=True,exact_C_ASM=True,compiler=subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).strip(),counts=dict(counts),cases=sum(counts.values()),maximum_stack_bytes=dict(stack),case_clocks=times,result_sha256=digest.hexdigest(),callback_emitter_stubbed_for_leaf_unit_only=True,new_static_SRAM_bytes=0,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS snapshot leaves ASM',dict(counts),'stack',dict(stack),flush=True)
if __name__=='__main__':main()
