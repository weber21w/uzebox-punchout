#!/usr/bin/env python3
"""AVR exact-matcher malformed-key/state and byte-level epoch differentials."""
import argparse
import hashlib
import json
import random
import struct
from pathlib import Path
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
from test_native_foreground_index import positions
from build_native_foreground_index import encode_vector

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('matcher','layouts','index','output'):parser.add_argument('--'+key,type=Path,required=True)
    a=parser.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    report_path=a.output/'validation.json';report_path.write_text('{"passed":false}\n');bindings={}
    def bind(p):
        data=p.read_bytes();bindings[str(p.resolve())]=hashlib.sha256(data).hexdigest();return data
    elf=a.matcher/'vector.elf';program,symbols=load(elf);bind(elf)
    flash=bind(a.matcher/'vector.bin').ljust(65536,b'\0');mem=bytearray(65536);mem[0x22]=0xb5
    epoch=symbols['po_epoch']&65535;state,keybuf,dest=0x640,0x800,0xa00
    rng=random.Random(0x4696404);maximum_stack=0;min_gap=999999
    def call(name,args,bus):
        nonlocal maximum_stack,min_gap
        mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
        regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved=dict(regs);regs.update(args);final={}
        value,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=1500000)
        assert final[1]==0 and all(final[r]==v for r,v in saved.items()),name
        assert int.from_bytes(mem[0x5d:0x5f],'little')==4351
        assert all(0x20<=p<0x60 or state<=p<state+22 or dest<=p<dest+24 or 0x1000<=p<=4351 for p in writes),(name,writes)
        stack=[p for p in writes if p>=0x1000]
        maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        min_gap=min(min_gap,bus.minimum_read_gap)
        assert bus.port&16 and bus.pending is None and not bus.stores
        return value,clocks
    fixtures=[]
    for match in (0,11,13):
        image=bind(a.layouts/f'fight-{match:02}.bin');groups=json.loads(bind(a.index/f'groups-{match:02}.json'))
        g=max(groups,key=lambda g:len(bytes.fromhex(g['key'])))
        key=bytes.fromhex(g['key']);anchors=positions(key);q=bytes((anchors[min(1,len(anchors)-1)],7))+key
        bus=CacheSPI(bytearray(image),mem);mem[epoch]=77
        assert call('PO_NativeForegroundIndex_Init',{24:state&255,25:state>>8,22:match},bus)[0]
        saved=bytes(mem[state:state+22]);fixtures.append((match,image,q,saved))
    # Maximum legal key and a one-bucket cyclic collision chain. The C
    # reference defines the same bounds; no production asset is changed.
    q=bytes((100,7,61,0,0))+b''.join(bytes((i%32,i,0,0)) for i in range(61))
    image=bytearray(131072);address=0x4000;entry=26;vector=278
    struct.pack_into('<H',image,address+24,entry)
    struct.pack_into('<HHB',image,address+entry,entry,vector,len(q)-2)
    image[address+entry+5:address+vector]=q[2:]
    payload=encode_vector([(1,0)]*8,7);image[address+vector]=len(payload)
    image[address+vector+1:address+vector+1+len(payload)]=payload
    saved=struct.pack('<I7H4B',address,vector+1+len(payload),1,entry,vector,128,1,64,7,0,77,0)
    assert len(saved)==22 and len(q)==249
    fixtures.append(('synthetic-max-key',bytes(image),q,saved))
    cases=[];differentials=0;fault_cases=0;key_lengths=[]
    for match,image,q,saved in fixtures:
        key_lengths.append(len(q));variants=[('valid',q,len(q),saved,None)]
        for n in (0,1,8,9,249,250,256,65535):variants.append((f'length{n}',q,n,saved,None))
        for null in ('state','key','output'):variants.append((null,q,len(q),saved,null))
        for error in (1,2,3):
            changed=bytearray(saved);changed[21]=error;variants.append((f'error{error}',q,len(q),bytes(changed),None))
        for offset in (12,14):
            changed=bytearray(saved);changed[offset:offset+2]=b'\0\0';variants.append((f'state{offset}',q,len(q),bytes(changed),None))
        for value in (0,8,255):
            for at in (0,1,2,3,4,5,7,8):
                if at>=len(q):continue
                changed=bytearray(q);changed[at]=value;variants.append((f'key{at}={value}',bytes(changed),len(q),saved,None))
        for i in range(128):
            changed=bytearray(q);changed[rng.randrange(len(changed))]^=1<<rng.randrange(8)
            variants.append((f'bitflip{i}',bytes(changed),len(q),saved,None))
        def compare(label,key,n,initial,null=None,fault=None):
            nonlocal differentials,fault_cases
            observed=[]
            for name in ('PO_NativeForegroundVector_Find','PO_NativeForegroundVector_FindReference'):
                mem[state-1:state+23]=bytes((165,))+initial+bytes((165,))
                mem[keybuf-1:keybuf+250]=bytes((165,))*251;mem[keybuf:keybuf+len(key)]=key
                mem[dest-1:dest+25]=bytes((165,))*26;mem[epoch]=77
                class FaultSPI(CacheSPI):
                    fired=False
                    def read(self,at,cycle):
                        value=super().read(at,cycle)
                        if fault is not None and at==0x4e and not self.fired and len(self.reads)==fault:
                            mem[epoch]=78;self.fired=True
                            # An IRQ may reclaim caller key scratch. Neither
                            # matcher may consume it after the read returns.
                            mem[keybuf:keybuf+len(key)]=bytes((204,))*len(key)
                        return value
                bus=FaultSPI(bytearray(image),mem)
                sa=0 if null=='state' else state;ka=0 if null=='key' else keybuf;da=0 if null=='output' else dest
                args={24:sa&255,25:sa>>8,22:ka&255,23:ka>>8,20:n&255,21:n>>8,18:da&255,19:da>>8}
                value,clocks=call(name,args,bus)
                assert mem[state-1]==mem[state+22]==mem[keybuf-1]==mem[keybuf+249]==mem[dest-1]==mem[dest+24]==165
                if fault is None:assert bytes(mem[keybuf:keybuf+len(key)])==key
                else:
                    assert bus.fired and value==0 and mem[state+21]==3,(label,name,'fault')
                    assert bytes(mem[dest:dest+24])==bytes((165,))*24
                observed.append((value,bytes(mem[state:state+22]),bytes(mem[dest:dest+24]),bus.reads))
            assert observed[0]==observed[1],(match,label,observed)
            differentials+=1
            if fault is not None:fault_cases+=1
            return len(observed[0][3])
        for label,key,n,initial,null in variants:compare(label,key,n,initial,null)
        count=compare('measure',q,len(q),saved)
        for fault in range(1,count+1):compare(f'fault{fault}',q,len(q),saved,fault=fault)
        cases.append(dict(match=match,key_bytes=len(q),variants=len(variants),payload_byte_faults=count))
        print('PASS AVR matcher malformed/epoch',cases[-1],flush=True)
    for p in (Path(__file__),ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_native_packet_raster.py',
              ROOT/'src/NativeForegroundVectorFind.s',ROOT/'src/NativeForegroundVectorFindSupport.c',ROOT/'src/PunchOutNativeForegroundVector.c'):bind(p)
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        assembly_C_matcher_differentials=differentials,byte_epoch_fault_cases=fault_cases,cases=cases,
        minimum_SPI_read_gap=min_gap,maximum_component_stack_bytes=maximum_stack,
        output_atomic_on_interruption=True,caller_key_may_be_overwritten_by_IRQ=True,
        logical_epoch_faults_not_real_preempting_ISR=True,source_bindings=bindings)
    report_path.write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
