"""Check all 45 exported effects against live mixer controls and music restoration."""
from playable_probe import *
import struct
cmd('PAUSE');cmd('RASTER_BREAK CLEAR');cmd('EMU_SET frame_limiter 0');cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
cmd('SET_INPUT 0 4 4');run(4);cmd('SET_INPUT 0 0 1');run(1200)
assert not var('po_error') and var('po_page')==0,state()
reads=var('po_sd_reads',2);data=(O/'effects.bin').read_bytes();checks=0
for channel,limit in ((0,24),(1,21)):
 for effect in range(1,limit+1):
  offset,total,mask=struct.unpack_from('<HBB',data,(effect+channel*24)*4)
  width=sum(n for i,n in enumerate((4,4,3,3)) if mask>>i&1)
  decoded=bytearray();previous=bytes(width)
  for f in range(total):
   previous=bytes((a+b)&255 for a,b in zip(previous,data[offset+f*width:offset+(f+1)*width]));decoded+=previous
  cmd(f'WRITE_MEM SRAM {(symbols["fx_request"]+channel)&4095} {effect}')
  for n in range(total+2):
   run(1)
   for attempt in range(8):
    if not var('busy'):break
    run(1)
   else:raise AssertionError('audio service stuck')
   left=read(symbols['fx_left']+channel,1)[0]
   at=int.from_bytes(read(symbols['fx_position']+channel*2,2),'little')-12288-width
   if left:
    for i,(base,n) in enumerate(((0,4),(4,4),(8,3),(11,3))):
     if mask>>i&1:
      expected=decoded[at-offset:at-offset+n];actual=read(symbols['po_audio_controls']+base,n)
      assert actual==expected,(channel,effect,i,left,at,actual.hex(),expected.hex())
      at+=n
    checks+=1
   elif n>0:break
  assert not read(symbols['fx_left']+channel,1)[0],(channel,effect,'did not end')
 assert var('po_sd_reads',2)==reads
 print('PASS SFX channel',channel,flush=True)
cmd(f'WRITE_MEM SRAM {symbols["po_audio_crowd"]&4095} 1');run(60)
assert read(symbols['po_audio_controls']+12,1)==bytes((128,))
assert len(set(read(symbols['po_pcm'],76)))>4
cmd('SCANLINE_PROFILE ENABLE');run(3);rows=[]
for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows)
cmd('SCANLINE_PROFILE DISABLE');assert var('po_sd_reads',2)==reads
cmd(f'WRITE_MEM SRAM {symbols["po_audio_crowd"]&4095} 0');run(3)
assert read(symbols['po_audio_controls']+12,1)!=bytes((128,))
(O/'effects-emulator-validation.json').write_text(json.dumps(dict(passed=True,effects=45,control_checkpoints=checks,crowd_pcm=True,no_sd=True,scanline_cycles=1820),indent=2));print('PASS EFFECTS',checks,flush=True)
