"""A/B profiler measurement of the frame gates and their shared data helpers."""
from playable_probe import *
import re
report=[]
try:
 cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd('RASTER_BREAK CLEAR')
 for variant in ('bytecode-native','bytecode-enabled'):
  root=O/variant;symbol_rows=[];symbols.clear()
  for line in (root/'symbols.txt').read_text().splitlines():
   p=line.split()
   if len(p) in (3,4):
    address=int(p[0],16);name=p[-1];symbols[name]=address&65535
    if address<65536 and p[-2] in ('t','T'):symbol_rows.append((address,int(p[1],16) if len(p)==4 else 0,name))
  selected=set()
  for address,size,name in symbol_rows:
   if name.startswith(('Bank0FramePathFrame','PO_FightBytecodeRun','PO_TableByte','PO_TableWord','PO_PackedRead','PO_PackedWrite','SpiRamReadInto','spiram_address')):
    if not size:size=min(a for a,_,_ in symbol_rows if a>address)-address
    selected.update(range(address//2,(address+size)//2))
  for match in (0,4,12):
   cmd('CLEAR_INPUT 0');cmd(f'LOAD_ROM WAIT {root/"PUNCHOUT.UZE"}');run(600);cmd('SET_INPUT 0 0 16');run(16)
   cmd(f'WRITE_MEM SRAM {symbols["po_opponent"]&4095} {match}')
   cmd('SET_INPUT 0 8 12');run(12);cmd('SET_INPUT 0 0 12');run(12)
   for _ in range(50):
    if not var('po_loading') and not var('po_scene') and var('po_page')==1:break
    run(30)
   else:raise AssertionError(state())
   run(4);ticks=var('po_ticks',2);miss=var('po_missed',2)
   cmd('PROFILE CLEAR');cmd('PROFILE ON')
   for mask in (0,17,0,64,0,256):cmd(f'SET_INPUT 0 {mask} 60');run(60)
   cmd('PROFILE OFF');cmd('SET_INPUT 0 0 1')
   ticks=(var('po_ticks',2)-ticks)&65535
   cycles=0
   for at in range(min(selected),max(selected)+1,64):
    for sample in cmd(f'READ_PROFILE {at} 64')['samples']:
     if sample['pc'] in selected:cycles+=sample['cycles']
   row=dict(variant=variant,match=match,ticks=ticks,missed_presentations=var('po_missed',2)-miss,gate_and_shared_helper_cycles=cycles,cycles_per_tick=round(cycles/ticks,1))
   report.append(row);print(row,flush=True)
  assert not var('po_error')
 (O/'bytecode-benchmark.json').write_text(json.dumps(dict(samples=report,scope='Frame gate/bytecode functions plus shared table, packed-state and SPI-read helpers; helper cycles include other callers, excludes interrupt and callee cycles outside these ranges.'),indent=2))
finally:
 cmd('PROFILE OFF');cmd('PAUSE');cmd('EMU_SET frame_limiter 1')
