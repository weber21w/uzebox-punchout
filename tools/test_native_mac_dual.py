#!/usr/bin/env python3
"""Execute the nine-byte command prefetch on linked AVR scanlines.

Checks both SPI banks, palette decoding, every pixel timestamp, clears, next
OP/A command bytes and the skewed current B pointer/X. This is a component
proof; it does not validate the two-actor drawing code or final allocation.
"""
import argparse,hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from test_triplet_video import Bus
from native_mac_dual import generate
from generate_triplet_pixels import resident_generate

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/native-mac-dual-prefetch-avr'

def main():
    global OUT
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--ko-strip',action='store_true')
    p.add_argument('--erase-band',action='store_true');a=p.parse_args()
    if a.ko_strip:OUT=ROOT/'build/native-mac-dual-ko-prefetch-avr'
    if a.erase_band:OUT=ROOT/('build/native-mac-dual-right-ko-prefetch-avr' if a.ko_strip else 'build/native-mac-dual-right-prefetch-avr')
    OUT.mkdir(parents=True,exist_ok=True);ops,plan=generate(a.ko_strip,clear_right=a.erase_band);baseline=resident_generate()[1]
    assert plan['complete'] and plan['total_cycles']==1523
    assert plan['video_output_cycles']==baseline['video_output_cycles']
    lines=['.equ META,0x580','.equ KOFLAG,0x586','.equ VIDEO,0x08','.equ SPI_DATA,0x2e',
        '.equ PORT_A,0x02','.equ GP0,0x1e','.equ GP1,0x2a','.equ GP2,0x2b',
        '.text','.global dual_test','dual_test:']
    for clock,op,cost in ops:
        op=op.replace('SPDR','SPI_DATA').replace('PORTA','PORT_A')
        for i in range(3):op=op.replace('GPIOR'+str(i),'GP'+str(i))
        lines.append(' '+op)
    lines+=['.global dual_done','dual_done:',' clr r1',' ret']
    source=OUT/'dual.S';source.write_text('\n'.join(lines)+'\n')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,-e,dual_test',
        str(source),'-o',str(OUT/'dual.elf')],check=True)
    program,symbols=load(OUT/'dual.elf');rng=random.Random(0x4699);cases=0
    for trial in range(512):
        mem=bytearray(rng.randbytes(65536));spi=bytearray(rng.randbytes(131072))
        mem[0x22]=0xA5&~16;base=0x900;nextbase=0xA00;dest=nextbase+96
        flag=((trial//144)&1)*7;mem[0x586]=flag
        wide=a.erase_band and trial&2
        erase_start=48+(trial%17) if wide else 48
        erase_gap=208-(erase_start+32) if wide else 0
        if a.erase_band:mem[0x4b]=erase_gap
        before=bytes(mem);bank=trial&1;address=rng.randrange(0x1000,0x8000)
        command=rng.randrange(0xC000,0xFD00);blue=rng.randrange(256)
        regs={3:0,4:nextbase&255,5:nextbase>>8,6:93,7:17,8:123,10:80+trial%144,
            11:blue,12:base&255,13:base>>8,14:command&255,15:command>>8,
            16:rng.randrange(256),17:rng.randrange(256),18:255,23:bank,
            24:address&255,25:address>>8,26:dest&255,27:dest>>8,
            28:base&255,29:base>>8,30:(nextbase+48)&255,31:(nextbase+48)>>8}
        if a.erase_band:
            regs.update({30:(nextbase+erase_start+4)&255,31:(nextbase+erase_start+4)>>8})
        bus=Bus(spi,mem);bus.phase=1;bus.last=-16;video=[];final={}
        def write(at,value,cycle):
            bus.write(at,value,cycle)
            if at==0x28:video.append((cycle,value))
        def hook(pc,cycle,r,m):
            if pc==symbols['dual_done']:final.update(enumerate(r));assert cycle==1523
        run(program,symbols['dual_test'],mem,0,0,0,0,registers=regs,preserved_registers=(),
            io_read=bus.read,io_write=write,instruction_hook=hook)
        expected=[blue]*8+list(before[base:base+224])+[blue]*8+[0]
        y=regs[10]
        if a.ko_strip and not flag and 145<=y<=151:
            mask=0x87 if y in (145,151) else 0x33
            expected[208:216]=[regs[17] if mask>>bit&1 else regs[16] for bit in range(8)]
        assert [v for _,v in video]==expected
        assert [c for c,_ in video]==plan['video_output_cycles']+[1521]
        assert mem[base+96:base+208]==bytes([blue])*112
        if a.erase_band:
            first=nextbase+erase_start+4;second=first+28+erase_gap
            assert mem[first:first+28]==bytes([blue])*28
            assert mem[second:second+16]==bytes([blue])*16
        else:assert mem[nextbase+48:nextbase+92]==bytes([blue])*44
        rgb=[];at=bank*65536+address
        for code in spi[at:at+21]:rgb.extend(before[(ch<<8)+code] for ch in (1,2,3))
        rgb.append(spi[at+21]^blue);assert mem[dest:dest+64]==bytes(rgb)
        header=spi[65536+command:65536+command+9]
        assert mem[0x3E]==header[0] and mem[0x4A]==header[1]
        assert mem[0x580]==header[2]
        assert bytes((final[6],final[7],final[8]))==header[3:6]
        assert bytes((final[24],final[25],final[23]))==header[6:9]
        assert bus.port&16 and bus.writes==0 and bus.minimum>=17
        for reg in (3,4,5,10,11,12,13,14,15,16,17,*(() if a.ko_strip else (18,))):
            assert final[reg]==regs[reg],(trial,'Drawing ABI',reg)
        assert final[28]+256*final[29]==base+224
        cases+=1
    report=dict(passed=True,component_only=True,runtime_integrated=False,
        actor_drawing_verified=False,campaign_layout_verified=False,cases=cases,
        scanline_clocks=1523,metadata_bytes=9,spi_source_bytes=22,
        output_phase_matches_original=True,additional_sram_bytes=0,
        direct_ko_strip=a.ko_strip,
        field_erase_band=a.erase_band,
        record_format='OP(i), A(i-1), B(i-1)',
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        executable_sha256=hashlib.sha256((OUT/'dual.elf').read_bytes()).hexdigest())
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
