"""Check linked SPI command publication against native row clipping rules."""
import hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-publish'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'storage.S').write_text('.section .bss\n.global po_storage,po_lines,po_epoch\npo_storage:\n .skip 620\npo_lines:\n .skip 448\npo_epoch:\n .skip 1\n.text\n.global SpiRamWriteFrom\nSpiRamWriteFrom:\n ret\n')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-nostdlib','-ffunction-sections',
        '-fdata-sections','-I'+str(ROOT/'kernel'),'-I'+str(ROOT/'default/crowd-playable'),
        '-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=PlayableMode','-DF_CPU=28636360UL',
        '-Wl,--gc-sections,--undefined=PO_TripletPublish,--defsym=po_ring_lookup=0x800c00,-Tdata=0x800b38',
        str(ROOT/'src/TripletPublish.c'),str(OUT/'storage.S'),'-o',str(OUT/'publish.elf')],check=True)
    program,symbols=load(OUT/'publish.elf');scratch=symbols['po_lines']&65535
    storage=symbols['po_storage']&65535;workspace=symbols['po_ring_lookup']&65535;epoch_at=symbols['po_epoch']&65535
    rng=random.Random(128469);cases=0;cycles=[];transfers=[];faults=0
    def exercise(top,height,x,mode,*,irq_write=None):
        mem=bytearray(rng.randbytes(4096));mem[epoch_at]=77
        rows=[(rng.randrange(256),rng.randrange(256),rng.randrange(40,100)|((i&1)*128)) for i in range(height)]
        if mode&1:rows=[(a,b,c&127) for a,b,c in rows]
        mem[scratch:scratch+height*3]=bytes(v for row in rows for v in row)
        before=bytearray(mem);spi=bytearray([165])*131072;expected=bytearray(spi)
        blank=0x1a234 if not mode else 0x7345
        base=0xf880+(512 if mode else 0);written=0;calls=0
        blankrow=(blank&255,blank>>8&255,88 if mode else 64|(blank>>16)*128)
        for i,row in enumerate(list(range(81,232))+[80] if not mode else range(81,233)):
            y=row-top;values=blankrow
            if 0<=y<height and not(mode&2 and row>=190):
                a,b,origin=rows[y]
                values=(a,b,(origin+x)&255 if mode else (origin&128)|((origin&127)+x))
            expected[65536+base+i*3:65536+base+i*3+3]=bytes(values)
        def spi_write(r,m):
            nonlocal written,calls
            assert r[24]==1
            at=r[22]|r[23]<<8;source=r[20]|r[21]<<8;n=r[18]|r[19]<<8
            assert base<=at<at+n<=base+456 and n>0
            spi[65536+at:65536+at+n]=m[source:source+n];written+=n;calls+=1
            if calls==irq_write:m[epoch_at]=78;m[scratch:scratch+448]=bytes([40])*448
        registers={24:base&255,25:base>>8,22:top&255,23:(top>>8)&255,20:height,18:x&255,12:mode,10:77}
        registers.update({i:v for i,v in zip((14,15,16,17),blank.to_bytes(4,'little'))})
        result=run(program,symbols['PO_TripletPublish'],mem,0,77,scratch,epoch_at,
            registers=registers,call_hooks={symbols['SpiRamWriteFrom']:spi_write})
        allowed=set(range(workspace,workspace+63))|set(range(workspace+288,workspace+291))|{epoch_at}
        allowed.update(range(scratch,scratch+height*3))
        if irq_write:allowed.update(range(scratch,scratch+448))
        assert all(mem[i]==before[i] for i in range(4096) if i not in allowed)
        if irq_write:assert not result[0]
        else:
            assert result[0]==1 and spi==expected,(top,height,x,mode)
            assert written==456 and calls<=11,(written,calls,top,height,mode)
        return result[1],calls
    for height in (1,8,32,64,96,130,140,146,149):
        for top in (-240,-60,0,48,79,80,81,82,100,136,189,190,200,223,231,232,233,400):
            for x in (-28,0,28):
                for mode in (0,1,3):
                    cost,calls=exercise(top,height,x,mode)
                    cases+=1;cycles.append(cost);transfers.append(calls)
    for mode in (0,1,3):
        _,calls=exercise(48,140,0,mode)
        for i in range(1,calls+1):exercise(48,140,0,mode,irq_write=i);faults+=1
    report=dict(passed=True,cases=cases,interrupt_cases=faults,bytes_per_component=456,
        max_transactions=max(transfers),min_cpu_cycles=min(cycles),max_cpu_cycles=max(cycles),
        spi_helper_cycles_included=False,maximum_wire_byte_clocks=456*16,
        opponent_seed_row=80,opponent_rows=[81,231],mac_rows=[81,232],
        mac_hide_from_row=190,front_frame_preserved=True,write_guards_verified=True,
        avr_abi_preserved=True,new_static_sram_bytes=0,
        publish_text_bytes=sum(value[2] for value in program.values()),
        runtime_integrated=False,whole_bout_pacing_verified=False,
        source_sha256=hashlib.sha256((ROOT/'src/TripletPublish.c').read_bytes()).hexdigest())
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
