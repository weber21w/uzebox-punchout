"""Keep fight and crowd data resident throughout later-round entrances."""
from pathlib import Path
import hashlib,json,struct
from probe_resident_round_returns import literal_stream
from resident_lz import _convert,unpack,_optimal
from resident_deflate import pack
R=Path(__file__).resolve().parents[1];B=R/'build/resident-round-returns'
PLANS=R/'build/round-handoff-20261101/movie-cache'

def movie_plan(match,rn):
 old=(R/f'build/complete-round-returns/m{match:02}-r{rn}.DAT').read_bytes()
 key=hashlib.sha256(Path(__file__).read_bytes()+(R/'tools/probe_resident_round_returns.py').read_bytes()+old).hexdigest()
 PLANS.mkdir(parents=True,exist_ok=True);meta=PLANS/(key+'.json');payload=PLANS/(key+'.lz')
 at=struct.unpack_from('<H',old,8)[0]+10
 while old[at]:at+=3+int.from_bytes(old[at+1:at+3],'little').bit_count()
 prefix=old[:at+20];start=(len(prefix)+255)&~255
 if meta.exists() and payload.exists():return old,prefix,json.loads(meta.read_text()),payload.read_bytes()
 gap=8 if match in (6,9,11) else None
 stream=literal_stream(old,gap);stream+=bytes((-len(stream))%256)
 candidates=[]
 for w in ((14,) if gap else (13,14)):
  data=_optimal(stream,w) if gap else _convert(pack(stream,w))
  assert unpack(data,len(stream))==stream
  size=(start+len(data)+511)&~511;history=max(0,size-65536)
  end=max(size,65536+history+(1<<w)-1280)
  candidates.append((end,w,data,history))
 end,w,data,history=min(candidates,key=lambda c:c[0])
 plan=dict(start=start,stream=len(stream),history=history,end=end,window=1<<w,gap=gap)
 meta.write_text(json.dumps(plan,indent=2)+'\n');payload.write_bytes(data)
 print('movie plan',match,rn,plan,flush=True)
 return old,prefix,plan,data

def crowd_capacity(match):
 return (131072-max(movie_plan(match,rn)[2]['end'] for rn in (2,3)))&~511

def build_one(match,rn,cw):
 old,prefix,plan,data=movie_plan(match,rn)
 key=hashlib.sha256(Path(__file__).read_bytes()+(R/'tools/probe_resident_round_returns.py').read_bytes()+old+cw).hexdigest()
 path=B/f'm{match:02}-r{rn}.DAT';meta_path=path.with_suffix('.json')
 if path.exists() and meta_path.exists() and json.loads(meta_path.read_text()).get('key')==key:return path.read_bytes()
 start=plan['start'];history=plan['history'];end=plan['end'];window=plan['window']
 source=131072-len(cw)
 assert end<=source,(match,rn,end,source)
 raw=bytearray(131072);raw[:len(prefix)]=prefix;raw[start:start+len(data)]=data
 raw[source:]=cw
 raw[260:264]=b'DBR4'
 struct.pack_into('<I',raw,4,len(raw));struct.pack_into('<H',raw,256,start)
 cursor=history+(-plan['stream'])%window
 struct.pack_into('<H',raw,258,history);struct.pack_into('<H',raw,264,cursor)
 struct.pack_into('<H',raw,266,window);raw[268]=0
 struct.pack_into('<H',raw,270,plan['stream']//256)
 path.write_bytes(raw)
 meta=dict(key=key,match=match,round=rn,bytes=len(raw),events=plan['stream'],packed=len(data),window=window,
  history=history,history_end=end,crowd_source=source-65536,crowd_bytes=len(cw),
  crowd_resident=True,history_cursor=cursor,slack=source-end)
 meta_path.write_text(json.dumps(meta,indent=2)+'\n');print(meta,flush=True)
 return bytes(raw)

def ensure_assets(folder):
 B.mkdir(exist_ok=True)
 return {(m,rn):build_one(m,rn,(folder/f'CW{m:02}.DAT').read_bytes()) for m in range(14) for rn in (2,3)}

if __name__=='__main__':ensure_assets(R/'default/crowd-playable')
