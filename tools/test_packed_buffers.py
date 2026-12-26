"""Check in-place descriptor expansion bounds for every packed pose."""
from pathlib import Path
import struct,json
O=Path(__file__).resolve().parents[1]/'default/playable'
def descriptors(b,p,overlap=False):
 h=b[12];base=struct.unpack_from('<I',b,32)[0]-32768;a,n=struct.unpack_from('<HH',b,320+p*4)
 stream=b[base+a:base+a+n];mem=bytearray([0xA5])*912;assert n<=448;read=0
 for c in range(3):
  dest=c
  while dest<h*6:
   token=stream[read];read+=1
   if token&128:
    distance=stream[read]*6;read+=1
    for _ in range((token&127)+3):mem[dest]=mem[dest-distance];dest+=6
   else:
    for _ in range(token):mem[dest]=stream[read];read+=1;dest+=6
  assert dest==c+h*6
  previous=0
  for at in range(c,h*6,6):previous=(previous+mem[at])&255;mem[at]=previous
 assert read==n
 assert all(mem[y*6+3:y*6+6]==bytes([0xA5])*3 for y in range(152)), 'Executable descriptors overwritten during decoding'
 return [(mem[y]|mem[y+1]<<8|(mem[y+2]&128)<<9,mem[y+2]&127) for y in range(0,h*6,6)]

poses=0
for i in range(14):
    b=(O/f'PF{i:02}.DAT').read_bytes()
    assert b[:4]==b'PFA4' and b[18]==64 and b[19]==1
    for p in set(b[64:320])-{255}:
        rows=descriptors(b,p);poses+=1
        # Mirror backward command expansion for every vertical clipping case.
        for top in range(81-b[12],233):
            skip=min(b[12],max(0,81-top));visible=b[12]-skip;start=max(top,81)
            mem=bytearray(912)
            for y,(address,x) in enumerate(rows[skip:]):
                mem[y*6:y*6+3]=bytes((address&255,(address>>8)&255,x|((address>>16)<<7)))
            for y in range(151,-1,-1):
                sy=81+y-start
                if 0<=sy<visible:
                    address,x=rows[skip+sy]
                    assert mem[sy*6:sy*6+3]==bytes((address&255,(address>>8)&255,x|((address>>16)<<7)))
                mem[y*6:y*6+3]=bytes([255])*3
report=dict(passed=True,poses=poses,commands_bytes=912,descriptor_scratch_bytes=448,executable_fields_preserved=True,scene_palette_end=0x400,command_start=0x200,command_end=0x590)
(O/'packed-buffer-validation.json').write_text(json.dumps(report,indent=2));print(report)
