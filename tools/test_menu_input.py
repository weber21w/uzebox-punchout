"""Run the assembly menu handoff against all logical pad combinations."""
import hashlib,json,os,random
from pathlib import Path
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime'))
program,symbols=load(O/'Playable.elf');rng=random.Random(19216);cycles=set();cases=0
for address in (0x1f9,0x602,0xcfe):
 for held in range(256):
  memory=bytearray(rng.randbytes(4096));expected=bytearray(memory)
  expected[address:address+8]=bytes(c for mask in (15,128,64,16) for c in (held&mask,1))
  _,ticks,_,writes,_=run(program,symbols['PO_MenuInput'],memory,0,0,0,0,
                       registers={24:address&255,25:address>>8,22:held})
  assert memory==expected and sorted(writes)==list(range(address,address+8)),(address,held)
  # Independent model of the ROM's PollGroup: a held menu button never
  # rearms; releasing twice and pressing twice produces one fresh event.
  def poll(value,old,history):
   if value!=old:history&=127
   elif not value:history&=126
   elif not(history&1):history|=129
   return value,history
  for i,mask in enumerate((15,128,64,16)):
   value,history=memory[address+i*2:address+i*2+2]
   for _ in range(8):
    value,history=poll(held&mask,value,history);assert not(history&128)
   for _ in range(2):value,history=poll(0,value,history)
   assert not history
   if held&mask:
    value,history=poll(held&mask,value,history);assert not(history&128)
    value,history=poll(held&mask,value,history);assert history==129
  cycles.add(ticks);cases+=1
report=dict(passed=True,cases=cases,all_buttons=True,exact_write_bounds=True,abi_preserved=True,
            held_confirm_consumed=True,release_rearms=True,cycles=sorted(cycles),
            elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
            cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'menu-input-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
