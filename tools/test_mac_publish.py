"""Compare linked Mac descriptor publisher with its original C loop."""
import json,hashlib,random
from pathlib import Path
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];O=R/'default/training-runtime'
program,symbols=load(O/'Playable.elf');flash=(O/'Playable.bin').read_bytes()
scratch=symbols['po_lines']&65535;commands=symbols['po_commands']&65535
blank=int.from_bytes(flash[symbols['po_mac_rows']:symbols['po_mac_rows']+2],'little')
rng=random.Random(192);cases=0;counts=[]
for height in (1,8,32,64,96):
 for top in (-180,0,48,80,81,100,160,189,190,200,231,232,233,280):
  for x in (-24,0,24):
   for hide in (0,1):
    mem=bytearray(rng.randbytes(4096));expected=bytearray(mem)
    for row in range(81,233):
     my=row-top;mp=blank;mx=72
     if 0<=my<height and not(hide and row>=190):
      mp=mem[scratch+my]|mem[scratch+my+height]<<8;mx=mem[scratch+my+2*height]+x
     at=commands+(row-81)*6+3;expected[at:at+3]=bytes((mp&255,mp>>8,(mx+16)&255))
    _,cycles,_,writes,_=run(program,symbols['PO_PublishMac'],mem,top&255,height,scratch,0,registers={25:(top>>8)&255,20:x&255,18:hide},flash=flash)
    # SREG is a hardware flag register, not ordinary preserved RAM.
    expected[0x5f]=mem[0x5f]
    assert mem==expected,(height,top,x,hide)
    counts.append(cycles);cases+=1
report=dict(passed=True,cases=cases,min_cycles=min(counts),max_cycles=max(counts),abi_preserved=True,elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'mac-publish-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
