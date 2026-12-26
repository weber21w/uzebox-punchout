#!/usr/bin/env python3
"""Compare direct-kernel checked reads to the actual C SPI provider on AVR."""
import argparse,hashlib,json,random,struct
from pathlib import Path
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('executable','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={};(a.output/'validation.json').write_text('{"passed":false}\n')
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    elf=a.executable/'rows.elf';program,symbols=load(elf);bind(elf);flash=bind(a.executable/'rows.bin').ljust(65536,b'\0')
    rng=random.Random(0x4696602);image=bytes((i^(i>>8)^(i>>16))&255 for i in range(131072));cases=[]
    for address in (0,65534,65535,65536,131070,131071,131072,0xffffff00,0xfffffff0,0xffffffff):
        for offset in (0,1,16,65535):
            for n in (0,1,2,22,128,255):
                for fault in (False,True):cases.append((address,65535,offset,n,77,0,fault))
    for address,n in ((65281,255),(65282,255),(65514,22),(65515,22),(130817,255),(130818,255)):
        cases.append((address,65535,0,n,77,0,False))
    for _ in range(512):cases.append((rng.randrange(131073) if rng.randrange(4) else rng.getrandbits(32),rng.randrange(65536),rng.randrange(65536),rng.randrange(256),rng.choice((76,77)),rng.randrange(4),bool(rng.randrange(2))))
    state,dest=0x640,0x900;mem=bytearray(65536);mem[0x22]=0xb5;epoch=symbols['po_epoch']&65535
    min_gap=999999;maximum_stack=0;clocks=[0,0];faulted=0;results={}
    for i,(address,size,offset,n,snapshot,error,fault) in enumerate(cases):
        initial=bytearray(22);struct.pack_into('<IH',initial,0,address,size);initial[20:22]=bytes((snapshot,error));outcomes=[]
        for variant,name in enumerate(('PO_NativeForegroundVector_ReadChecked','PO_NativeForegroundVector_ReadCheckedReference')):
            mem[state-1:state+23]=bytes((165,))+initial+bytes((165,));mem[dest-1:dest+256]=bytes((165,))*257;mem[epoch]=77
            class Bus(CacheSPI):
                fired=False
                def read(self,at,cycle):
                    value=super().read(at,cycle)
                    if fault and at==0x4e and not self.fired:
                        mem[epoch]=78;self.fired=True
                    return value
            bus=Bus(bytearray(image),mem);mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
            regs={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved=dict(regs);final={}
            regs.update({24:state&255,25:state>>8,22:offset&255,23:offset>>8,20:dest&255,21:dest>>8,18:n})
            value,c,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,
                io_read=bus.read,io_write=bus.write,max_steps=500000)
            assert final[1]==0 and all(final[r]==v for r,v in saved.items()) and int.from_bytes(mem[0x5d:0x5f],'little')==4351
            assert all(0x20<=at<0x60 or state<=at<state+22 or dest<=at<dest+255 or 0x1000<=at<=4351 for at in writes)
            assert mem[state-1]==mem[state+22]==mem[dest-1]==mem[dest+255]==165
            assert bus.port&16 and bus.pending is None and not bus.stores
            if bus.fired:assert not value and mem[state+21]==3
            outcomes.append((value,bytes(mem[state:state+22]),bytes(mem[dest:dest+255]),bus.reads,bus.fired))
            min_gap=min(min_gap,bus.minimum_read_gap);stack=[at for at in writes if at>=0x1000];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0);clocks[variant]+=c
        assert outcomes[0]==outcomes[1],(i,cases[i],outcomes)
        faulted+=outcomes[0][-1];tag=str((outcomes[0][0],outcomes[0][1][21]));results[tag]=results.get(tag,0)+1
        if (i+1)%512==0:print('PASS direct checked SPI read',i+1,flush=True)
    for path in (Path(__file__),ROOT/'src/NativeForegroundVectorReadSPI.s',ROOT/'src/NativeForegroundVectorFindSupport.c',ROOT/'src/PlayableNativeRows.c',ROOT/'kernel/spiram.s',ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,differentials=len(cases),actual_epoch_faults=faulted,
        clocks=clocks,maximum_component_stack_bytes=maximum_stack,minimum_SPI_read_gap=min_gap,results=results,
        real_kernel_SPI=True,kernel_count_high_byte_cleared=True,generic_failing_backend_supported_by_separate_variant=True,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS direct checked SPI',len(cases),clocks,faulted,flush=True)

if __name__=='__main__':main()
