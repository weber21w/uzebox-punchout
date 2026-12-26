"""Execute linked AVR crowd kernels, including invalid keys and nibble edges."""
from pathlib import Path
import json,random,sys,hashlib
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1]
O=R/('default/crowd-runtime-prepared-prototype' if '--prepared-rows' in sys.argv else 'default/crowd-runtime-full-prototype' if '--full-raster' in sys.argv else 'default/crowd-runtime-prototype')
program,symbols=load(O/'Crowd.elf');payload=(O/'payload.bin').read_bytes()
palette=symbols['prototype_palette']&65535
mem=bytearray(65536);mem[palette:palette+768]=payload[0x9000:0x9300]
lookup_cycles=[]
for key in [*range(4096),4096,65535]:
    expected=payload[0x8000+key] if key<4096 else 255
    ret,cycles,steps,writes,reads=run(program,symbols['CrowdLookup'],mem,key&255,0,0,0,registers={25:key>>8})
    assert ret==expected,(key,ret,expected)
    assert not writes and all(palette<=a<palette+768 for a in reads)
    lookup_cycles.append(cycles)
rng=random.Random(0x2a03);blend_cycles=[];cases=0
for count in (0,1,2,3,5,19,32,48):
    for odd in (0,1):
        for kind in range(8):
            src=0x700+kind;dst=0x900+kind
            mem=bytearray([0xa5])*65536
            data=bytes(rng.randrange(256) for _ in range(count)) if kind>=4 else bytes([0,255,15,240][kind] for _ in range(count))
            mem[src:src+count]=data
            mem[dst:dst+count+odd]=bytes(rng.randrange(256) for _ in range(count+odd))
            expected=bytearray(mem)
            for i in range(count*2):
                v=(data[i//2]>>(0 if i&1 else 4))&15
                if not v:continue
                at=dst+(i+odd)//2;shift=0 if (i+odd)&1 else 4
                expected[at]=(expected[at]&~(15<<shift))|(v<<shift)
            _,cycles,steps,writes,reads=run(program,symbols['CrowdBlend'],mem,dst&255,0,0,0,
                registers={25:dst>>8,22:src&255,23:src>>8,20:count,18:odd})
            assert mem==expected,(count,odd,kind)
            assert all(dst<=a<dst+count+odd for a in writes)
            assert all(src<=a<src+count or dst<=a<dst+count+odd for a in reads)
            if not count:assert not reads and not writes
            cases+=1;blend_cycles.append(dict(bytes=count,odd=odd,kind=kind,cycles=cycles))
report=dict(passed=True,linked_elf_sha256=hashlib.sha256((O/'Crowd.elf').read_bytes()).hexdigest(),
    lookup_keys_checked=len(lookup_cycles),lookup_max_cycles=max(lookup_cycles),
    blend_cases=cases,source_and_destination_guards=True,transparent_pixels_preserved=True,
    callee_saved_registers_preserved=True,blend_cycles=blend_cycles)
(O/'kernel-validation.json').write_text(json.dumps(report,indent=2))
print(dict(passed=True,lookup_keys=len(lookup_cycles),lookup_max_cycles=max(lookup_cycles),blend_cases=cases))
