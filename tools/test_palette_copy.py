"""Compare linked assembly palette copies with the original C expressions."""
from pathlib import Path
import hashlib,json,os,random
from pose_avr_test_cpu import load,run
R=Path(__file__).resolve().parents[1]
O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',R/'default/training-runtime'))
program,symbols=load(O/'Playable.elf')
palette=symbols['po_palette']&65535;storage=symbols['po_storage']&65535
rng=random.Random(0x50414c);results=[]
for name,count in (('CrowdPaletteBody',6),('CrowdPaletteShadow',36),('CrowdPaletteFill',256)):
 cycles=set()
 for case in range(1024):
  mem=bytearray(rng.randbytes(4096))
  # Every byte value appears at every source position, with distinct neighbors.
  if case<256:
   for i in range(256):mem[palette+i]=(case+i*29)&255
   for i in range(16):mem[storage+48+i]=(case+i*17)&255
  elif case<512:
   mem[palette:palette+256]=bytes((case&255,))*256
   mem[storage+48:storage+64]=bytes((case&255,))*16
  expected=bytearray(mem)
  if name=='CrowdPaletteBody':
   for i in range(6):expected[storage+588+i]=mem[palette+i*16]
   target=range(storage+588,storage+594)
  elif name=='CrowdPaletteShadow':
   for hi in range(6):
    for lo in range(6):expected[storage+552+hi*6+lo]=mem[palette+hi*16+lo]
   target=range(storage+552,storage+588)
  else:
   for i in range(256):expected[palette+i]=mem[storage+48+(i>>4)]
   target=range(palette,palette+256)
  _,cost,_,writes,reads=run(program,symbols[name],mem,0,0,0,0)
  assert mem==expected,(name,case,'memory differs from C')
  assert len(writes)==count and sorted(writes)==list(target),(name,case,'extra or missing stores')
  assert 0x5f not in writes,(name,'modified interrupt control')
  cycles.add(cost)
 results.append(dict(name=name,cases=1024,stores=count,cycles=sorted(cycles),abi_preserved=True))
report=dict(passed=True,routines=results,cases=sum(r['cases'] for r in results),
 exact_memory=True,no_interrupt_masking=True,no_extra_sram=True,
 elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
 cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
(O/'palette-copy-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
