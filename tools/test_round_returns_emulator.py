"""Exercise coaching, round cards, live HUD and clock handoff for all fighters."""
from pathlib import Path
import argparse,ast,hashlib,json,re,struct,subprocess,time,sys
from compressed_pickle import load as load_capture
from avr_tools import tool
from round_card_assets import card_pixels
from compact_hud import source
import playable_probe as p
R=Path(__file__).resolve().parents[1];O=p.O;B=R/'build/complete-round-returns'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('matches',nargs='*',type=int)
parser.add_argument('--resume',action='store_true')
parser.add_argument('--report',type=Path,default=O/'round-return-emulator-validation.json')
args=parser.parse_args()
if any(match not in range(14) for match in args.matches):parser.error('match must be 0–13')
offset_source=args.report.with_suffix('.c')
offset_assembly=args.report.with_suffix('.s')
fields=['round_flow','mac_stamina','opponent_stamina','mac_hearts','mac_stars','round']
tree=ast.parse((R/'tools/build_playable.py').read_text());node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='flags' for t in n.targets))
flags=eval(compile(ast.Expression(node.value),'flags','eval'),dict(O=O,K=R/'kernel',sys=sys))
offset_source.write_text('#include <stddef.h>\n#include "PunchOutCore.h"\nconst unsigned offsets[]={'+','.join('offsetof(PunchOutCore,'+f+')' for f in fields)+'};\n')
subprocess.run([tool('avr-gcc'),*flags,'-fno-lto','-S',str(offset_source),'-o',str(offset_assembly)],check=True)
offsets=dict(zip(fields,map(int,re.findall(r'\.word\s+(\d+)',offset_assembly.read_text()))))
core=p.symbols['core'];size=next(int(l.split()[1],16) for l in (O/'symbols.txt').read_text().splitlines() if len(l.split())==4 and l.split()[-1]=='core')
lookup=[bytes(v) for v in json.loads((O/'ring-spi-report.json').read_text())['lookup']]
hashes=dict(elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
report_path=args.report
results=[]
if args.resume:
 saved=json.loads(report_path.read_text())
 assert all(saved[k]==v for k,v in hashes.items()),'Cannot resume checks for another cartridge'
 results=saved['returns']

def save(passed=False):report_path.write_text(json.dumps(dict(passed=passed,returns=results,**hashes),indent=2)+'\n')

def put(a,data):
 if isinstance(data,int):data=bytes((data,))
 p.cmd(f'WRITE_MEM SRAM {a&4095} '+' '.join(map(str,data)))
def ram(a,v):put(core+(a if a<256 else a-512),v)
def spi(a,n):return p.read_region('SPIRAM',a,n)
def press(mask):p.cmd(f'SET_INPUT 0 {mask} 4');p.run(4);p.cmd('SET_INPUT 0 0 2');p.run(2)
def until(label):
 p.cmd('STEP_INTO');p.cmd(f'RUN_TO {p.symbols[label]//2}');deadline=time.monotonic()+45
 while not p.cmd('GET_STATE')['paused']:
  assert time.monotonic()<deadline,('missing round marker',label,p.state());time.sleep(.005)
def wait(test,limit=1500):
 for _ in range(limit//5):
  if test():return
  assert not p.var('po_error'),p.state();p.run(5)
 raise AssertionError(('round transition timed out',p.state(),p.var('po_scene'),p.var('po_buffered')))
def ready():return p.var('po_enabled') and not p.var('po_loading')

def coach_frame(resource,next_due):
 raw=(O/f'SC{resource-14}.DAT').read_bytes();screen=bytearray(raw[1280:19840]);at=struct.unpack_from('<H',raw,256)[0]
 while True:
  due=struct.unpack_from('<H',raw,at)[0];at+=2
  if due>=next_due:return bytes(screen)
  while True:
   dst=struct.unpack_from('<H',raw,at)[0];at+=2
   if dst==65535:break
   assert dst!=65533,'Unexpected coach loop before test checkpoint'
   n,src=struct.unpack_from('<BH',raw,at);at+=3
   screen[dst-1280:dst-1280+n]=raw[src:src+n]

try:
 for cmd in ('PAUSE','BREAK CLEAR ALL','WATCH CLEAR ALL','RASTER_BREAK CLEAR','EMU_SET frame_limiter 0'):p.cmd(cmd)
 matches=args.matches or [m for m in range(14) if sum(r['match']==m for r in results)<2]
 for match in matches:
  # Round three starts from the tested round-two handoff, so rerun both.
  results[:]=[row for row in results if row['match']!=match]
  p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.cmd('SET_INPUT 0 0 2');p.run(1200)
  put(p.symbols['po_opponent'],match);press(4);wait(lambda:ready() and not p.var('po_scene'))
  for old_round in (1,2):
   resident=json.loads((O/'budget.json').read_text()).get('resident_round_returns',False)
   if resident:
    static_fight=spi(0,131072);mutable_hud=65536+p.var('po_ring_base',2)
   def fight_preserved():
    if resident:
     actual=spi(0,131072)
     assert actual[:mutable_hud]==static_fight[:mutable_hud] and actual[mutable_hud+1280:]==static_fight[mutable_hud+1280:],'Static fight graphics/tables overwritten by presentation'
   for a,v in ((0x391,63),(0x392,63),(0x393,63),(0x398,41),(0x399,41),(0x39a,41),(0x342,2)):ram(a,v)
   for j,v in enumerate((1,2,3,4,5,6)):ram(0x3e8+j,v)
   for a in (0x302,0x304,0x305,0x306,0x307):ram(a,0)
   rn=old_round+1;resource=(53 if rn==2 else 67)+match
   wait(lambda:ready() and p.var('po_scene')==resource)
   assert not p.var('po_buffered') and p.var('po_next')==8
   frozen=p.read(core,size);reads=p.var('po_sd_reads',2);p.run(20)
   assert p.read(core,size)==frozen and p.var('po_sd_reads',2)==reads
   fight_preserved()
   press(8);p.run(65)
   assert p.var('po_scrolling') and p.var('po_scene_offset',2)==19200
   assert p.read(core,size)==frozen and p.var('po_sd_reads',2)==reads
   bank=p.var('po_scene_bank')*65536
   assert spi(bank+1280,18560)==coach_frame(resource,p.var('po_anim_due',2)),'Coach animation payload or stream bank mismatch'
   if match in (0,13):
    pal=p.read(p.var('po_scene_palette')*256,768);ids=spi(p.var('po_scene_bank')*65536+19200,18560)
    assert bytes(pal[c*256+v] for v in ids for c in range(3))==card_pixels(rn)+bytes(8*240)
    p.cmd(f'SCREENSHOT {O/f"round-card-m{match:02}-r{rn}.png"}')
   wait(lambda:ready() and p.var('po_scene')==resource and p.var('po_buffered')==1)
   assert p.read(core,816)==frozen[:816],'packed fight state changed during return load'
   resident=json.loads((O/'budget.json').read_text()).get('resident_round_returns',False)
   base=131072 if resident else 0
   ring=65536+p.var('po_ring_base',2) if resident else 123904
   hud=spi(ring,1280)
   assert spi(base+1280,1280)==hud and spi(base+17664,1280)==hud,'live HUD not copied into both buffers'
   assert tuple(p.read(core+offsets[n],1)[0] for n in ('mac_stamina','opponent_stamina','mac_hearts','mac_stars'))==(63,41,20,2)
   palette=p.read(p.var('po_scene_palette')*256,768)
   assert bytes(palette[c*256+v] for v in hud for c in range(3))==b''.join(lookup[v-64] for v in hud),'live HUD palette mismatch'
   reads=p.var('po_sd_reads',2);ticks=p.var('po_ticks',2);p.run(20)
   assert p.read(core,816)==frozen[:816] and p.var('po_sd_reads',2)==reads and p.var('po_ticks',2)==ticks
   press(8);assert p.var('po_buffered')==1,'Start skipped the ring entrance'
   until('load_opponent');handoff_start=p.cmd('GET_STATE')['frame'];handoff_vsync=p.var('vsync_counter',2)
   native_duration=json.loads((B/f'm{match:02}-r{rn}.json').read_text())['duration']
   entry_lateness=p.var('po_age',2)-native_duration
   prepared=json.loads((O/'budget.json').read_text()).get('prepared_round_returns',False)
   if prepared:
    cw_state=p.symbols['po_storage']+536
    crowd_base=int.from_bytes(p.read(cw_state+2,2),'little')
    assert p.read(cw_state+15,1)==b'\0','Crowd preparation not completed before handoff'
    clean=spi(65536+p.var('po_ring_base',2)+3840,2560)
    for slot in range(3):
     assert spi(196608+crowd_base-12288+slot*4096,2560)==clean,(match,rn,slot,'Prepared crowd buffer pixels')
    for slot in (1,2):
     assert spi(196608+crowd_base-12288+slot*4096+2560,64)==bytes(64),'Prepared crowd bounds'
   until('po_round_clock_restored');handoff_fields=p.cmd('GET_STATE')['frame']-handoff_start
   assert not p.var('po_scene') and not p.var('po_enabled') and p.var('po_ticks',2)==0
   native=load_capture(B/f'm{match:02}-r{rn}.bin')['handoff_ram']
   initial=(native[0x302]*60+native[0x304]*10+native[0x305])*25600+(native[0x306]<<8)+native[0x307]
   rate=(native[0x308]<<8)|native[0x309];clock_checks=[]
   for update in range(9):
    if update==1:
     until('po_round_handoff_ready');handoff_vsyncs=(p.var('vsync_counter',2)-handoff_vsync)&65535
     if prepared:assert entry_lateness==0 and handoff_vsyncs==0,(match,rn,'Delayed round handoff',entry_lateness,handoff_vsyncs)
    if update:until('po_round_update_complete')
    clock=p.read(core+0x102,6);actual=(180-clock[0]*60-clock[2]*10-clock[3])*25600+(clock[4]<<8)+clock[5]
    assert p.var('po_ticks',2)==update and actual==initial+update*rate,(match,rn,update,clock.hex(),actual,initial,rate)
    clock_checks.append(actual)
   assert p.read(core+offsets['round'],1)[0]==rn and p.read(core+0x142,1)==b'\x02'
   assert p.read(core+0x1e8,6)==bytes((1,2,3,4,5,6))
   assert ready() and not p.var('po_buffered')
   fight_preserved()
   if match in (0,2,11,13):
    p.cmd('SCANLINE_PROFILE ENABLE');p.run(3);rows=[];first=p.var('first_render_line')-1;count=p.var('render_lines_count')
    for y in range(first,first+count,16):rows+=p.cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,first+count-y)}')['rows']
    assert count==192 and all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
    p.cmd('SCANLINE_PROFILE DISABLE');p.cmd(f'SCREENSHOT {O/f"round-resume-m{match:02}-r{rn}.png"}')
   reloads=(p.var('po_sd_reads',2)-reads)&65535
   if resident:
    assert reloads==0,(match,rn,'fight reload during resident handoff')
    crowd=(O/f'CW{match:02}.DAT').read_bytes();assert spi(262144-len(crowd),len(crowd))==crowd,'Crowd tables not restored exactly'
   result=dict(match=match,round=rn,live_hud=True,coach_and_card_preserve_state=True,
               entry_playback_sd_reads=0,reload_sectors=reloads,handoff_fields=handoff_vsyncs,handoff_api_frames=handoff_fields,
               entry_lateness=entry_lateness,handoff_vsyncs=handoff_vsyncs,crowd_buffers_prepared=prepared,static_fight_bytes_preserved=resident,clock_checkpoints=len(clock_checks))
   results[:]=[r for r in results if (r['match'],r['round'])!=(match,rn)]
   results.append(result);save();print(result,flush=True)
 save(passed=True)
finally:
 for c in ('PAUSE','BREAK CLEAR ALL','WATCH CLEAR ALL','SCANLINE_PROFILE DISABLE','SET_INPUT 0 0 2','EMU_SET frame_limiter 1'):p.cmd(c)
