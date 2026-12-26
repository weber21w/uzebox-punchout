"""Isolate the RNG state write without modifying the playable game sources."""
from pathlib import Path
import subprocess,json
R=Path(__file__).resolve().parents[1];O=R/'build/tas-bk2-comparison'
source=(R/'src/PunchOutCore.c').read_text();line='/* $19 is the original RNG accumulator; controller state lives in input_now. */';assert source.count(line)==1
(O/'CoreRngProbe.c').write_text(source.replace(line,'PO_RamWrite8(po, 0x19, po->input_now); /* Deliberately reproduce the former overwrite. */'))
files=[p for p in (R/'src').glob('PunchOut*.c') if not any(x in p.name for x in ('Native','MacSequence','Input','RenderStub','Progress','Core.c'))]
exe=O/'rng-probe.exe';subprocess.run(['C:/mingw32/bin/gcc.exe','-std=c99','-O2','-DPO_DIAGNOSTICS=0','-DPO_ATLAS_RENDERER=1','-DPO_COMPLETE_ROSTER=1','-I'+str(O),'-I'+str(R/'src'),*map(str,files),str(O/'CoreRngProbe.c'),str(O/'replay.c'),'-o',str(exe)],check=True)
report=json.loads((O/'comparison.json').read_text());start=report['alignment']['nes_first_fight_trace_row'];b=(Path(report['reference_path'])/'ram.bin').read_bytes();nes=[b[i:i+2048] for i in range(0,len(b),2048)]
from tas_movie import read_movie
movie=[mask for _,mask in read_movie(report['movie_path'])[1]]
out=subprocess.check_output([str(exe),str(nes[start][0x1e]),str(nes[start][0x19]),str(nes[start][0xd0])],input=(O/'inputs.bin').read_bytes());actual=[out[i:i+2048] for i in range(0,len(out),2048)]
diffs={}
for name,address in [('rng',0x18),('rng_state',0x19)]:
 diffs[name]=next((dict(tick=i+1,nes=n[address],port=a[address]) for i,(a,n) in enumerate(zip(actual,nes[start+1:])) if a[address]!=n[address]),None)
result=dict(scope='Isolated host probe only; shipped source and cartridge unchanged.',change='Deliberately restore the former per-frame controller overwrite of $19 for comparison.',first_differences=diffs)
(O/'rng-probe.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
