"""Execute the linked HUD packer; check edges, glyph bits, guards and ABI."""
from pathlib import Path
import hashlib,json,os,random,subprocess
from avr_tools import tool
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/playable'))
program,symbols=load(O/'Playable.elf');flash=(O/'Playable.bin').read_bytes()
codes=flash[symbols['po_ring_codes']:symbols['po_ring_codes']+108]
inverse=flash[symbols['po_ring_inverse']:symbols['po_ring_inverse']+125]
assert len(codes)==108 and max(codes)<125
offset=symbols.get('po_ring_code_offset',0)
assert offset in (0,64)
target=O/'hud-glyph-c-reference.elf'
defs=','.join('--defsym='+n+'='+hex(symbols[n]) for n in ('po_ring_codes','po_ring_inverse'))
subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-ffreestanding','-fno-inline-small-functions','-fomit-frame-pointer','-nostartfiles','-Wl,'+defs+',-e,PO_RingGlyphBaseline',str(R/'tools/hud_glyph_c_reference.c'),'-o',str(target)],check=True)
baseline,bs=load(target)
wrapped=None;wrapped_cycles=[]
if offset:
    target=O/'hud-offset-c-reference.elf'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-ffreestanding',
        '-fomit-frame-pointer','-nostartfiles','-DPO_RingGlyph=PO_RingGlyphLegacy',
        '-Wl,'+defs+',-e,PO_RingGlyphWrapped',str(R/'tools/hud_offset_c_reference.c'),
        '-x','assembler-with-cpp',str(R/'src/PlayableHud.s'),'-o',str(target)],check=True)
    wrapped,ws=load(target)
layout_cycles=[]
for x in range(256):
    mem=bytearray([0xa5])*65536;out={}
    ret,cycles,_,writes,reads=run(program,symbols['PO_RingLayout'],mem,x,0,0,0,registers_out=out)
    assert ret==x//3 and out[25]==x%3 and not writes and not reads,('layout',x)
    layout_cycles.append(cycles)
rng=random.Random(0x2a03);ptr=0x700;cases=0;asm_cycles=[];c_cycles=[]
def check(glyph,shift,left,right,compare=False):
    global cases
    count=(shift+10)//3
    initial=bytearray([0xa5])*65536
    initial[ptr:ptr+4]=bytes([left+offset,offset,offset,right+offset] if count==4 else [left+offset,offset,right+offset,0x71])
    # Independent base-five digit splice, including both unchanged edges.
    unpack=lambda code:[codes[code-offset]//25,codes[code-offset]//5%5,codes[code-offset]%5]
    pixels=sum((unpack(v) for v in initial[ptr:ptr+count]),[])
    pixels[shift:shift+8]=[(glyph>>(14-2*i))&3 for i in range(8)]
    expected=bytearray(initial)
    # Unrepresentable synthetic triplets use the table's 255 sentinel; the
    # original uint8_t conversion wraps that value just like AVR stores.
    expected[ptr:ptr+count]=bytes((offset+inverse[pixels[i]*25+pixels[i+1]*5+pixels[i+2]])&255 for i in range(0,len(pixels),3))
    registers={24:ptr&255,25:ptr>>8,22:glyph&255,23:glyph>>8,20:shift}
    mem=bytearray(initial)
    _,cycles,_,writes,reads=run(program,symbols['PO_RingGlyph'],mem,0,0,0,0,registers=registers,flash=flash)
    assert mem==expected,('pixels',glyph,shift,left,right)
    assert all(ptr<=a<ptr+count for a in writes+reads),('guards',glyph,shift)
    asm_cycles.append(cycles);cases+=1
    if compare:
        mem=bytearray(initial)
        for i in range(count):mem[ptr+i]-=offset
        _,c,_,_,_=run(baseline,bs['PO_RingGlyphBaseline'],mem,0,0,0,0,registers=registers,flash=flash)
        for i in range(count):mem[ptr+i]=(mem[ptr+i]+offset)&255
        assert mem==expected,('C reference',glyph,shift)
        c_cycles.append((cycles,c))
        if wrapped is not None:
            mem=bytearray(initial)
            _,cost,_,_,_=run(wrapped,ws['PO_RingGlyphWrapped'],mem,0,0,0,0,registers=registers,flash=flash)
            assert mem==expected,('Former offset wrapper',glyph,shift)
            assert cost>cycles,(cost,cycles)
            wrapped_cycles.append((cycles,cost))
for shift in range(3):
    for v in range(256):
        for fixed in (0,85,170,255):
            check(v*256+fixed,shift,rng.randrange(108),rng.randrange(108),v%32==0)
            check(fixed*256+v,shift,rng.randrange(108),rng.randrange(108))
    for left in range(108):
        for right in range(108):check(rng.randrange(65536),shift,left,right)
read_cases=0
if offset:
    epoch=symbols['po_epoch']&65535
    for size in (2,3,4):
        for address in (0,255,256,65534):
            for retries in (0,1,3):
                mem=bytearray(rng.randbytes(4096));mem[epoch]=254
                expected=mem[:];payload=bytes((address+i*37)&255 for i in range(size))
                expected[ptr:ptr+size]=payload;expected[epoch]=(254+retries)&255
                calls=[]
                def read_into(regs,ram):
                    args=(regs[24],regs[22]+256*regs[23],regs[20]+256*regs[21],regs[18]+256*regs[19])
                    assert args==(1,address,ptr,size),args
                    calls.append(args)
                    if len(calls)<=retries:
                        ram[ptr:ptr+size]=bytes([0xa5])*size
                        ram[epoch]=(ram[epoch]+1)&255
                    else:ram[ptr:ptr+size]=payload
                    # The local kernel preserves r0, Z and r20..r23.
                    regs[18]=regs[19]=0;regs[24]=0x57;regs[25]=0xff
                    regs[26]=(ptr+size)&255;regs[27]=(ptr+size)>>8
                run(program,symbols['CrowdRead'],mem,0,0,0,epoch,
                    registers={24:1,22:address&255,23:address>>8,20:ptr&255,21:ptr>>8,18:size,19:0},
                    call_hooks={symbols['SpiRamReadInto']:read_into})
                assert mem==expected and len(calls)==retries+1,(size,address,retries)
                read_cases+=1
report=dict(passed=True,linked_elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
    cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest(),
    ring_code_offset=offset,cases=cases,layout_cases=256,layout_cycles=[min(layout_cycles),max(layout_cycles)],
    all_packed_byte_values=True,all_boundary_code_pairs=True,shifts=[0,1,2],memory_guards=True,abi_preserved=True,
    asm_cycle_range=[min(asm_cycles),max(asm_cycles)],compared_c_cases=len(c_cycles),
    compared_asm_cycles=sum(a for a,c in c_cycles),compared_c_cycles=sum(c for a,c in c_cycles))
if wrapped_cycles:
    report.update(compared_offset_cases=len(wrapped_cycles),
        offset_asm_cycles=sum(a for a,c in wrapped_cycles),
        former_offset_cycles=sum(c for a,c in wrapped_cycles),
        standalone_wrapper_cycles_saved=[min(c-a for a,c in wrapped_cycles),max(c-a for a,c in wrapped_cycles)],
        cycle_scope='Standalone glyph call versus former conversion wrapper; not a whole-frame timing measurement.',
        small_spi_retry_cases=read_cases,
        legacy_zero_offset_assembly_checked=True)
(O/'hud-assembly-validation.json').write_text(json.dumps(report,indent=2));print(report)
