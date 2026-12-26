"""Native result resources and resident win/loss fade music prefixes."""
from pathlib import Path
import hashlib,json,struct
R=Path(__file__).resolve().parents[1]

def ensure_assets():
 import build_result_scenes as results
 out=R/'build/complete-results';out.mkdir(exist_ok=True)
 inputs=[Path(__file__),Path(results.__file__),R/'assets/punchout.nes']
 key=hashlib.sha256(b''.join(hashlib.sha256(p.read_bytes()).digest() for p in inputs)).hexdigest()
 stamp=out/'build.json'
 if not stamp.exists() or json.loads(stamp.read_text()).get('key')!=key:
  results.build(out)
  stamp.write_text(json.dumps(dict(key=key),indent=2)+'\n')
 return {n:(out/f'SC{n-14}.DAT').read_bytes() for n in (15,16,17,18)}

def fade_audio(common):
 """Five track offsets; keep the original first three tracks intact."""
 full=(R/'default/playable/audio.bin').read_bytes()
 starts=struct.unpack_from('<5H',full)
 def prefix(slot):
  at=starts[slot];fields=0
  while fields<48:
   duration,mask=struct.unpack_from('<BH',full,at);assert duration
   fields+=duration;at+=3+mask.bit_count()
  return full[starts[slot]:at]+bytes(20)
 header=bytearray(full[:10]);data=bytearray(full[10:starts[3]])
 data+=prefix(3);struct.pack_into('<H',header,8,10+len(data));data+=prefix(4)
 output=common[:24576]+header+data
 output+=bytes((-len(output))%256)
 assert len(output)<=32768
 return output
