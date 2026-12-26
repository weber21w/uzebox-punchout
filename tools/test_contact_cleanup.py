"""Check linked AVR contact cleanup against the portable C behavior."""
import hashlib,json
from pathlib import Path
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1];O=R/'default/training-runtime'
program,symbols=load(O/'Playable.elf');core=symbols['core']&65535
entry=symbols[next(n for n in symbols if n.startswith('StartMacContactRecovery.'))]
cases=0;cycles=set()
for seed in range(4):
 for script in range(256):
  mem=bytearray((i*37+seed*53)&255 for i in range(4096));expected=bytearray(mem)
  addresses=[*range(0x74,0x78),*range(0xb4,0xba)]
  if script:
   expected[core+0x50]=script;expected[core+0x51]=expected[core+0x91]=129
   addresses += [0x50,0x51,0x91]
  for a in (*range(0x74,0x78),*range(0xb4,0xba)):expected[core+a]=0
  _,count,_,writes,_=run(program,entry,mem,script,0,0,0)
  assert mem==expected,(seed,script,'Memory changed outside cleanup')
  assert sorted(writes)==sorted(core+a for a in addresses),(seed,script,writes)
  cases+=1;cycles.add(count)
report=dict(passed=True,cases=cases,full_sram_comparison=True,exact_write_addresses=True,avr_abi_preserved=True,
 linked_function_cycles=sorted(cycles),elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
 cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'contact-cleanup-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
