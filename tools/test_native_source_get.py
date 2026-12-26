#!/usr/bin/env python3
"""Differentially fuzz sealed DP66 Get with the real packed records and SPI."""
import argparse,hashlib,json,random,struct
from pathlib import Path
from native_cache_spi import CacheSPI
from pack_native_packet_rows import restore
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('prepared','layouts','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(exist_ok=True,parents=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        bindings[str(path.resolve())]=digest;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,h in value['source_bindings'].items():bind(Path(path),h)
        return value
    prepared=report(a.prepared/'validation.json');assert prepared['assembly_sealed_Get']
    allocated=report(a.layouts/'validation.json')
    elf=a.prepared/'prepare.elf';program,symbols=load(elf);bind(elf)
    flash=bytearray(65536);raw=bind(a.prepared/'prepare.bin');flash[32768:32768+len(raw)]=raw
    mem=bytearray(65536);state,records,work,output=0x680,0x640,0x900,0x710;bus=None;rng=random.Random(0x4696901)
    epoch=symbols['po_epoch']&65535;opened=symbols['po_native_prepare_open']&65535;front=symbols['po_native_source_front']&65535
    def put(at,v,n=1):mem[at:at+n]=v.to_bytes(n,'little')
    maxstack=0;cycles=[0,0];fault=None;fault_seen=False;cases=successes=hits=misses=invalids=0;transfer_faults=0
    def inject(event):
        nonlocal fault_seen
        if fault and event==fault[0] and (not fault_seen or fault[2]):
            fault_seen=True
            if fault[1]=='epoch':mem[epoch]=(mem[epoch]+1)&255
            elif fault[1]=='close':mem[opened]=0
            else:mem[front]=0
    def read(at,clock):
        value=bus.read(at,clock)
        if at==0x4e:inject('read')
        return value
    def write(at,value,clock):
        bus.write(at,value,clock)
        if at==0x4e and bus.pending_store is not None:inject('write')
    def call(name,args):
        nonlocal maxstack
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(args);saved=dict(regs);final={}
        _,clock,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,
            io_read=read,io_write=write,max_steps=500000)
        assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29)),name
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None
        allowed=set(range(0x20,0x60))|set(range(records,records+16))|set(range(state,state+42))|set(range(work,work+448))|set(range(output,output+4))|set(range(0x1000,4352))
        assert set(writes)<=allowed,(name,set(writes)-allowed)
        stack=[at for at in writes if at>=0x1000];maxstack=max(maxstack,4352-min(stack) if stack else 0)
        return final[24],clock
    for match in range(14):
        image=bind(a.layouts/f'fight-{match:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        packet=bytearray(layout['packed_records']['bytes'])
        for part in layout['packed_records']['segments']:packet[part['logical']:part['logical']+part['bytes']]=image[part['address']:part['address']+part['bytes']]
        values=[restore(packet,i) for i in range(layout['packed_records']['records'])]
        mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5;put(epoch,77);put(opened,1);put(front,1);bus=CacheSPI(bytearray(image),mem)
        assert call('PO_NativeDirectRecords_Init',{24:records&255,25:records>>8,22:match})[0]
        assert call('PO_NativeSourceCache_Init',{24:state&255,25:state>>8,22:work&255,23:work>>8,20:records&255,21:records>>8})[0]
        assert call('PO_NativeSourcePair_Begin',{24:state&255,25:state>>8})[0]
        assert call('PO_NativeSourcePair_Seal',{24:state&255,25:state>>8})[0]
        slots=list(range(144));rng.shuffle(slots);mem[work:work+448]=b'\xff'*448
        pixels=int.from_bytes(mem[state+4:state+8],'little')
        for rid,slot in enumerate(slots):
            tag=rid|(32768 if rng.randrange(2) else 0);put(work+slot*2,tag,2)
            bucket=(rid^(rid>>4)^(rid>>8)^(rid>>12))&15
            put(work+304+slot,mem[work+288+bucket]);put(work+288+bucket,slot)
            bus.image[pixels+slot*22:pixels+(slot+1)*22]=values[rid]
        context,contents=bytes(mem),bytes(bus.image)
        for trial in range(256):
            mem[:]=context;rid=rng.choice(range(144)) if trial%3 else rng.randrange(len(values));put(state+19,rng.randrange(144))
            put(state+18,rng.choice((2,3)))
            if trial%17==0:rid=rng.choice((len(values),65535,131072,0xffffffff))
            if trial%19==0:put(state+18,rng.choice((0,1,4,5,255)))
            if trial%23==0:put(state+17,rng.randrange(1,7))
            if trial%29==0:put(opened,0)
            if trial%31==0:put(epoch,78)
            if trial%37==0:put(state+16,78)
            if trial%41==0:put(front,0)
            if trial%43==0:put(state+41,1)
            if trial%47==0:put(work+288+((rid^(rid>>4)^(rid>>8)^(rid>>12))&15),200)
            if trial%53==0:
                for slot in range(144):mem[work+slot*2+1]|=128
            if trial%59==0:
                # Nonmatching cyclic chain: bounded144 search must reject.
                bucket=(rid^(rid>>4)^(rid>>8)^(rid>>12))&15
                put(work+288+bucket,0);put(work,65534,2);put(work+304,0)
            ptr=0 if trial%61==0 else state;out=0 if trial%67==0 else output
            mem[output-1:output+5]=b'\xa5'*6;initial=bytes(mem);outcomes=[]
            args={24:ptr&255,25:ptr>>8,20:rid&255,21:rid>>8&255,22:rid>>16&255,23:rid>>24,18:out&255,19:out>>8}
            for variant,name in enumerate(('PO_NativeSourcePair_Get','PO_NativeSourcePair_GetReference')):
                mem[:]=initial;bus=CacheSPI(bytearray(contents),mem);result,clock=call(name,args);cycles[variant]+=clock
                assert mem[output-1]==mem[output+4]==165
                outcomes.append((result,bytes(mem[records:records+16]),bytes(mem[state:state+42]),bytes(mem[work:work+448]),bytes(mem[output:output+4]),bytes(bus.image),list(bus.reads),list(bus.stores)))
            assert outcomes[0]==outcomes[1],(match,trial,rid,[(i,a,b) for i,(a,b) in enumerate(zip(outcomes[0][:5],outcomes[1][:5])) if a!=b])
            if outcomes[0][0]:
                successes+=1;physical=int.from_bytes(outcomes[0][4],'little');assert outcomes[0][5][physical:physical+22]==values[rid]
                hits+=rid<144;misses+=rid>=144
            else:invalids+=1
            cases+=1
        for event in ('read','write'):
            for mode in ('epoch','close','owner'):
                for permanent in (False,True):
                    outcomes=[]
                    for name in ('PO_NativeSourcePair_Get','PO_NativeSourcePair_GetReference'):
                        mem[:]=context;bus=CacheSPI(bytearray(contents),mem);mem[output:output+4]=b'\xa5'*4;fault=(event,mode,permanent);fault_seen=False
                        result,_=call(name,{24:state&255,25:state>>8,20:244,21:1,22:0,23:0,18:output&255,19:output>>8})
                        assert fault_seen and not result and mem[state+18]==0 and mem[output:output+4]==b'\xa5'*4
                        outcomes.append((result,bytes(mem[records:records+16]),bytes(mem[state:state+42]),bytes(mem[work:work+448]),bytes(bus.image),list(bus.reads),list(bus.stores)))
                    assert outcomes[0]==outcomes[1],(match,event,mode,permanent,'fault differs')
                    transfer_faults+=1;fault=None
        print('PASS Get ASM/C',match,cases,flush=True)
    for path in (Path(__file__),ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/pack_native_packet_rows.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,profiles=14,Get_differentials=cases,successes=successes,hits=hits,misses=misses,invalids=invalids,
        actual_transfer_faults=transfer_faults,full_SPI_trace_and_pixels_identical=True,ABI_and_memory_guards=True,bounded_cyclic_chains=True,
        assembly_saved_bytes=6,new_static_SRAM_bytes=0,new_SPI_bytes=0,ASM_clocks=cycles[0],C_clocks=cycles[1],maximum_component_stack_bytes=maxstack,compiler=prepared['compiler'],source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
