#!/usr/bin/env python3
"""Execute cached foreground rebuild/recovery faults on the real SPI ELF."""
import argparse,hashlib,json,random,subprocess
from pathlib import Path
from capture_native_display import unpack,metadata
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('stage','layouts','captures','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(exist_ok=True,parents=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed']
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        return v
    stage=report(a.stage/'validation.json');assert stage['exact_input_cache'];report(a.layouts/'validation.json')
    captures=report(a.captures/'validation.json');match=11
    c=next(c for c in captures['cases'] if c['match']==match and c['profile']=='pressure')
    snapshot=unpack(a.captures/c['snapshot_file'])[0];bind(a.captures/c['snapshot_file'],c['sha256']);m=metadata(snapshot)
    original=bind(a.layouts/f'fight-{match:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
    program,syms=load(a.stage/'rows.elf');flash=bind(a.stage/'rows.bin').ljust(65536,b'\0');bind(a.stage/'rows.elf')
    state,source,frame,oam,work=0x640,0x680,0x700,0x800,0x900;epoch=syms['po_epoch']&65535;opened=syms['po_native_prepare_open']&65535
    mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5;mem[epoch]=77;mem[opened]=1
    mem[oam:oam+256]=snapshot[2048:2304];mem[source:source+8]=oam.to_bytes(2,'little')+bytes((80,16 if m['control']&32 else 8,m['low_fe'],m['high_fe'],match,m['bottom_scroll']))
    bus=CacheSPI(bytearray(original),mem);cache=layout['native_foreground_cache'];pose=layout['fixed_addresses']['pose_cache'];valid=cache['valid'];rng=random.Random(0x4696703);fault=None;seen=False;maxstack=0
    args={24:state&255,25:state>>8,22:source&255,23:source>>8,20:work&255,21:work>>8,18:324&255,19:324>>8,16:frame&255,17:frame>>8}
    allowed_SPI=set(range(pose,pose+432))|set(range(cache['inline_address'],cache['inline_address']+200))|set(range(cache['tail_address'],cache['tail_address']+49))|{valid}
    def inject(kind):
        nonlocal seen
        if fault and fault[0]==kind and not seen:
            seen=True
            if fault[1]=='close':mem[opened]=0
            else:mem[epoch]=(mem[epoch]+1)&255
    def read(at,clock):
        value=bus.read(at,clock)
        if at==0x4e and bus.reads and bus.reads[-1]==cache['inline_address']:inject('snapshot-read')
        return value
    def write(at,value,clock):
        bus.write(at,value,clock)
        if at==0x4e and bus.pending_store is not None:
            address,data=bus.pending_store
            if address==valid:inject('validate-write' if data else 'invalidate-write')
            elif pose<=address<pose+432:inject('table-write')
            elif address==cache['inline_address']:inject('snapshot-write')
    def call(name,params):
        nonlocal maxstack
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(params);saved=dict(regs);final={}
        _,clock,_,writes,_=run(program,syms[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,
            io_read=read,io_write=write,max_steps=5000000)
        assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29))
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None
        assert all(0x20<=v<0x60 or state<=v<state+22 or frame<=v<frame+6 or work<=v<work+324 or 0xd00<=v<4352 for v in writes)
        stack=[v for v in writes if v>=0xd00];maxstack=max(maxstack,4352-min(stack) if stack else 0)
        return final[24],clock
    assert call('PO_NativeForegroundFixed_Init',{24:state&255,25:state>>8,22:match})[0]
    assert call('PO_NativeForegroundRows_Fill',args)[0];baseline_mem=bytes(mem);baseline_image=bytes(bus.image);expected=baseline_image[pose:pose+432]
    assert baseline_image[valid]==1
    cases=[]
    for event in ('snapshot-read','invalidate-write','table-write','snapshot-write','validate-write'):
        for mode in ('epoch','close'):
            mem[:]=baseline_mem;bus=CacheSPI(bytearray(baseline_image),mem);mem[epoch]=255 if mode=='epoch' else 77;mem[opened]=1
            # Sprite priority does not change this foreground-only table, but
            # MUST change the exact input snapshot and force a full rebuild.
            if event!='snapshot-read':mem[oam+14]^=32
            mem[work:work+324]=b'\xcc'*324;mem[frame+5]=1;fault=(event,mode);seen=False
            result,clock=call('PO_NativeForegroundRows_Fill',args)
            assert seen and not result and mem[frame+5]==0 and mem[state+21]==3,(event,mode,seen,result)
            assert not call('PO_NativeForegroundRows_Ready',{24:frame&255,25:frame>>8})[0]
            assert all(at in allowed_SPI for at,v in bus.stores)
            assert all(x==y or i in allowed_SPI for i,(x,y) in enumerate(zip(baseline_image,bus.image)))
            if event in ('invalidate-write','table-write','snapshot-write'):assert bus.image[valid]==0
            if event in ('snapshot-read','validate-write'):assert bus.image[valid]==1
            if event=='table-write':assert any(pose<=at<pose+432 for at,v in bus.stores)
            writes=len(bus.stores);fault=None;mem[opened]=1
            result,recovery=call('PO_NativeForegroundRows_Fill',args)
            assert result and mem[frame+5]==1 and bus.image[valid]==1 and bus.image[pose:pose+432]==expected
            assert call('PO_NativeForegroundRows_Ready',{24:frame&255,25:frame>>8})[0]
            if event in ('snapshot-read','validate-write'):assert len(bus.stores)==writes
            snapshot_bytes=bytes(bus.image[cache['inline_address']:cache['inline_address']+200]+bus.image[cache['tail_address']:cache['tail_address']+49])
            assert snapshot_bytes==bytes(mem[oam+12:oam+256]+mem[source+3:source+8])
            cases.append(dict(event=event,fault=mode,rejected=True,failed_clocks=clock,recovery_clocks=recovery,unrelated_SPI_unchanged=True,exact_table_recovered=True,epoch_wrap=mode=='epoch'))
            print('PASS cache fault',event,mode,clock,recovery,flush=True)
    fault=None;mutations=0
    for address in (oam+12,oam+255,oam+14,source+3,source+4,source+5,source+7):
        mem[:]=baseline_mem;bus=CacheSPI(bytearray(baseline_image),mem);mem[address]^=1;mem[opened]=1;before=len(bus.stores)
        result,_=call('PO_NativeForegroundRows_Fill',args)
        assert any(at==valid and value==0 for at,value in bus.stores[before:]),address
        if result:assert bus.image[valid]==1 and mem[frame+5]==1
        else:assert bus.image[valid]==0 and mem[frame+5]==0
        mutations+=1
    malformed=0
    for offset,data in ((0,b'BAD!'),(4,b'\0'),(5,b'\0'),(6,(65530).to_bytes(3,'little')),(6,pose.to_bytes(3,'little')),
        (6,layout['foreground_index']['address'].to_bytes(3,'little')),(6,layout['native_source_pair']['pixels'][1].to_bytes(3,'little')),
        (6,layout['native_row_lookup']['segments'][0]['address'].to_bytes(3,'little')),(9,b'\1'),(10,b'\2'),(11,b'\1')):
        bad=bytearray(baseline_image);where=cache['directory']+offset;bad[where:where+len(data)]=data
        mem[:]=baseline_mem;bus=CacheSPI(bad,mem);before=bytes(bus.image)
        result,_=call('PO_NativeForegroundRows_Fill',args)
        assert not result and mem[frame+5]==0 and not bus.stores and bytes(bus.image)==before
        malformed+=1
    for p in (Path(__file__),ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/capture_native_display.py'):bind(p)
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,cases=cases,malformed_headers=malformed,mutated_input_cases=mutations,
        partial_private_table_write_exercised=True,invalidate_before_table_write=True,commit_after_complete_snapshot=True,exact_snapshot_compared=True,
        maximum_component_stack_bytes=maxstack,concurrent_ISR_SPI_theft_verified=False,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
