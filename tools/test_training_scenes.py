"""Replay training scene patches and exercise their resident emulator playback."""
from pathlib import Path
import os,struct,json
R=Path(__file__).resolve().parents[1];O=Path(os.environ.get('PUNCHOUT_PROBE_DIR',str(R/'default/playable')))
for resource in (22,23):
 raw=(O/f'SC{resource-14}.DAT').read_bytes();pc=struct.unpack_from('<H',raw,256)[0]
 assert pc and len(raw)<=131072
 first=raw[1280:19840];fb=bytearray(first);states=set();events=0;previous=-1
 while True:
  time=struct.unpack_from('<H',raw,pc)[0];pc+=2
  assert time>=previous;previous=time
  while True:
   dst=struct.unpack_from('<H',raw,pc)[0];pc+=2
   if dst==65533:
    assert fb==first and events>10 and len(states)>1
    break
   if dst==65535:
    states.add(bytes(fb));events+=1;break
   n,src=struct.unpack_from('<BH',raw,pc);pc+=3
   assert 1280<=dst<19840 and dst+n<=19840 and src+n<=len(raw)
   fb[dst-1280:dst-1280+n]=raw[src:src+n]
  if dst==65533:break
 print('PASS training',resource,'events',events,'distinct frames',len(states),'SPI bytes',len(raw))
if __name__=='__main__' and '--emulator' in __import__('sys').argv:
 from playable_probe import *
 def press():
  cmd('SET_INPUT 0 8 24');run(24);cmd('SET_INPUT 0 0 8');run(8)
 def wait_scene(resource):
  for _ in range(180):
   if var('po_scene')==resource and not var('po_loading'):return
   assert not var('po_error'),var('po_error')
   run(10)
  raise AssertionError(('scene load timeout',resource,var('po_scene')))
 cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
 results=[]
 try:
  for resource in (22,23):
   wait_scene(14)
   cmd(f'WRITE_MEM SRAM {symbols["po_opponent"]&4095} {2 if resource==22 else 6}');cmd(f'WRITE_MEM SRAM {symbols["po_next"]&4095} {resource}');press();wait_scene(resource)
   assert var('po_scene')==resource and not var('po_error')
   reads=var('po_sd_reads',2);pictures=set();scenery=set()
   cmd('SCANLINE_PROFILE ENABLE');cmd('SCANLINE_PROFILE CLEAR')
   for i in range(65):
    run(8)
    pictures.add(bytes(cmd('READ_MEM SPIRAM 15840 160')['values']))
    scenery.add(bytes(cmd('READ_MEM SPIRAM 8960 80')['values']))
    assert var('po_scene')==resource and not var('po_error')
   assert len(pictures)>1, 'training characters did not animate'
   if (O/f'SC{resource-14}.DAT').read_bytes()[280:284]==b'PRL1':
    assert len(scenery)>1,'training scenery did not scroll'
   assert var('po_sd_reads',2)==reads
   rows=[]
   for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
   assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
   cmd(f'SCREENSHOT {O/f"training-{resource}-emulator.png"}')
   press();wait_scene(42 if resource==22 else 46)
   # Each Start should advance the championship opponent once.

   print('PASS emulator training',resource,'zero SD reads; 1820-cycle raster; next matchup')
   results.append(dict(resource=resource,passed=True,animated_characters=len(pictures),
    scenery_states=len(scenery),sd_reads_during_playback=0,visible_line_cycles=1820,
    next_matchup=42 if resource==22 else 46))
   if resource==22:
    cmd('SET_INPUT 0 4 24');run(24);cmd('SET_INPUT 0 0 8');run(8);wait_scene(14)
  (O/'training-emulator-validation.json').write_text(json.dumps(dict(passed=True,scenes=results),indent=2)+'\n')
 finally:
  cmd('PAUSE');cmd('SCANLINE_PROFILE DISABLE');cmd('EMU_SET frame_limiter 1')


