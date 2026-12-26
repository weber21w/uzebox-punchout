#!/usr/bin/env python3
"""Describe every final record using executed AVR ASM and real kernel SPI.

The unchanged production descriptor routine must recover all old rooted and
new referee records from the persisted multi-segment PT52 directory. No
host shortcut supplies the literal address, trim, prefix or source bytes.
"""
import argparse,hashlib,json,random,struct
from pathlib import Path
from native_referee_palette import resident
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared',type=Path,required=True)
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-referee-ready-allocated-v75')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    reports=[]
    for folder in (a.prepared,a.layouts):
        v=json.loads(bind(folder/'validation.json'));assert v['passed'];reports.append(v)
        for path,h in v['source_bindings'].items():bind(Path(path),h)
    elf=a.prepared/'prepare.elf';bind(elf);program,symbols=load(elf)
    flash=bytearray(65536);binary=bind(a.prepared/'prepare.bin');flash[32768:32768+len(binary)]=binary
    mem=bytearray(65536);bus=None;state=0x640;output=0x700;rng=random.Random(0x4697505)
    cases=[];calls=maximum_stack=maximum_clocks=valid=invalid=0
    def call(name,args):
        nonlocal calls,maximum_stack,maximum_clocks
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(args);saved=dict(regs);final={}
        _,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=1000000)
        assert final[1]==0 and all(final[i]==v for i,v in saved.items() if i in (*range(2,18),28,29))
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None and not bus.stores
        allowed=set(range(0x20,0x60))|set(range(state,state+16))|set(range(output,output+6))|set(range(0x1000,4352))
        assert set(writes)<=allowed,(name,set(writes)-allowed)
        assert mem[state-1]==mem[state+16]==mem[output-1]==mem[output+6]==165
        stack=[at for at in writes if at>=0x1000];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        maximum_clocks=max(maximum_clocks,clocks);calls+=1;return final[24],clocks
    for match in range(14):
        for ext in ('bin','json'):bind(a.layouts/f'fight-{match:02}.{ext}')
        data=resident(a.layouts,match);mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
        mem[symbols['po_epoch']&65535]=77;mem[symbols['po_native_prepare_open']&65535]=1;mem[symbols['po_native_source_front']&65535]=0
        bus=CacheSPI(bytearray(data['image']),mem);mem[state-1:state+17]=b'\xa5'*18;mem[output-1:output+7]=b'\xa5'*8
        assert call('PO_NativeDirectRecords_Init',{24:state&255,25:state>>8,22:match})[0]
        initialized=bytes(mem[state:state+16]);blank=0;new_ref=0
        def args(rid):return {24:state&255,25:state>>8,20:rid&255,21:rid>>8&255,22:rid>>16&255,23:rid>>24&255,18:output&255,19:output>>8}
        for rid,record in enumerate(data['records']):
            mem[output:output+6]=b'\xa5'*6
            ok,_=call('PO_NativeDirectRecords_Describe',args(rid));assert ok,(match,rid,'ASM descriptor rejected')
            at,prefix,length=struct.unpack('<IBB',mem[output:output+6]);assert prefix<=22 and length<=22-prefix
            if length:
                assert 0<=at<at+length<=131072 and at//65536==(at+length-1)//65536
                restored=bytes(prefix)+bus.image[at:at+length]+bytes(22-prefix-length)
            else:
                assert at==0 and prefix==22;restored=bytes(22);blank+=1
            assert restored==record,(match,rid,'Wrong physical literal')
            valid+=1
            if rid in {s['record'] for s in data['layout']['referee_sources']['rows']}:new_ref+=1
        assert new_ref==22
        for rid in (len(data['records']),len(data['records'])+1,32768,65535,65536,131071,0xffffffff):
            mem[state:state+16]=initialized;mem[output:output+6]=b'\xa5'*6
            assert not call('PO_NativeDirectRecords_Describe',args(rid))[0]
            assert mem[output:output+6]==b'\xa5'*6;invalid+=1
        assert bytes(bus.image)==data['image']
        item=dict(match=match,records=len(data['records']),referee_rows=new_ref,blank_rows=blank,packet_segments=data['layout']['packed_records']['segments'])
        cases.append(item);print('PASS actual ASM source descriptors',match,len(data['records']),flush=True)
    for name in ('test_native_collected_source_records.py','native_referee_palette.py','native_cache_spi.py','pose_avr_test_cpu.py'):bind(ROOT/'tools'/name)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=reports[0]['compiler'],
        profiles=14,actual_ASM_record_descriptions=valid,actual_ASM_invalid_ID_rejections=invalid,AVR_calls=calls,
        every_rooted_and_new_referee_source_exact=True,actual_kernel_SPI=True,unchanged_SPI_images=True,ABI_memory_and_stack_guards=True,
        maximum_component_stack_bytes=maximum_stack,maximum_call_clocks=maximum_clocks,minimum_SPI_read_gap=bus.minimum_read_gap,
        new_static_SRAM_bytes=0,new_SPI_bytes=0,field469_verified=False,whole_bout_pacing_verified=False,cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
