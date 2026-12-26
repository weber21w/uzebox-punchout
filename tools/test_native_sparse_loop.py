#!/usr/bin/env python3
"""Execute old/new Visit loops with a recorded callback and row-composer stub.

This isolates cursor/mask/cache/IRQ semantics; it is not a graphics or timing
proof for the full producer. Separate live tests execute the real composer.
"""
import argparse,hashlib,json,random,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
SOURCE,CONTEXT,REUSE,READER,OAM,WORK=0x400,0x500,0x600,0x700,0x800,0x900
SPANS=((SOURCE,8),(CONTEXT,31),(REUSE,38),(READER,28),(OAM,256),(WORK,448))

def main():
    p=argparse.ArgumentParser();p.add_argument('--previous',type=Path,required=True);p.add_argument('--prepared',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path):
        path=Path(path).resolve();raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert bindings.get(str(path),h)==h,path;bindings[str(path)]=h;return raw
    shim=out/'shim.c';shim.write_text('''#include <uzebox.h>
volatile u8 po_epoch,po_native_prepare_open,fault_kind;
volatile u16 callback_count,fault_at;
volatile u8 callback_records[576];
u8 record_visit(u8 *v,u8 y,u8 phase,u8 *row){
 u16 i=callback_count;callback_records[i*2]=y;callback_records[i*2+1]=phase;callback_count=i+1;
 if(!phase){row[0]=1;row[1]=row[2]=row[3]=0;row[8]=88;v[5]=y-80;}
 else {v[5]=y-79;++v[30];}
 if(fault_kind && callback_count==fault_at){
  if(fault_kind==1)po_native_prepare_open=0;
  else if(fault_kind==2)++po_epoch;
  else return 0;
 }
 return 1;
}
''');bind(shim)
    targets=[]
    for kind,folder,name in (('old',a.previous,'NativeFightRowsReusedBase.inc'),('new',a.prepared,'NativeFightRowsSparseBase.inc')):
        text=bind(folder/name).decode();text=text[:text.index('.section .text.PO_NativeImmutableRows_Body')]
        for old,new in (('.Ldirty_selected:','.global unit_selected\nunit_selected:\n.Ldirty_selected:'),('.Lfield_good:','.global unit_good\nunit_good:\n.Lfield_good:')):
            assert text.count(old)==1;text=text.replace(old,new)
        text+='''
.section .text.PO_NativeImmutableRows_Body,"ax",@progbits
.Lfield_shared_enter:
 /* The row composer is deliberately stubbed only in this loop unit. */
 ldi r24,91
 std Y+35,r24
 ldi r24,1
 jmp .Lfield_row_return
.section .progmem.data.po_native_sparse_bits,"a",@progbits
.Lnative_sparse_bits:
 .byte 1,2,4,8,16,32,64,128
'''
        part=out/kind;part.mkdir(exist_ok=True);src=part/'loop.s';src.write_text(text);bind(src)
        elf=part/'loop.elf';binary=part/'loop.bin'
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-mcall-prologues','-nostdlib','-I'+str(a.prepared),'-Wl,--gc-sections,--relax,-e,PO_NativeFightRows_Visit,-u,record_visit,-u,__data_start,-u,__data_end,-u,__bss_end','-x','assembler-with-cpp',str(src),'-x','c',str(shim),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
        program,symbols=load(elf);bind(elf);flash=bind(binary).ljust(65536,b'\0');targets.append((kind,program,symbols,flash))
    rng=random.Random(0x46911901);counts=Counter();digest=hashlib.sha256();peaks=Counter();costs={};records=0
    def execute(target,mask,callback_fault=None,skip_fault=None,null=None,full=False):
        kind,program,symbols,flash=target;mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x5f]=128
        ds,de,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'));assert bss<SOURCE-1
        mem[ds:de]=flash[symbols['__data_load_start']:symbols['__data_load_start']+de-ds]
        for at,n in SPANS:mem[at-1:at+n+1]=b'\xa5'*(n+2)
        mem[SOURCE:SOURCE+8]=OAM.to_bytes(2,'little')+bytes((80,16,23,1,11,176))
        mem[CONTEXT:CONTEXT+31]=bytes(31);mem[CONTEXT+28:CONTEXT+30]=(0 if full else REUSE).to_bytes(2,'little');mem[REUSE+16:REUSE+34]=mask
        def put(n,v,z=1):at=symbols[n]&65535;mem[at:at+z]=v.to_bytes(z,'little')
        def get(n,z=1):at=symbols[n]&65535;return int.from_bytes(mem[at:at+z],'little')
        put('po_epoch',91);put('po_native_prepare_open',1)
        if callback_fault:put('fault_at',callback_fault[0],2);put('fault_kind',callback_fault[1])
        regs={r:rng.randrange(256) for r in (*range(2,18),28,29)}
        for reg,value in ((24,READER),(22,SOURCE),(16,WORK),(14,448),(12,symbols['record_visit']//2),(10,CONTEXT)):regs[reg]=value&255;regs[reg+1]=value>>8
        regs[20]=175;regs[18]=0
        if null:regs[null]=regs[null+1]=0
        trace=[];finish=None;injected=False
        def hook(pc,t,r,m):
            nonlocal finish,injected
            y=r[28]|r[29]<<8
            if pc==symbols['record_visit']:trace.append((r[22],r[20],m[y+35]))
            if pc==symbols['unit_good']:finish=(m[y+48],m[y+35])
            if skip_fault and not injected and pc==symbols[skip_fault[0]] and m[y+48]==skip_fault[1]:
                injected=True
                if skip_fault[2]=='close':put('po_native_prepare_open',0)
                else:put('po_epoch',92)
        before=bytes(mem);final={}
        _,clock,_,writes,reads=run(program,symbols['PO_NativeFightRows_Visit'],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,instruction_hook=hook,max_steps=300000)
        assert final[1]==0 and all(final[r]==regs[r] for r in (*range(2,18),28,29)) and mem[0x5d:0x5f]==(4351).to_bytes(2,'little'),(kind,'ABI')
        assert mem[0x5f]&128
        writable=set(range(ds,bss))|set(range(0xf00,4352))|{0x5d,0x5e,0x5f}|{CONTEXT+5,CONTEXT+30}
        readable=set(writable)|set(range(0x20,0x60))
        for at,n in SPANS:
            readable.update(range(at,at+n));assert mem[at-1]==mem[at+n]==165
            if at!=CONTEXT:assert mem[at:at+n]==before[at:at+n],(kind,'input changed',at)
        assert set(writes)<=writable and set(reads)<=readable,(kind,'bounds',set(writes)-writable,set(reads)-readable)
        count=get('callback_count',2);assert count<=288 and bytes(mem[symbols['callback_records']&65535:(symbols['callback_records']&65535)+2*count])==bytes(v for y,p,_ in trace for v in (y,p))
        used=[at for at in writes if at>=0xf00];peaks[kind]=max(peaks[kind],4352-min(used) if used else 0)
        return (final[24],trace,finish,bytes(mem[CONTEXT:CONTEXT+31]),get('po_epoch'),get('po_native_prepare_open'),injected),clock
    def compare(label,mask,callback_fault=None,null=None,full=False):
        nonlocal records
        results=[execute(t,mask,callback_fault=callback_fault,null=null,full=full) for t in targets]
        assert results[0][0]==results[1][0],(label,mask.hex(),callback_fault,null,full,results[0][0],results[1][0])
        value=results[0][0];selected=list(range(144)) if full else [i for i in range(144) if mask[i>>3]&(1<<(i&7))]
        if not callback_fault and not null:
            assert value[0]==1 and [(y,p) for y,p,_ in value[1]]==[(80+i,p) for i in selected for p in (0,1)]
            previous=None
            for i in selected:
                at=selected.index(i)*2;assert value[1][at][2]==(91 if previous==i-1 else 255)
                assert value[1][at+1][2]==91;previous=i
            assert value[2]==(224,91 if selected and selected[-1]==143 else 255)
        elif callback_fault:assert value[0]==0
        else:assert value[0]==0 and not value[1]
        records+=len(value[1]);counts[label]+=1;digest.update(repr((label,mask.hex(),callback_fault,null,full,value)).encode())
        c=costs.setdefault(label,[10**20,0,10**20,0]);c[0]=min(c[0],results[0][1]);c[1]=max(c[1],results[0][1]);c[2]=min(c[2],results[1][1]);c[3]=max(c[3],results[1][1])
    for band in (0,8,17):
        for byte in range(256):mask=bytearray(18);mask[band]=byte;compare('byte-pattern',bytes(mask))
    for i in range(144):mask=bytearray(18);mask[i>>3]=1<<(i&7);compare('single-row',bytes(mask))
    for start in (0,1,7,8,9,63,64,65,135,136,137,143):
        for length in (0,1,7,8,9,15,16,32):
            mask=bytearray(18)
            for i in range(start,min(start+length,144)):mask[i>>3]|=1<<(i&7)
            compare('run-boundary',bytes(mask))
    for _ in range(256):compare('seeded-mask',rng.randbytes(18))
    for null in (24,22,12):compare('NULL',bytes(18),null=null)
    compare('full-mask',b'\xff'*18);compare('no-reuse-full',bytes(18),full=True)
    mask=bytes(15 if i&1 else 0 for i in range(18))
    for kind in (1,2,3):
        for position in (1,2,5,31,71,72):compare('callback-fault',mask,callback_fault=(position,kind))
    for site in ('PO_NativeSparseLoop_Empty','PO_NativeSparseLoop_Advance','PO_NativeSparseLoop_Tail'):
        for event in ('epoch','close'):
            y=224 if site.endswith('Tail') else 216
            value,_=execute(targets[1],bytes(18),skip_fault=(site,y,event))
            assert value[0]==0 and value[-1] and not value[1],(site,event,value)
            counts['empty-tail-IRQ']+=1;digest.update(repr((site,event,value)).encode())
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/build_native_sparse_renderer.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    report=dict(passed=True,component_only=True,ship_eligible=False,actual_AVR=True,old_new_callback_order_and_gap_invalidation_exact=True,row_composer_and_callback_stubbed_for_loop_unit_only=True,physical_preempting_ISR_executed=False,counts=dict(counts),cases=sum(counts.values()),recorded_callbacks=records,maximum_stack_bytes=dict(peaks),clock_ranges_by_kind=costs,result_sha256=digest.hexdigest(),new_static_SRAM_bytes=0,new_SPI_bytes=0,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS sparse loop',report['cases'],'cases',records,'callbacks','stack',dict(peaks),flush=True)

if __name__=='__main__':main()
