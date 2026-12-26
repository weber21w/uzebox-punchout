#!/usr/bin/env python3
"""Actual AVR C/ASM admission/failure/popcount comparison, with read-boundary IRQs."""
import argparse,hashlib,json,random,subprocess
from collections import Counter,defaultdict
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
COMMANDS,REUSE=0x300,0x400
NAMES=('PO_NativeImmutableCommands_Admitted','PO_NativeImmutableBatchPatch_Window','PO_NativeImmutableBatchPatch_Fail','PO_NativeImmutableReuse_Count')

def main():
    p=argparse.ArgumentParser();p.add_argument('--prepared',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();d=hashlib.sha256(raw).hexdigest();assert bindings.get(str(path),d)==d,path;bindings[str(path)]=d;return raw
    prepared=a.prepared.resolve()
    cmd=bind(ROOT/'src/NativeImmutableCommands.c').decode();cmd=cmd[cmd.index('static u8 fail('):cmd.index('static u8 aliases(')]
    batch=bind(ROOT/'src/NativeImmutableBatchPatch.c').decode();batch=batch[batch.index('u8 PO_NativeImmutableBatchPatch_Fail('):batch.index('u8 PO_NativeImmutableBatchPatch_Write(')]
    count=bind(ROOT/'src/NativeImmutableReuse.c').decode();count=count[count.index('u8 PO_NativeImmutableReuse_Count('):count.index('#ifdef __AVR__')]
    reference=out/'reference.c';reference.write_text('#include "NativeImmutableBatchPatch.h"\n#include "PunchOutNativeSourcePair.h"\nextern u8 PO_NativeImmutableCommands_Admitted(PO_NativeImmutableCommands*);\n'+cmd+batch+count);bind(reference)
    shim=out/'shim.c';shim.write_text('''#include <uzebox.h>
volatile u8 po_epoch,po_native_prepare_open,po_native_source_front;
u8 PO_NativeSourceCache_IsOpen(void){return po_native_prepare_open;}
u8 PO_NativeSourceCache_Epoch(void){return po_epoch;}
u8 PO_NativeSourcePair_Front(void){return po_native_source_front;}
''');bind(shim)
    flags=['-mmcu=atmega644','-Os','-mcall-prologues','-ffunction-sections','-fdata-sections','-fno-lto','-I'+str(prepared),'-I'+str(ROOT/'src')]
    compat=['-include',str(prepared/'compat.h')] if (prepared/'compat.h').is_file() else []
    targets=[]
    for kind in ('C','ASM'):
        folder=out/kind;folder.mkdir(exist_ok=True);objects=[]
        sources=[shim,reference] if kind=='C' else [shim,ROOT/'src/NativeImmutableAdmission.s',prepared/'NativeImmutableCount.s']
        for source in sources:
            bind(source);obj=folder/(source.stem+'.o');subprocess.run([tool('avr-gcc'),*flags,*(['-x','assembler-with-cpp'] if source.suffix=='.s' else compat),'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
        elf=folder/'leaves.elf';binary=folder/'leaves.bin'
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--gc-sections,--relax,-e,'+NAMES[0],*['-Wl,-u,'+n for n in (*NAMES,'__data_start','__data_end','__bss_end')],*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
        program,symbols=load(elf);bind(elf);flash=bind(binary).ljust(65536,b'\0')
        if kind=='ASM':
            table=symbols['po_native_immutable_popcounts'];assert table&255==0 and flash[table:table+256]==bytes(i.bit_count() for i in range(256))
        targets.append((kind,program,symbols,flash))
    rng=random.Random(0x46911801);counts=Counter();digest=hashlib.sha256();stacks=Counter();times=defaultdict(list)
    globals_=('po_native_prepare_open','po_epoch','po_native_source_front')
    def base(buffer=0):
        state=bytearray(65536);state[0x5d:0x5f]=(4351).to_bytes(2,'little');state[0x5f]=rng.randrange(2)*128
        for at,n in ((COMMANDS,50),(REUSE,38)):state[at-1:at+n+1]=b'\xa5'+rng.randbytes(n)+b'\xa5'
        state[COMMANDS+4:COMMANDS+10]=(0x1200).to_bytes(2,'little')+(0x2600).to_bytes(2,'little')+(0x2600 if buffer else 0x1200).to_bytes(2,'little')
        state[COMMANDS+23:COMMANDS+25]=bytes((buffer^1,buffer));state[COMMANDS+41]=91
        state[REUSE+9]=91;state[REUSE+12:REUSE+14]=bytes((buffer^1,buffer))
        return state,[1,91,buffer^1]
    def compare(label,state,globs,name,error=3,inject=None):
        outputs=[];clocks=[]
        for kind,program,symbols,flash in targets:
            mem=bytearray(state);ds,de,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'));mem[ds:bss]=bytes(bss-ds)
            mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
            for n,v in zip(globals_,globs):mem[symbols[n]&65535]=v
            global_addresses={symbols[n]&65535 for n in globals_};observed=[];injected=False
            def instruction(pc,t,r,m):
                nonlocal injected
                if inject and not injected and len(observed)==inject[0]:m[symbols[globals_[inject[1]]]&65535]=inject[2];injected=True
                op,args,_,_=program[pc]
                if op=='lds' and int(args[1],0) in global_addresses:observed.append(int(args[1],0))
            regs={r:rng.randrange(256) for r in (*range(2,18),28,29)}
            if name in (NAMES[0],NAMES[3]):pointer=COMMANDS if name==NAMES[0] else REUSE;regs.update({24:pointer&255,25:pointer>>8})
            else:regs.update({24:REUSE&255,25:REUSE>>8,22:COMMANDS&255,23:COMMANDS>>8,20:error})
            final={};_,cost,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,instruction_hook=instruction,max_steps=100000)
            assert final[1]==0 and all(final[r]==regs[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(label,kind,'ABI')
            assert mem[0x5f]&128==state[0x5f]&128,(label,kind,'I flag')
            readable=set(range(0x20,0x60))|set(range(ds,bss))|set(range(0xf00,4352))|set(range(COMMANDS,COMMANDS+50))|set(range(REUSE,REUSE+38))
            writable=set(range(0x20,0x60))|set(range(0xf00,4352))
            if name!=NAMES[3]:writable|={COMMANDS+42,COMMANDS+43}
            if name in (NAMES[1],NAMES[2]):writable|={REUSE+10,REUSE+11}
            assert set(reads)<=readable and set(writes)<=writable,(label,kind,'bounds',set(writes)-writable,set(reads)-readable)
            assert all(mem[at-1]==mem[at+n]==165 for at,n in ((COMMANDS,50),(REUSE,38)))
            used=[at for at in writes if at>=0xf00];stacks[kind]=max(stacks[kind],4352-min(used) if used else 0)
            outputs.append((final[24],bytes(mem[COMMANDS:COMMANDS+50]),bytes(mem[REUSE:REUSE+38]),tuple(mem[symbols[n]&65535] for n in globals_),injected));clocks.append(cost)
        assert outputs[0]==outputs[1],(label,name,error,inject,'C/ASM',[(v[0],v[1].hex(),v[2].hex(),v[3:]) for v in outputs])
        counts[label]+=1;times[name].append(tuple(clocks));digest.update(repr((label,name,error,inject,outputs[0])).encode())
        return outputs[0][0]
    for buffer in (0,1):
        for opened in (1,2,255):
            state,globs=base(buffer);globs[0]=opened
            assert compare('admitted-valid',state,globs,NAMES[0])==1
            assert compare('window-valid',state,globs,NAMES[1])==1
    for offset in (4,5,6,7,8,9,23,24,41,42,43):
        for value in range(256):
            state,globs=base(value&1);state[COMMANDS+offset]=value
            compare('command-byte-admitted',state,globs,NAMES[0]);compare('command-byte-window',state,globs,NAMES[1])
    for offset in (9,12,13):
        for value in range(256):
            state,globs=base(value&1);state[REUSE+offset]=value;compare('reuse-byte-window',state,globs,NAMES[1])
    for i in range(3):
        for value in range(256):
            state,globs=base(value&1);globs[i]=value
            compare('global-byte-admitted',state,globs,NAMES[0]);compare('global-byte-window',state,globs,NAMES[1])
    for value in range(256):
        state,globs=base(value&1);assert compare('failure-byte',state,globs,NAMES[2],value)==0
    for offset in range(18):
        for value in range(256):
            state,globs=base();state[REUSE+16+offset]=value
            got=compare('count-byte',state,globs,NAMES[3]);assert got==sum(v.bit_count() for v in state[REUSE+16:REUSE+34])
    for value in (0,85,170,255):
        state,globs=base();state[REUSE+16:REUSE+34]=bytes((value,))*18
        assert compare('count-edge',state,globs,NAMES[3])==18*value.bit_count()
    for i in range(1024):
        state,globs=base(i&1)
        for _ in range(1+i%7):
            at=rng.choice((COMMANDS,REUSE));offset=rng.randrange(50 if at==COMMANDS else 38);state[at+offset]=rng.randrange(256)
        if i%3==0:globs[rng.randrange(3)]=rng.randrange(256)
        for name in (NAMES[0],NAMES[1],NAMES[3]):compare('seeded-'+name.rsplit('_',1)[1],state,globs,name)
    for buffer in (0,1):
        for i,value in ((0,0),(1,92),(2,buffer)):
            for after_reads in range(4):
                for name in (NAMES[0],NAMES[1]):
                    state,globs=base(buffer);compare('read-boundary-IRQ',state,globs,name,inject=(after_reads,i,value))
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'src/NativeImmutableCommands.h',ROOT/'src/NativeImmutableReuse.h',ROOT/'src/NativeImmutableBatchPatch.h'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,actual_AVR=True,exact_C_ASM=True,compiler=subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).strip(),cases=sum(counts.values()),counts=dict(counts),maximum_stack_bytes=dict(stacks),C_reference_without_LTO=True,providers_are_selected_volatile_globals=True,physical_preempting_ISR_executed=False,new_static_SRAM_bytes=0,new_SPI_bytes=0,popcount_table_bytes=256,result_sha256=digest.hexdigest(),clock_ranges={n:dict(C=[min(v[0] for v in t),max(v[0] for v in t)],ASM=[min(v[1] for v in t),max(v[1] for v in t)]) for n,t in times.items()},source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS exact guard leaves',result['cases'],'cases',dict(counts),'stack',dict(stacks),flush=True)

if __name__=='__main__':main()
