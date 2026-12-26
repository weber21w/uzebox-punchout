"""Execute immutable-directory lookups, including scratch-clearing IRQs."""
import hashlib,json,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-crowd-seeds'


def main():
    OUT.mkdir(exist_ok=True)
    (OUT/'lookup.c').write_text('''#include <stdint.h>
#include "TripletAssets.h"
uint8_t po_lines[448],po_epoch,po_pose,output[8];int8_t po_x;
#define CW_OUT output
extern void crowd_read(uint8_t,uint16_t,void *,uint16_t);
static uint16_t word(const uint8_t *p){return p[0]|((uint16_t)p[1]<<8);}
#include "TripletCrowdSeeds.inc"
uint32_t lookup(int16_t top){return crowd_seed(top);}
''')
    (OUT/'stub.S').write_text('.text\n.global crowd_read\ncrowd_read:\n ret\n')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-nostdlib','-I'+str(ROOT/'src'),
        '-Wl,-Tdata=0x800590',str(OUT/'lookup.c'),str(OUT/'stub.S'),'-o',str(OUT/'lookup.elf')],check=True)
    program,symbols=load(OUT/'lookup.elf');scratch=symbols['po_lines']&65535;epoch=symbols['po_epoch']&65535
    cases=0;interrupts=0;max_cycles=0;fixture=None
    def exercise(image,pose,top,x,expected,inject=None):
        mem=bytearray(4096);mem[epoch]=77;mem[symbols['po_pose']&65535]=pose;mem[symbols['po_x']&65535]=x&255
        reads=[];out={}
        def spi(r,m):
            at=r[22]|r[23]<<8;to=r[20]|r[21]<<8;n=r[18]|r[19]<<8
            assert r[24]==0 and 31626<=at<=31627 and 0<n<=112
            m[to:to+n]=image[at:at+n];reads.append((at,n))
        result=run(program,symbols['lookup'],mem,0,77,scratch,epoch,inject=inject,
            registers={24:top&255,25:(top>>8)&255},registers_out=out,call_hooks={symbols['crowd_read']:spi})
        value=sum(out[22+i]<<(8*i) for i in range(4));assert value==expected,(pose,top,x,value,expected,inject)
        assert len(reads)>=(2 if 0<image[31626]<=16 else 1)
        return result
    for match in range(14):
        path=ROOT/f'build/128k-triplet-seeded/fight-{match:02}.bin';image=path.read_bytes()
        meta=json.loads(path.with_suffix('.json').read_text())
        for entry in meta['entries']:
            case=(image,entry['pose'],entry['top'],entry['x'],entry['address'])
            result=exercise(*case);cases+=1;max_cycles=max(max_cycles,result[1])
            if fixture is None or result[2]>fixture[1]:fixture=(case,result[2])
        for pose,top,x in ((255,64,0),(0,-128,-128),(0,127,127)):
            result=exercise(image,pose,top,x,0);cases+=1
            if fixture is None or result[2]>fixture[1]:fixture=((image,pose,top,x,0),result[2])
    case,steps=fixture
    for step in range(steps-8):exercise(*case,inject=step);interrupts+=1
    report=dict(passed=True,lookups=cases,interrupt_cases=interrupts,max_uninterrupted_cycles=max_cycles,
        capacity=131072,source_sha256=hashlib.sha256((ROOT/'src/TripletCrowdSeeds.inc').read_bytes()).hexdigest(),
        elf_sha256=hashlib.sha256((OUT/'lookup.elf').read_bytes()).hexdigest())
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
