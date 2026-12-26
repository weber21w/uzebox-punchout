"""Run resident pose decode/publication with the actual AVR SPI library.

All source pixels, relocated descriptors, clipping, dummy rows, and bank
boundaries are checked against native graphics. This is a component test;
it does not certify the full game's handoff, crowd compositor or bout pace.
"""
import hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-pipeline'


class Bus:
    def __init__(self,image):
        self.image=bytearray(image);self.port=0xb5;self.phase=0
        self.address=0;self.opcode=0;self.incoming=0;self.last=None
        self.minimum_read=999;self.minimum_out=999;self.reads=0;self.writes=0
    def read(self,at,cycle):
        assert at==0x4e,hex(at)
        assert self.last is not None and cycle-self.last>=17
        self.minimum_read=min(self.minimum_read,cycle-self.last)
        return self.incoming
    def write(self,at,value,cycle):
        if at==0x22:
            assert (value&~16)==(self.port&~16)
            if value&16:
                assert self.last is None or cycle-self.last>=16
                self.phase=0
            self.port=value;return
        assert at==0x4e,hex(at)
        assert not self.port&16
        if self.last is not None:
            assert cycle-self.last>=16
            self.minimum_out=min(self.minimum_out,cycle-self.last)
        self.last=cycle
        if self.phase==0:
            assert value in (2,3);self.opcode=value;self.phase=1
        elif self.phase==1:assert value<2;self.address=value<<16;self.phase=2
        elif self.phase==2:self.address|=value<<8;self.phase=3
        elif self.phase==3:self.address|=value;self.phase=4
        else:
            assert 0<=self.address<131072
            if self.opcode==3:self.incoming=self.image[self.address];self.reads+=1
            else:self.image[self.address]=value;self.writes+=1
            self.address=(self.address+1)&131071


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'storage.S').write_text('.section .bss\n.global po_storage,po_lines,po_epoch\npo_storage:\n .skip 620\npo_lines:\n .skip 448\npo_epoch:\n .skip 1\n')
    (OUT/'spiram.S').write_bytes((ROOT/'kernel/spiram.s').read_bytes())
    elf=OUT/'pipeline.elf'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-nostdlib','-ffunction-sections',
        '-fdata-sections','-I'+str(ROOT/'kernel'),'-I'+str(ROOT/'default/crowd-playable'),
        '-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=PlayableMode','-DF_CPU=28636360UL',
        '-Wl,--gc-sections,--undefined=PO_TripletDecode,--undefined=PO_TripletPublish,--defsym=po_ring_lookup=0x800c00,-Tdata=0x800b38',
        str(ROOT/'src/TripletPose.c'),str(ROOT/'src/TripletPublish.c'),str(OUT/'spiram.S'),
        str(OUT/'storage.S'),'-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary','-R','.eeprom',str(elf),str(OUT/'pipeline.bin')],check=True)
    flash=(OUT/'pipeline.bin').read_bytes().ljust(65536,b'\0');program,symbols=load(elf)
    scratch=symbols['po_lines']&65535;epoch_at=symbols['po_epoch']&65535
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes();rng=random.Random(469)
    cases=0;verified_rows=0;reports=[];minimum_read=999;minimum_out=999
    for match in range(14):
        original=(ROOT/f'build/128k-triplet-atlas/fight-{match:02}.bin').read_bytes()
        native=resource(cartridge,match);poses,height=struct.unpack_from('<HB',original,32778)
        base=struct.unpack_from('<I',original,32800)[0];blank=struct.unpack_from('<I',original,32792)[0]
        extra=struct.unpack_from('<I',original,32804)[0];tables_at=struct.unpack_from('<I',original,extra+316)[0]
        tables=original[tables_at:tables_at+768];blue=native[48];costs=[]
        for pose in range(poses):
            bus=Bus(original);mem=bytearray(rng.randbytes(4096));mem[epoch_at]=77;mem[0x22]=bus.port
            before=bytearray(mem)
            offset,n=struct.unpack_from('<HH',original,32768+320+pose*4);address=base+offset
            regs={i:v for i,v in zip((22,23,24,25),address.to_bytes(4,'little'))}
            regs.update({20:n&255,21:n>>8,18:height,16:77})
            result=run(program,symbols['PO_TripletDecode'],mem,0,77,scratch,epoch_at,
                registers=regs,flash=flash,io_read=bus.read,io_write=bus.write)
            assert result[0]==1
            decode_cycles=result[1]
            dx=(struct.unpack('bb',native[16:18])[pose%2] if pose%3 else 0)
            back=0xf880;bus.last=None
            regs={24:back&255,25:back>>8,22:80,23:0,20:height,18:dx&255,12:0,10:77}
            regs.update({i:v for i,v in zip((14,15,16,17),blank.to_bytes(4,'little'))})
            result=run(program,symbols['PO_TripletPublish'],mem,0,77,scratch,epoch_at,
                registers=regs,flash=flash,io_read=bus.read,io_write=bus.write)
            assert result[0]==1 and bus.writes==456
            assert bus.image[:65536+back]==original[:65536+back]
            assert bus.image[65536+back+456:]==original[65536+back+456:]
            body=pose_pixels(native,pose)
            for i,y in enumerate(list(range(81,232))+[80]):
                lo,hi,flags=bus.image[65536+back+i*3:65536+back+i*3+3]
                at=lo+(hi<<8)+((flags>>7)<<16);codes=bus.image[at:at+22]
                pixels=bytes(tables[channel*256+code] for code in codes[:21] for channel in range(3))+bytes([codes[21]^blue])
                actual=bytearray([blue])*224;expected=bytearray(actual)
                x=(flags&127)+16;actual[x:x+64]=pixels
                sy=y-80
                if 0<=sy<height:
                    raw=body[sy*32:sy*32+32]
                    pixels=bytes(native[48+v] for b in raw for v in (b>>4,b&15))
                    x=body[height*32+sy]+dx+16;expected[x:x+64]=pixels
                assert len(actual)==len(expected)==224 and actual==expected,(match,pose,y,dx)
                verified_rows+=1
            allowed=set(range(scratch,scratch+3*height))|set(range((symbols['po_ring_lookup']&65535),(symbols['po_ring_lookup']&65535)+64))|set(range((symbols['po_ring_lookup']&65535)+288,(symbols['po_ring_lookup']&65535)+298))|{0x22,0x4e}
            assert all(mem[i]==before[i] for i in range(4096) if i not in allowed)
            assert bus.port&16
            minimum_read=min(minimum_read,bus.minimum_read);minimum_out=min(minimum_out,bus.minimum_out)
            costs.append(decode_cycles+result[1]);cases+=1
        reports.append(dict(match=match,poses=poses,min_cycles=min(costs),max_cycles=max(costs),
            image_sha256=hashlib.sha256(original).hexdigest()))
        print(json.dumps(reports[-1]),flush=True)
    report=dict(passed=True,matches=14,poses=cases,verified_rows=verified_rows,
        actual_spi_library=True,minimum_spi_read_latency=minimum_read,
        minimum_spi_out_latency=minimum_out,exact_native_pixels=True,
        front_frame_preserved=True,guard_writes_verified=True,
        max_decode_and_publish_cycles=max(r['max_cycles'] for r in reports),
        elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
            for name in ('src/TripletPose.c','src/TripletPublish.c','kernel/spiram.s')},
        components=reports,runtime_integrated=False,
        field_469_handoff_verified=False,whole_bout_pacing_verified=False)
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='components'},indent=2))


if __name__=='__main__':main()
