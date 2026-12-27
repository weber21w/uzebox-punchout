"""Check the actual linked inline audio blocks, using their allocated registers.

No duplicate assembly is compiled for this test. Begin/end symbols bound the
blocks in PO_AudioService; instruction operands identify the compiler's chosen
input/output registers. Independent Python references check every ring offset,
nibble order, sample level and every 16-bit sparse-control mask.
"""
from pathlib import Path
import argparse,hashlib,json,random
from pose_avr_test_cpu import load,run

R=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--elf',type=Path,default=R/'default/playable/Playable.elf')
args=ap.parse_args()
elf_path=args.elf.resolve()
O=elf_path.parent
program,symbols=load(elf_path)
def reg(v):return int(v[1:])
def block(begin,end):
    start=symbols[begin];stop=symbols[end]
    return start,stop,[program[p] for p in sorted(program) if start<=p<stop]

start,stop,ops=block('po_pcm_unpack_begin','po_pcm_unpack_end')
sample=reg(next(a[0] for op,a,_,_ in ops if op=='ld'))
oddreg=reg(next(a[0] for op,a,_,_ in ops if op=='sbrs'))
cursorreg=reg(next(a[0] for op,a,_,_ in ops if op=='inc'))
countreg=reg(next(a[0] for op,a,_,_ in ops if op=='dec'))
outputs={26,27,30,31,sample,oddreg,cursorreg,countreg}
preserved=set(range(32))-outputs
pcm=symbols['po_pcm']&65535;source=0x600;rng=random.Random(0xa203)
cases=[]
for count in range(1,31):
    for cursor in range(76):
        for odd in (0,1):cases.append((rng.randbytes(17),count,odd,cursor))
for value in range(256):
    for odd in (0,1):cases.append((bytes([value])*17,30,odd,75))
cycles=0
for data,count,odd,cursor in cases:
    mem=bytearray([0xa5])*65536;mem[source:source+17]=data
    old=rng.randbytes(76);mem[pcm:pcm+76]=old;expected=bytearray(old);next_cursor=cursor
    for i in range(count):
        at=i+odd;v=data[at//2];v=(v&15) if at&1 else (v>>4)
        expected[next_cursor]=((v<<2)-32)&255;next_cursor=(next_cursor+1)%76
    registers={26:(pcm+cursor)&255,27:(pcm+cursor)>>8,30:source&255,31:source>>8,sample:0,oddreg:odd,cursorreg:cursor,countreg:count};out={}
    ret,ticks,steps,writes,reads=run(program,start,mem,0,0,0,0,registers=registers,stop_pc=stop,preserved_registers=preserved,registers_out=out)
    assert out[cursorreg]==next_cursor and mem[pcm:pcm+76]==expected,('PCM',count,odd,cursor)
    assert all(pcm<=a<pcm+76 for a in writes) and len(writes)==count
    assert all(source<=a<source+17 for a in reads)
    assert mem[pcm-1]==mem[pcm+76]==0xa5 and mem[source:source+17]==data
    cycles+=ticks

start,stop,ops=block('po_audio_update_begin','po_audio_update_end')
countreg=reg(next(a[0] for op,a,_,_ in ops if op=='ldi'))
maskhi=reg(next(a[0] for op,a,_,_ in ops if op=='lsr'));masklo=reg(next(a[0] for op,a,_,_ in ops if op=='ror'))
outputs={0,26,27,30,31,countreg,maskhi,masklo};preserved=set(range(32))-outputs
dest=0x700;music_cycles=0
for mask in range(65536):
    mem=bytearray([0xa5])*65536;data=bytes((mask*7+i*37)&255 for i in range(17));mem[source:source+17]=data
    old=bytes((mask+i*19)&255 for i in range(14));mem[dest:dest+14]=old;expected=bytearray(old);consumed=0
    for i in range(14):
        if mask&(1<<i):expected[i]=data[3+consumed];consumed+=1
    registers={26:dest&255,27:dest>>8,30:(source+3)&255,31:(source+3)>>8,masklo:mask&255,maskhi:mask>>8};out={}
    ret,ticks,steps,writes,reads=run(program,start,mem,0,0,0,0,registers=registers,stop_pc=stop,preserved_registers=preserved,registers_out=out)
    assert mem[dest:dest+14]==expected and out[30]+256*out[31]==source+3+consumed,('music',mask)
    assert all(dest<=a<dest+14 for a in writes) and len(writes)==consumed
    assert all(source+3<=a<source+17 for a in reads) and len(reads)==consumed
    assert mem[dest-1]==mem[dest+14]==0xa5 and mem[source:source+17]==data
    music_cycles+=ticks

publish_cases=0
if 'po_controls_publish_begin' in symbols and 'po_controls_publish_end' in symbols:
    pstart,pstop,pops=block('po_controls_publish_begin','po_controls_publish_end')
    # Verify po_controls_publish copies all 14 control bytes: p1[0..3], p2[0..3], tri[0..2], noise[0], mode, noise[2]
    movws=[reg(a[1]) for op,a,_,_ in pops if op=='movw']
    assert len(movws)==3,movws
    p2_lo,tri_lo,noise_lo=movws
    # Mode register is the st X+,rN that is NOT r0
    mode_reg=next(reg(a[1]) for op,a,_,_ in pops if op=='st' and a[1]!='r0')
    out_addr=0x780;p1_addr=0x640;p2_addr=0x650;tri_addr=0x660;noise_addr=0x670
    for mode_val in (0,1,128):
        mem=bytearray([0xa5])*65536
        p1_b=bytes((0x10+i) for i in range(4))
        p2_b=bytes((0x20+i) for i in range(4))
        tri_b=bytes((0x30+i) for i in range(3))
        noise_b=bytes((0x40,0x00,0x42))
        mem[p1_addr:p1_addr+4]=p1_b;mem[p2_addr:p2_addr+4]=p2_b
        mem[tri_addr:tri_addr+3]=tri_b;mem[noise_addr:noise_addr+3]=noise_b
        regs={26:out_addr&255,27:out_addr>>8,30:p1_addr&255,31:p1_addr>>8,
              p2_lo:p2_addr&255,p2_lo+1:p2_addr>>8,
              tri_lo:tri_addr&255,tri_lo+1:tri_addr>>8,
              noise_lo:noise_addr&255,noise_lo+1:noise_addr>>8,
              mode_reg:mode_val}
        run(program,pstart,mem,0,0,0,0,registers=regs,stop_pc=pstop)
        exp=p1_b+p2_b+tri_b+bytes((noise_b[0],mode_val,noise_b[2]))
        assert mem[out_addr:out_addr+14]==exp,('publish',mode_val,list(mem[out_addr:out_addr+14]),list(exp))
        assert mem[out_addr-1]==mem[out_addr+14]==0xa5
        publish_cases+=1

report=dict(passed=True,pcm_cases=len(cases),music_masks=65536,publish_cases=publish_cases,pcm_ring_offsets=76,pcm_counts=[1,30],packed_byte_values=256,nibble_orders=2,pcm_block_cycles=cycles,music_block_cycles=music_cycles,registers_preserved=True,pcm_cursor_preserved_outside_written_region=True,linked_elf_sha256=hashlib.sha256(elf_path.read_bytes()).hexdigest(),cycle_scope='Linked inline blocks only; excludes C pointer setup and surrounding SPI/audio service code. No whole-frame speedup percentage claimed.')
(O/'audio-assembly-validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
