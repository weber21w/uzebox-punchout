from playable_probe import *
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
results=[]
def press(mask,n=4):cmd(f'SET_INPUT 0 {mask} {n}');run(n);cmd('SET_INPUT 0 0 2');run(2)
def loaded():
 for _ in range(30):
  if not var('po_loading') and var('po_enabled'):return
  run(30)
 raise AssertionError('load timeout')
press(4);loaded() # Title Select opens the diagnostic fight preview.
for match in range(14):
 loaded();assert var('po_opponent')==match,state();assert not var('po_page')
 press(8);assert var('po_page')==1,state();run(8)
 start=var('po_ticks',2);miss=var('po_missed',2);reads=var('po_sd_reads',2)
 poses=set();actions=set();health=[]
 for mask in (256,0,17,0,64,0,128,0,32,0,8,0,1,0,272):
  cmd(f'SET_INPUT 0 {mask} 24');run(24);s=state();assert not s['po_error'],s
  poses.add(s['po_pose']);actions.add(s['po_action']);health.append((s['po_health'],s['po_opp_health']))
 assert var('po_sd_reads',2)==reads
 ticks=(var('po_ticks',2)-start)&65535
 assert abs(ticks-360)<=4,('fight clock lost time',match,ticks,state())
 cmd('SCANLINE_PROFILE ENABLE');run(3)
 rows=[]
 for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
 assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),(match,[(r['row'],r['line_cycles']) for r in rows if r['line_cycles']!=1820])
 cmd('SCANLINE_PROFILE DISABLE')
 results.append(dict(match=match,ticks=ticks,missed=var('po_missed',2)-miss,poses=sorted(poses),actions=sorted(actions),health=health[-1]))
 print(results[-1],flush=True)
 if match==0:cmd(f'SCREENSHOT {O/"fight-preview.png"}')
 press(12);loaded();assert var('po_page')==0
 if match<13:press(128);loaded()
heap=symbols['__heap_start'];gap=bytearray()
for a in range(heap,0x1100,128):gap+=read(a,min(128,0x1100-a))
untouched=next((i for i,b in enumerate(gap) if b!=0xA5),len(gap))
assert untouched>=80,untouched
report=dict(passed=True,matches=results,active_rows_checked=232*14,scanline_cycles=1820,minimum_stack_gap=untouched)
(O/'emulator-validation.json').write_text(json.dumps(report,indent=2));print('PASS',untouched,'bytes untouched stack gap',flush=True)
