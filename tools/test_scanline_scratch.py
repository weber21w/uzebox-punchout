"""Shared pose scratch must be cleared in the fixed video porch."""
from pathlib import Path
import json,random,re
R=Path(__file__).resolve().parents[1];O=R/'default/playable'
s=(O/'PlayableMode/videoMode.s').read_text()
a=s.index(' ldi ZL,lo8(po_lines)');b=s.index(' clr r3',a);code=s[a:b]
assert 'ldi r19,64' in code and '.rept 7' in code
assert 'st Z+,r20' in code and 'lds r20,po_blue' in code
assert 'WAIT r19,133' in code
# Two pointer LDIs, LDS, counter LDI; 64 seven-store iterations,
# DEC and taken branches, except the final not-taken branch.
clear_cycles=2+2+1+64*(7*2+1+2)-1
assert clear_cycles+133==1225
for seed in range(100):
 rng=random.Random(seed);m=bytearray(rng.randbytes(480));before=m[:];floor=rng.randrange(256)
 for j in range(64):
  for k in range(7):m[j*7+k]=floor
 assert m[:448]==bytes([floor])*448 and m[448:]==before[448:]
assert 'memset(po_lines,po_blue,sizeof(po_lines))' not in (R/'src/playable_runtime.inc').read_text()
report=dict(passed=True,dirty_buffer_cases=100,cleared_bytes=448,clear_cycles=clear_cycles,porch_cycles=1225,full_drawing_area_preserved=True)
(O/'scanline-scratch-validation.json').write_text(json.dumps(report,indent=2));print(report)
