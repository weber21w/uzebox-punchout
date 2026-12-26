"""Check linked crowd-row expansion and every native pose's alpha geometry."""
import hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels
from build_crowd_assets import descriptors
from triplet_crowd_codec import indexed_lut,inverse_lut,expand

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-crowd-row'


def main():
    OUT.mkdir(parents=True,exist_ok=True);elf=OUT/'row.elf'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-x','assembler-with-cpp',
        str(ROOT/'src/TripletCrowdRow.s'),'-o',str(elf)],check=True)
    program,symbols=load(elf);rng=random.Random(128469);times=set();cases=0
    def execute(source,lut,last,table=0xda5,src=0xf25,dst=0xd00):
        mem=bytearray(rng.randbytes(4096));mem[table:table+384]=lut;mem[src:src+22]=source;before=bytes(mem)
        registers={24:src&255,25:src>>8,22:dst&255,23:dst>>8,20:table&255,21:table>>8,18:last}
        _,cycles,_,writes,reads=run(program,symbols['PO_TripletCrowdRow'],mem,0,0,0,0,registers=registers)
        assert writes==list(range(dst,dst+32))
        assert mem[dst:dst+32]==expand(source,lut,last)
        assert mem[:dst]==before[:dst] and mem[dst+32:]==before[dst+32:]
        assert set(reads)<=set(range(table,table+384))|set(range(src,src+21))
        times.add(cycles)
    for i in range(768):
        source=bytes((i+j*37)&255 for j in range(22));lut=rng.randbytes(384)
        if i%3==0:execute(source,lut,i&15,table=0x500,src=0x800,dst=0xa00)
        elif i%3==1:execute(source,lut,i&15,table=0x5a5,src=0x800,dst=0xa00)
        else:execute(source,lut,i&15)
        cases+=1
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes();rows_checked=0;reports=[];executed=set()
    for match in range(14):
        fight=resource(cartridge,match);image=(ROOT/f'build/128k-triplet-atlas/fight-{match:02}.bin').read_bytes()
        count,height=struct.unpack_from('<HB',fight,10);extra=struct.unpack_from('<I',image,32768+36)[0]
        at=struct.unpack_from('<I',image,extra+316)[0];lut,valid=indexed_lut(fight,image[at:at+768])
        indexed_at=struct.unpack_from('<I',image,extra+325)[0]
        assert indexed_at==130688 and image[indexed_at:indexed_at+384]==lut
        inverse,shift=inverse_lut(fight)
        assert image[extra+329:extra+393]==inverse and image[extra+393]==shift
        (OUT/f'indexed-{match:02}.bin').write_bytes(lut)
        base=struct.unpack_from('<I',image,32768+32)[0];used=set()
        for pose in range(count):
            native=pose_pixels(fight,pose);offset,n=struct.unpack_from('<HH',image,32768+320+pose*4)
            commands=descriptors(image[base+offset:base+offset+n],height)
            for y,(lo,hi,flags) in enumerate(commands):
                address=lo+(hi<<8)+((flags>>7)<<16);source=image[address:address+22]
                assert all(valid[code] for code in source[:21]);used.update(source[:21])
                last=inverse[((source[-1]^fight[48])>>shift)&63]
                assert last==fight[48:54].index(source[-1]^fight[48])
                packed=expand(source,lut,last)
                values=[v for b in packed for v in (b>>4,b&15)]
                old=[v for b in native[y*32:y*32+32] for v in (b>>4,b&15)]
                old_x=native[height*32+y];new_x=flags&127
                for dx in (0,*struct.unpack('bb',fight[16:18])):
                    expected=bytearray((i*7)%16 for i in range(240));actual=bytearray(expected)
                    for i,value in enumerate(old):
                        if value:expected[old_x+24+dx+i]=value
                    for i,value in enumerate(values):
                        if value:actual[new_x+24+dx+i]=value
                    assert actual==expected,(match,pose,y,dx)
                key=(match,source,last)
                if key not in executed:execute(source,lut,last);executed.add(key);cases+=1
                rows_checked+=1
        reports.append(dict(match=match,poses=count,rows=count*height,used_codes=len(used),
            lut_bytes=384,image_sha256=hashlib.sha256(image).hexdigest()))
        print(json.dumps(reports[-1]),flush=True)
    assert len(times)==1,times
    report=dict(passed=True,matches=14,pose_rows=rows_checked,avr_cases=cases,cycles=next(iter(times)),
        text_bytes=sum(row[2] for row in program.values()),lut_bytes=384,
        alpha_and_native_indices_exact=True,sram_write_guards=True,avr_abi_preserved=True,
        atlas_integrated=True,live_crowd_integrated=False,whole_bout_pacing_verified=False,
        source_sha256=hashlib.sha256((ROOT/'src/TripletCrowdRow.s').read_bytes()).hexdigest(),
        elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),components=reports)
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='components'},indent=2))


if __name__=='__main__':main()
