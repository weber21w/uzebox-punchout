"""Exercise the three resident bout tracks; result tracks load with scenes."""
from playable_probe import *
import struct
cmd('PAUSE');cmd('EMU_SET frame_limiter 0');cmd('RASTER_BREAK CLEAR');cmd('SCANLINE_PROFILE DISABLE');cmd('SET_INPUT 0 0 1')
cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');run(1200)
cmd('SET_INPUT 0 4 4');run(4);cmd('SET_INPUT 0 0 1');run(1200)
assert not var('po_error') and var('po_page')==0
tracks=json.loads((O/'audio-report.json').read_text())[:3];result=[]
reads=var('po_sd_reads',2)
for slot,t in enumerate(tracks):
 raw=(O/f"audio-{t['song']}.raw").read_bytes()
 cmd(f'WRITE_MEM SRAM {symbols["po_audio_request"]&4095} {slot}')
 samples=set();checks=0
 for n in [1,1,2,5,11,31,47,89,t['frames'],t['frames']]:
  run(n);fields=var('po_audio_fields',2);assert fields
  at=fields-1
  expected=raw[(at%t['frames'])*14:(at%t['frames']+1)*14] if t['loop'] is not None or at<t['frames'] else bytes(14)
  actual=read(symbols['po_audio_controls'],14)
  assert actual==expected,(slot,fields,actual.hex(),expected.hex())
  samples.add(var('ApuLastSample'));checks+=1
 assert len(samples)>1,(slot,samples)
 cmd('SCANLINE_PROFILE ENABLE');run(3)
 rows=[]
 for y in range(15,247,16):rows+=cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,247-y)}')['rows']
 assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),slot
 cmd('SCANLINE_PROFILE DISABLE')
 result.append(dict(song=t['song'],checkpoints=checks,pwm_values=sorted(samples)))
 assert var('po_sd_reads',2)==reads
 print(result[-1],flush=True)
cmd(f'WRITE_MEM SRAM {symbols["po_audio_request"]&4095} 255');run(3)
assert read(symbols['po_audio_controls'],14)==bytes(14)
assert var('ApuLastSample')==128
# Exercise the animated fight too: the old Mac palette code corrupted decoder SRAM.
cmd('SET_INPUT 0 8 4');run(4);cmd('SET_INPUT 0 0 1');run(4)
assert var('po_page')==1
raw=(O/f"audio-{tracks[0]['song']}.raw").read_bytes()
for mask in (1,0,272,0,64,128,32,256):
 cmd(f'SET_INPUT 0 {mask} 12');run(12)
 # RUN_FRAMES may pause inside PO_AudioService after fields increments but
 # before decoding/publishing. Compare only completed service snapshots.
 for attempt in range(8):
  if not var('busy'):break
  run(1)
 else:raise AssertionError('audio service never completed at checkpoints')
 at=var('po_audio_fields',2)-1
 expected=raw[(at%tracks[0]['frames'])*14:(at%tracks[0]['frames']+1)*14]
 expected=bytearray(expected)
 for channel in range(2):
  if read(symbols['fx_left']+channel,1)[0]:expected[channel*4:channel*4+4]=read(symbols['effects']+channel*4,4)
 assert read(symbols['po_audio_controls'],14)==expected,('fight audio',mask,at)
cmd('SET_INPUT 0 0 1')
report=dict(passed=True,tracks=result,fight_checkpoints=8,resident_spi=True,scanline_cycles=1820,silence_pwm=128)
(O/'audio-emulator-validation.json').write_text(json.dumps(report,indent=2));print('PASS AUDIO',flush=True)

