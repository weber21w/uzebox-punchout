from pathlib import Path
import sys,json,hashlib
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'tools'))
from playable_probe import *
report=json.loads((O/'ring-spi-report.json').read_text());lookup=[bytes(t) for t in report['lookup']];colors=report['hud_colors']
cells=[100,103,104]+[c for i in range(6) for c in (107+i,114+i,146+i)]+[122,124,125,157]
def spi(a,n):
 return b''.join(bytes(cmd(f'READ_MEM SPIRAM {p} {min(128,a+n-p)}')['values']) for p in range(a,a+n,128))
def verify():
 raw=(O/f'ring-spi-{var("po_opponent"):02}.bin').read_bytes();base=var('po_ring_base',4)
 actual=spi(base,6400);assert max(actual)<len(lookup),(max(actual),base,state())
 expected=bytearray(b''.join(lookup[v] for v in raw[:6400]))
 tiles=read(var('po_ring_palette')*256+len(lookup),25)
 for cell,tile in zip(cells,tiles):
  assert tile<32,tiles
  for row in range(8):
   p=(cell//32*8+row)*240+(cell%32-1)*8
   expected[p:p+8]=bytes(colors[(raw[6400+tile*16+row*2+k//4]>>(6-(k%4)*2))&3] for k in range(8))
 observed=b''.join(lookup[v] for v in actual)
 assert observed==expected,('pixel mismatch',next((i,a,b) for i,(a,b) in enumerate(zip(observed,expected)) if a!=b),state())
 page=var('po_ring_palette')*256
 assert read(page,len(lookup))==bytes(t[0] for t in lookup)
 assert read(page+256,len(lookup))==bytes(t[1] for t in lookup)
 return base
cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
cmd('SET_INPUT 0 4 4');run(4);cmd('SET_INPUT 0 0 2');run(300)
assert var('po_enabled') and not var('po_loading'),state()
print('Initial',state(),'ring',verify(),flush=True)
cmd('SET_INPUT 0 8 4');run(4);cmd('SET_INPUT 0 0 2');run(2)
cmd('SCANLINE_PROFILE ENABLE');cmd('SCANLINE_PROFILE CLEAR')
snapshots=[]
for mask in (0,256,512,32,0,256,512,0):
 cmd(f'SET_INPUT 0 {mask} 30');run(30);verify();snapshots.append(state())
rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
bad=[r for r in rows if not r['valid'] or r['line_cycles']!=1820 or r['overrun']]
print('Bad rows',bad,flush=True);assert not bad
cmd(f'SCREENSHOT {O/"spi-ring-live.png"}')
print('PASS pixel-exact live HUD and all 232 scanlines',state(),flush=True)
cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
validation=dict(passed=True,linked_elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest(),hud_snapshots=1+len(snapshots),pixels_checked=(1+len(snapshots))*240*80,scanlines_checked=len(rows),scanline_cycles=1820,no_overruns=True,states=snapshots)
(O/'spi-ring-live-validation.json').write_text(json.dumps(validation,indent=2))
