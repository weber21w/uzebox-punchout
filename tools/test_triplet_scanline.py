"""Assemble and execute the resident triplet scanline, including SPI timing.

This isolated proof does not replace an emulator bout or handoff regression.
It uses the existing 77-clock Mac entries and unchanged video OUT deadlines.
"""
import hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import tool
from generate_triplet_pixels import resident_generate
from generate_packed_pixels import generate as native_generate
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build/triplet-scanline'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    ops,schedule=resident_generate()
    assert schedule['complete'] and schedule['total_cycles']==1523
    assert schedule['source_bytes']==22 and schedule['metadata_bytes']==6
    assert schedule['stored_pixels']==64
    assert schedule['video_output_cycles']==native_generate(75)[1]['video_output_cycles']
    body='\n'.join(' '+op.replace('SPDR','_SFR_IO_ADDR(SPDR)')
        .replace('PORTA','_SFR_IO_ADDR(PORTA)')
        .replace('GPIOR0','_SFR_IO_ADDR(GPIOR0)')
        .replace('GPIOR1','_SFR_IO_ADDR(GPIOR1)')
        .replace('GPIOR2','_SFR_IO_ADDR(GPIOR2)')
        .replace('VIDEO','0x08') for _,op,_ in ops)
    source='#include <avr/io.h>\n#define META 0x580\n.text\n.global triplet_body\ntriplet_body:\n'+body+'\n clr r1\n.global triplet_end\ntriplet_end:\n ret\n'
    (OUT/'scanline.S').write_text(source)
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-Wl,--section-start=.text=0',
        '-o',str(OUT/'scanline.elf'),str(OUT/'scanline.S')],check=True)
    program,symbols=load(OUT/'scanline.elf')
    rng=random.Random(0x128469);trials=256;minimum_latency=999;code_coverage=set()
    for trial in range(trials):
        mem=bytearray(rng.randbytes(4096));tables=rng.randbytes(768)
        mem[0x100:0x400]=tables
        source_row=bytes((trial+i*37)&255 for i in range(21))+bytes([rng.randrange(256)])
        code_coverage.update(source_row[:-1]);metadata=rng.randbytes(6)
        bank=trial&1;address=0x9000+trial*32;command=0xf000+trial*3
        spi=bytearray(131072);spi[bank*65536+address:bank*65536+address+22]=source_row
        spi[65536+command:65536+command+3]=metadata[:3]
        spi[65536+command+512:65536+command+515]=metadata[3:]
        old=rng.randbytes(224);blue=trial
        mem[0x800:0x8e0]=old;mem[0x8e0+48:0x8e0+52]=bytes([blue])*4
        expected=bytearray(mem);expected[0x800+96:0x800+208]=bytes([blue])*112
        expected[0x8e0+52:0x8e0+96]=bytes([blue])*44
        origin=32+trial%105
        pixels=bytes(tables[channel*256+code] for code in source_row[:-1] for channel in range(3))+bytes([source_row[-1]^blue])
        expected[0x8e0+origin:0x8e0+origin+64]=pixels
        mem[0x22]=0xa5;port=0xa5;phase=1;pointer=0;last_out=None;incoming=0
        transfers=[];video=[];starts=[];finishes=[]
        def read(at,cycle):
            nonlocal minimum_latency
            if at==0x4e:
                assert last_out is not None
                latency=cycle-last_out;minimum_latency=min(minimum_latency,latency)
                assert latency>=17,(trial,cycle,last_out)
                return incoming
            return mem[at]
        def write(at,value,cycle):
            nonlocal phase,pointer,last_out,incoming,port
            if at==0x28:video.append((cycle,value))
            if at==0x22:
                assert (value&~16)==(port&~16)
                if (value^port)&16:
                    if value&16:
                        assert last_out is None or cycle-last_out>=16
                        finishes.append(cycle);phase=0
                    else:starts.append(cycle)
                port=value
            if at!=0x4e:return
            assert not port&16
            assert last_out is None or cycle-last_out>=16
            transfers.append((phase,value,cycle));last_out=cycle
            if phase==0:assert value==3;phase=1
            elif phase==1:assert value<2;pointer=value<<16;phase=2
            elif phase==2:pointer|=value<<8;phase=3
            elif phase==3:pointer|=value;phase=4
            else:incoming=spi[pointer];pointer=(pointer+1)&131071
        regs={3:0,11:blue,18:255,23:bank,24:address&255,25:address>>8,
            14:command&255,15:command>>8,26:(0x8e0+origin)&255,27:(0x8e0+origin)>>8,
            28:0,29:8,30:0x14,31:9}
        preserved=(3,4,5,6,7,8,10,11,12,13,14,15,16,17)
        _,cycles,_,writes,reads=run(program,symbols['triplet_body'],mem,0,0,0,0,
            registers=regs,stop_pc=symbols['triplet_end'],preserved_registers=preserved,
            io_read=read,io_write=write)
        assert cycles==1524,cycles  # Includes the test-only CLR r1.
        assert [t for t,_ in video]==schedule['video_output_cycles']+[1521]
        assert bytes(v for _,v in video)==bytes([blue])*8+old+bytes([blue])*8+b'\0'
        assert mem[0x800:0x9c0]==expected[0x800:0x9c0]
        assert mem[0x3e]==metadata[0] and mem[0x4a:0x4c]==bytes((metadata[1],metadata[5]))
        assert mem[0x580:0x583]==metadata[2:5]
        allowed=set(range(0x800,0x9c0))|{0x22,0x28,0x4e,0x3e,0x4a,0x4b,0x580,0x581,0x582}
        assert set(writes)<=allowed,(set(writes)-allowed)
        assert mem[0x100:0x400]==tables and port==0xb5
        assert len(starts)==2 and len(finishes)==3 and len(transfers)==39
    assert len(code_coverage)==256
    report=dict(passed=True,trials=trials,triplet_codes=len(code_coverage),
        body_cycles=1523,original_body_plus_black_and_cs_cycles=1523,
        mac_entry_cycles=77,mac_slot_with_icall_cycles=80,
        active_video_pixels=240,black_output_cycle=1521,
        minimum_spi_read_latency=minimum_latency,source_bytes=22,metadata_bytes=6,
        metadata_transactions=2,mac_command_offset=512,
        exact_pixels=True,exact_buffer_clearing=True,preserved_abi=True,
        guard_writes_verified=True,runtime_integrated=False,
        whole_bout_pacing_verified=False,
        assembly_sha256=hashlib.sha256(source.encode()).hexdigest())
    report['generator_sha256']=hashlib.sha256((ROOT/'tools/generate_triplet_pixels.py').read_bytes()).hexdigest()
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
