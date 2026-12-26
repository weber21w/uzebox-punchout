#!/usr/bin/env python3
"""Execute the experimental native KO scanline on linked AVR instructions.

Checks both branch paths, every visible row, randomized framebuffer/palette/
triplet bytes, SPI transaction spacing, decoded RGB writes, clears and the
registers required by the following Mac ICALL.  This is a component proof;
it does not claim that the native renderer has shipped.
"""
import hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from test_triplet_video import Bus
from native_mac_strip import generate
from generate_triplet_pixels import resident_generate
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build/native-mac-strip-avr'

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    ops,plan=generate();baseline=resident_generate()[1]
    assert plan['complete'] and plan['total_cycles']==1523
    assert plan['video_output_cycles']==baseline['video_output_cycles']
    lines=['#include <avr/io.h>','.equ META,0x580','.equ KOFLAG,0x586',
        '.equ VIDEO,0x08','.equ SPI_DATA,0x2e','.equ PORT_A,0x02',
        '.equ GP0,0x1e','.equ GP1,0x2a','.equ GP2,0x2b',
        '.text','.global strip_test','strip_test:']
    for clock,op,cost in ops:
        op=op.replace('SPDR','SPI_DATA').replace('PORTA','PORT_A')
        for i in range(3):op=op.replace('GPIOR'+str(i),'GP'+str(i))
        lines+=[' '+op]
    lines+=['.global strip_done','strip_done:',' clr r1',' ret']
    source=OUT/'strip.S';source.write_text('\n'.join(lines)+'\n')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,-e,strip_test',str(source),'-o',str(OUT/'strip.elf')],check=True)
    program,symbols=load(OUT/'strip.elf');rng=random.Random(0x469)
    cases=0
    for flag in (0,7):
      for y in range(80,224):
       for repeat in range(3):
        mem=bytearray(rng.randbytes(65536));image=bytearray(rng.randbytes(131072))
        mem[0x22]=0xa5&~16;mem[0x586]=flag
        base=0x900;nextbase=0xa00;dest=nextbase+96
        before=bytes(mem);colors=[rng.randrange(256) for _ in range(3)]
        regs={3:0,4:nextbase&255,5:nextbase>>8,6:93,7:17,8:123,10:y,
            11:colors[0],12:base&255,13:base>>8,14:0x80,15:0xf4,
            16:colors[1],17:colors[2],18:255,23:0,24:0x00,25:0x40,
            26:dest&255,27:dest>>8,28:base&255,29:base>>8,
            30:(nextbase+48)&255,31:(nextbase+48)>>8}
        bus=Bus(image,mem);bus.phase=1;bus.last=-16;video=[];final={}
        def write(at,value,cycle):
            bus.write(at,value,cycle)
            if at==0x28:video.append((cycle,value))
        def hook(pc,cycle,r,m):
            if pc==symbols['strip_done']:final.update(enumerate(r));assert cycle==1523
        run(program,symbols['strip_test'],mem,0,0,0,0,registers=regs,
            preserved_registers=(),io_read=bus.read,io_write=write,instruction_hook=hook)
        expected=[colors[0]]*8+list(before[base:base+224])+[colors[0]]*8
        if flag==0 and 145<=y<=151:
            mask=0x87 if y in (145,151) else 0x33
            expected[208:216]=[colors[2] if mask>>i&1 else colors[1] for i in range(8)]
        assert [v for _,v in video]==expected+[0],(flag,y,repeat,'pixels')
        assert [c for c,_ in video]==plan['video_output_cycles']+[1521],(flag,y,'phase')
        assert mem[base+96:base+208]==bytes([colors[0]])*112,(flag,y,'clears')
        assert mem[nextbase+48:nextbase+92]==bytes([colors[0]])*44
        rgb=[]
        for code in image[0x4000:0x4015]:rgb.extend(before[(ch<<8)+code] for ch in (1,2,3))
        rgb.append(image[0x4015]^colors[0])
        assert mem[dest:dest+64]==bytes(rgb),(flag,y,'decoded RGB')
        assert mem[0x580:0x583]==bytes((image[128130],image[128640],image[128641]))
        assert mem[0x3e]==image[128128] and mem[0x4a]==image[128129] and mem[0x4b]==image[128642]
        assert bus.port&16 and bus.writes==0 and bus.minimum>=17
        for reg in (3,4,5,6,7,8,10,11,12,13,14,15,16,17):
            assert final[reg]==regs[reg],(flag,y,'ICALL register',reg)
        assert final[28]+256*final[29]==base+224
        cases+=1
    report=dict(passed=True,component_only=True,runtime_integrated=False,cases=cases,
        seed=0x469,scanline_cycles=1523,output_phase_matches_original=True,
        plan=plan,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        executable_sha256=hashlib.sha256((OUT/'strip.elf').read_bytes()).hexdigest())
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS',cases,'linked AVR scanlines; unchanged 1523 clocks and pixel phase')
if __name__=='__main__':main()
