"""Check every exported DDS frame and event boundary against the offline trace."""
from pathlib import Path
import json,struct
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
b=(O/'audio.bin').read_bytes();report=json.loads((O/'audio-report.json').read_text());frames=0
for slot,t in enumerate(report):
 at=struct.unpack_from('<H',b,slot*2)[0];state=bytearray(14);decoded=bytearray()
 while b[at]:
  duration,mask=b[at],struct.unpack_from('<H',b,at+1)[0];at+=3;assert mask<16384
  for i in range(14):
   if mask>>i&1:state[i]=b[at];at+=1
  assert state[2]<=30 and state[6]<=30 and state[10]<=1 and state[13]<=15
  assert state[11] in (1,2,3,4,7,9,18,36)
  decoded+=state*duration
 assert bool(b[at+1])==(t['loop'] is not None)
 assert decoded==(O/f"audio-{t['song']}.raw").read_bytes(),t
 assert len(decoded)==t['frames']*14;frames+=t['frames']
# Verify no legacy stock waves/note player or target-side 6502 APU writes leaked in.
symbols=(O/'symbols.txt').read_text()
for name in ('waves','note_table','ProcessMusic','ApuWrite','Write2A03','__udivmodsi4'):
 assert not any(line.split()[-1]==name for line in symbols.splitlines()),name
result=dict(passed=True,tracks=len(report),exact_control_frames=frames,spi_bytes=len(b),stock_player=False)
(O/'audio-validation.json').write_text(json.dumps(result,indent=2));print(result)
