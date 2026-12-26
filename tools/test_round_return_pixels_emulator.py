"""Compare committed live movie frames for large fighters against NES captures."""
from pathlib import Path
import hashlib,json,re,time
from compressed_pickle import load as load_capture
from pose_avr_test_cpu import load
import playable_probe as p
R=Path(__file__).resolve().parents[1];O=p.O;B=R/'build/complete-round-returns';core=p.symbols['core']
program,linked=load(O/'Playable.elf');pcs=sorted(program);hits=[]
for i,pc in enumerate(pcs):
 op,args,n,_=program[pc]
 if op=='sts' and int(args[0],0)==(p.symbols['po_scene_offset']+1)&65535 and program[pcs[i-1]][0]=='eor':hits.append(pc+n)
assert len(hits)==1,hits
commit=hits[0]//2;del program,linked,pcs,hits
offsets=list(map(int,re.findall(r'\.word\s+(\d+)',(O/'round-flow-offsets.s').read_text())));assert len(offsets)==6
def put(a,data):
 if isinstance(data,int):data=bytes((data,))
 p.cmd(f'WRITE_MEM SRAM {a&4095} '+' '.join(map(str,data)))
def press(mask):p.cmd(f'SET_INPUT 0 {mask} 4');p.run(4);p.cmd('SET_INPUT 0 0 2');p.run(2)
def ready():return p.var('po_enabled') and not p.var('po_loading')
def wait(test):
 for _ in range(400):
  if test():return
  assert not p.var('po_error'),p.state();p.run(5)
 raise AssertionError(('movie pixel setup timeout',p.state(),p.var('po_scene')))
def spi(a,n):return p.read_region('SPIRAM',a,n)
def until():
 p.cmd('STEP_INTO');p.cmd(f'RUN_TO {commit}');deadline=time.monotonic()+45
 while not p.cmd('GET_STATE')['paused']:
  assert time.monotonic()<deadline,('movie commit missing',p.state());time.sleep(.005)
checks=[]
try:
 for command in ('PAUSE','BREAK CLEAR ALL','WATCH CLEAR ALL','RASTER_BREAK CLEAR','EMU_SET frame_limiter 0'):p.cmd(command)
 for match,rn in ((2,3),(6,2),(9,3),(11,2),(11,3),(13,2)):
  p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.cmd('SET_INPUT 0 0 1');p.run(1200)
  put(p.symbols['po_opponent'],match);press(4);wait(lambda:ready() and not p.var('po_scene'))
  for at in (core+6,core+offsets[-1],core+offsets[0]+3):put(at,rn-1)
  for at in (0x102,0x104,0x105,0x106,0x107):put(core+at,0)
  resource=(53 if rn==2 else 67)+match
  wait(lambda:ready() and p.var('po_scene')==resource)
  if (match,rn)==(2,3):
   frozen=p.read(core,816);reads=p.var('po_sd_reads',2);p.run(520)
   assert ready() and p.var('po_scene')==resource and not p.var('po_buffered')
   assert p.read(core,816)==frozen and p.var('po_sd_reads',2)==reads
   assert p.var('po_age',2)<484 and p.var('po_anim_due',2)<=484,'Banked coach loop failed to rewind'
  press(8)
  wait(lambda:ready() and p.var('po_buffered')==1)
  capture=load_capture(B/f'm{match:02}-r{rn}.bin');first=capture['frames'][0][0]
  reads=p.var('po_sd_reads',2);frames=0
  last_commit=capture['frames'][-2][0]-first
  for threshold in (60,(capture['duration']-first)//2,last_commit):
   while True:
    until();due=p.var('po_anim_due',2)
    if due>=threshold:break
   front=131072+p.var('po_scene_offset',2);pixels=spi(front,15360);palette=p.read(p.var('po_scene_palette')*256,768)
   actual=bytes(palette[c*256+v] for v in pixels for c in range(3))
   native=next(v for t,v in reversed(capture['frames'][:-1]) if t-first<=due)
   assert actual[16*240:]==native[48*240:224*240],(match,rn,due,'committed movie body differs')
   assert p.var('po_sd_reads',2)==reads and not p.var('po_error')
   if due==last_commit:
    assert p.read(p.symbols['po_storage']+551,1)==b'\0','Crowd work extended beyond the final movie frame'
   frames+=1
  checks.append(dict(match=match,round=rn,native_pixel_checkpoints=frames,prepared_before_final_commit=True,no_playback_sd=True));print(checks[-1],flush=True)
  del capture
 report=dict(passed=True,cases=checks,scope='Three committed native-body pixel comparisons per selected later-round movie, including the final commit after crowd preparation; compact live HUD excluded.',
  elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
 (O/'round-return-pixels-emulator-validation.json').write_text(json.dumps(report,indent=2)+'\n')
finally:
 for command in ('PAUSE','BREAK CLEAR ALL','WATCH CLEAR ALL','SET_INPUT 0 0 1','EMU_SET frame_limiter 1'):p.cmd(command)
