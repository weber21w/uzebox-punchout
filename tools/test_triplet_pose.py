"""Execute the linked AVR resident-pose decoder for every all-roster pose.

The SPI function is hooked at its existing ABI. Interrupt injections clear
the shared output exactly as the raster does; no runnable UZE is published.
"""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from build_crowd_assets import descriptors

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-pose'


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=ROOT/'src/TripletPose.c')
    parser.add_argument('--out',type=Path,default=OUT)
    args=parser.parse_args();OUT=args.out.resolve();source=args.source.resolve()
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'storage.S').write_text('.section .bss\n.global po_storage,po_lines,po_epoch\npo_storage:\n .skip 620\npo_lines:\n .skip 448\npo_epoch:\n .skip 1\n.text\n.global SpiRamReadInto\nSpiRamReadInto:\n ret\n')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-nostdlib','-ffunction-sections',
        '-fdata-sections','-I'+str(ROOT/'kernel'),'-I'+str(ROOT/'default/crowd-playable'),
        '-DVIDEO_MODE=0','-DVIDEO_MODE_PATH=PlayableMode','-DF_CPU=28636360UL',
        '-Wl,--gc-sections,--undefined=PO_TripletDecode,--defsym=po_ring_lookup=0x800c00,-Tdata=0x800b38',
        str(source),str(OUT/'storage.S'),'-o',str(OUT/'pose.elf')],check=True)
    program,symbols=load(OUT/'pose.elf');scratch=symbols['po_lines']&65535
    storage=symbols['po_storage']&65535;workspace=symbols['po_ring_lookup']&65535;epoch_at=symbols['po_epoch']&65535
    rng=random.Random(469);cases=0;cycles=[];steps=[];row_count=0;retry_cases=0;pose_case=None
    def exercise(image,address,n,height,*,inject=None,irq_read=None):
        mem=bytearray(rng.randbytes(4096));mem[epoch_at]=77;before=bytearray(mem);reads=0
        def spi_read(r,m):
            nonlocal reads
            at=(r[24]<<16)|(r[22]|r[23]<<8);to=r[20]|r[21]<<8;size=r[18]|r[19]<<8
            assert address<=at<at+size<=address+n and size<=64
            assert to==workspace
            reads+=1;m[to:to+size]=image[at:at+size]
            if reads==irq_read:m[epoch_at]=78;m[scratch:scratch+448]=bytes([40])*448
        registers={i:v for i,v in zip((22,23,24,25),address.to_bytes(4,'little'))}
        registers.update({20:n&255,21:n>>8,18:height,16:77})
        result=run(program,symbols['PO_TripletDecode'],mem,0,77,scratch,epoch_at,
            registers=registers,inject=inject,call_hooks={symbols['SpiRamReadInto']:spi_read})
        allowed=set(range(scratch,scratch+3*height))|set(range(workspace,workspace+64))|set(range(workspace+288,workspace+298))|{epoch_at}
        if inject is not None or irq_read is not None:allowed.update(range(scratch,scratch+448))
        assert all(mem[i]==before[i] for i in range(4096) if i not in allowed)
        if inject is None and irq_read is None:
            expected=descriptors(image[address:address+n],height)
            expected=bytes(value for row in expected for value in row)
            assert result[0]==1 and mem[scratch:scratch+3*height]==expected
            assert reads==(n+63)//64
        else:assert result[0]==0,(inject,irq_read,result[0])
        return result
    for match in range(14):
        image=(ROOT/f'build/128k-triplet-atlas/fight-{match:02}.bin').read_bytes()
        poses,height=struct.unpack_from('<HB',image,32768+10);base=struct.unpack_from('<I',image,32768+32)[0]
        for pose in range(poses):
            offset,n=struct.unpack_from('<HH',image,32768+320+pose*4)
            result=exercise(image,base+offset,n,height)
            cases+=1;cycles.append(result[1]);steps.append(result[2]);row_count+=height
            if match==11 and (pose_case is None or n>pose_case[2]):pose_case=(image,base+offset,n,height,result[2])
    image,address,n,height,total_steps=pose_case
    for read in range(1,(n+63)//64+1):
        exercise(image,address,n,height,irq_read=read);retry_cases+=1
    # The caller also checks epoch after publication. Here inject through the
    # decoder's working loops, before its final comparison/return sequence.
    for step in range(50,total_steps-50,max(1,total_steps//80)):
        exercise(image,address,n,height,inject=step);retry_cases+=1
    text_bytes=sum(value[2] for value in program.values())
    report=dict(passed=True,poses=cases,rows=row_count,matches=14,
        min_cycles=min(cycles),max_cycles=max(cycles),interrupt_cases=retry_cases,
        output_bytes=448,input_cache_bytes=64,reader_state_bytes=10,
        new_static_sram_bytes=0,decode_text_bytes=text_bytes,
        pixels_and_planes_exact=True,avr_abi_preserved=True,write_guards_verified=True,
        runtime_integrated=False,whole_bout_pacing_verified=False,
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),source_path=str(source))
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
