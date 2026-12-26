#!/usr/bin/env python3
"""Repack exact22-byte source records as zero-trimmed shared literal spans.

TR47 is a foreground/cache codec, not the old fixed-clock pixel source ABI.
It retains every normal/tired record and an explicit original-address mapping.
Existing PN45 images are never overwritten or made runnable by this tool.
"""
import argparse,hashlib,json,struct
from pathlib import Path
R=Path(__file__).resolve().parents[1]


def span(record):
 first=next((i for i,v in enumerate(record) if v),22)
 last=next((i+1 for i in range(21,-1,-1) if record[i]),first)
 return first,record[first:last]


def pack_spans(values):
 values=sorted(set(values)-{b''},key=lambda v:(-len(v),v));all_values=set(values);contained=set()
 for raw in values:
  for n in range(1,len(raw)):
   for at in range(len(raw)-n+1):
    v=raw[at:at+n]
    if v in all_values:contained.add(v)
 records=[v for v in values if v not in contained];chains={i:v for i,v in enumerate(records)}
 for overlap in range(21,0,-1):
  heads={}
  for i,raw in chains.items():
   if len(raw)>=overlap:heads.setdefault(raw[:overlap],[]).append(i)
  for i in list(chains):
   if i not in chains or len(chains[i])<overlap:continue
   raw=chains[i];j=next((j for j in heads.get(raw[-overlap:],[]) if j in chains and j!=i),None)
   if j is not None:chains[i]=raw+chains.pop(j)[overlap:]
 pool=b''.join(chains.values());offsets={b'':0}
 for v in values:
  at=pool.find(v);assert at>=0;offsets[v]=at
 return pool,offsets


def restore(blob,row):
 magic,count,index,pool,end=struct.unpack_from('<4s4H',blob)
 assert magic==b'TR47' and index==12 and pool==12+3*count and len(blob)==end and row<count
 offset,code=struct.unpack_from('<HB',blob,12+3*row);assert code<=253
 prefix=22;length=0
 if code!=253:
  n=22;prefix=0
  while code>=n:code-=n;n-=1;prefix+=1
  length=code+1
 else:assert offset==0
 assert offset+length<=end-pool
 return bytes(prefix)+blob[pool+offset:pool+offset+length]+bytes(22-prefix-length)


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
 def bind(path):
  raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
 manifest=json.loads(bind(a.layouts/'validation.json'));assert manifest['passed'];cases=[]
 for match in range(14):
  image=bind(a.layouts/f'fight-{match:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));assert hashlib.sha256(image).hexdigest()==layout['sha256']
  source=json.loads(bind(a.layouts/f'rows-{match:02}.json'));addresses=sorted({row[k] for row in source for k in ('normal','tired')});original={at:image[at:at+22] for at in addresses};records=sorted(set(original.values()));ids={v:i for i,v in enumerate(records)}
  assert all(len(v)==22 for v in records)
  trimmed=[span(r) for r in records];pool,offsets=pack_spans(v for _,v in trimmed);directory=bytearray()
  for prefix,v in trimmed:
   code=253 if not v else prefix*(45-prefix)//2+len(v)-1
   assert 0<=code<=253 and offsets[v]<65536
   directory+=struct.pack('<HB',offsets[v],code)
  end=12+len(directory)+len(pool);assert end<65536
  blob=struct.pack('<4s4H',b'TR47',len(records),12,12+len(directory),end)+directory+pool
  assert all(restore(blob,ids[raw])==raw for raw in records)
  mapping={str(at):ids[raw] for at,raw in original.items()}
  rows=[dict(row,normal_id=mapping[str(row['normal'])],tired_id=mapping[str(row['tired'])]) for row in source]
  old=sum(r['bytes'] for r in layout['regions'] if r['name'].startswith('row_pool_'))
  path=a.output/f'packets-{match:02}.bin';path.write_bytes(blob);bind(path)
  path=a.output/f'address-map-{match:02}.json';path.write_text(json.dumps(mapping)+'\n');bind(path)
  path=a.output/f'rows-{match:02}.json';path.write_text(json.dumps(rows)+'\n');bind(path)
  item=dict(match=match,records=len(records),original_physical_addresses=len(addresses),old_pool_bytes=old,directory_bytes=len(directory),literal_pool_bytes=len(pool),encoded_bytes=len(blob),saved_bytes=old-len(blob),all_records_byte_exact=True,sha256=hashlib.sha256(blob).hexdigest());cases.append(item);print(json.dumps(item),flush=True)
 bind(Path(__file__))
 report=dict(passed=True,format='TR47',component_only=True,runtime_integrated=False,ship_eligible=False,allocated=False,all14_normal_tired_records_retained=True,minimum_saved_bytes=min(c['saved_bytes'] for c in cases),cases=cases,source_bindings=bindings)
 (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
