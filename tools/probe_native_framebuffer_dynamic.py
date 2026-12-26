#!/usr/bin/env python3
"""Certify lossless rows with a fixed240-triplet palette and sparse row slots.

Local semantic colors preserve normal/tired distinctions. Three grid phases
are available; uncommon triplets occupy slots240..255 and carry literal local
color keys. This measures patch demand, not a working timed renderer.
"""
import argparse,hashlib,json
from collections import Counter
from pathlib import Path
from probe_native_framebuffer_phase import options

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={};cases=[]
 def bind(path):
  raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
 source=json.loads(bind(a.source/'validation.json'));assert source['passed']
 for file,h in source['source_bindings'].items():assert hashlib.sha256(bind(Path(file))).hexdigest()==h
 for case in source['cases']:
  match=case['match'];blue=case['blue'];raw=bind(a.source/f'paired-rows-{match:02}.bin');rows=[raw[i:i+448] for i in range(0,len(raw),448)];alltriples=[tuple(tuple(c) for c in t) for t in json.loads(bind(a.source/f'triplets-{match:02}.json'))];ids={t:i for i,t in enumerate(alltriples)};colors=sorted({c for t in alltriples for c in t});color_ids={c:i for i,c in enumerate(colors)};blank=ids[((blue,blue),)*3]
  triples=[[tuple(ids[t] for t in choice) for choice in options(row,blue)] for row in rows];sets=[[frozenset(t) for t in row] for row in triples];weights=Counter(c for row in sets for choice in row for c in choice)
  base={blank,*[c for c,_ in weights.most_common(239)]};best_base=base;best=None
  for iteration in range(24):
   choices=[min(range(3),key=lambda i:(len(row[i]-base),i)) for row in sets];missing=[len(row[i]-base) for row,i in zip(sets,choices)];score=(max(missing),sum(missing))
   if best is None or score<best:best=score;best_base=set(base)
   weights=Counter()
   for row,phase,n in zip(sets,choices,missing):weights.update({c:1+(max(0,n-3)*8) for c in row[phase]})
   new={blank,*[c for c,_ in weights.most_common(239)]}
   if new==base:break
   base=new
  base=best_base;base_order=[blank,*sorted(base-{blank})];base_ids={c:i for i,c in enumerate(base_order)};counts=Counter();data=bytearray();total=0
  assert len(colors)<=16,('Local semantic colors need more than four bits',match,len(colors))
  for row,seqs,rowsets in zip(rows,triples,sets):
   phase=min(range(3),key=lambda i:(len(rowsets[i]-base),i));rare=sorted(rowsets[phase]-base);n=len(rare);assert n<=16
   mapping=dict(base_ids);mapping.update({c:240+i for i,c in enumerate(rare)})
   keys=[sum(color_ids[c]<<(4*k) for k,c in enumerate(alltriples[cid])) for cid in rare]
   packet=bytes((phase|(n<<2),))+b''.join(k.to_bytes(2,'little') for k in keys)+bytes(mapping[c] for c in seqs[phase]);assert len(packet)==81+2*n
   local={i:alltriples[c] for c,i in base_ids.items()};local.update({240+i:tuple(colors[(key>>(4*k))&15] for k in range(3)) for i,key in enumerate(keys)})
   decoded=[(blue,blue)]*phase+[c for code in packet[1+2*n:] for c in local[code]];decoded=decoded[:240]
   assert decoded==[(blue,blue)]*8+list(zip(row[:224],row[224:]))+[(blue,blue)]*8
   data+=packet;counts[n]+=1;total+=len(packet)
  path=a.output/f'rows-{match:02}.bin';path.write_bytes(data);bind(path)
  path=a.output/f'palette-{match:02}.json';path.write_text(json.dumps(dict(colors=colors,fixed_triplets=[alltriples[c] for c in base_order]))+'\n');bind(path)
  item=dict(match=match,rows=len(rows),fixed_triplets=len(base),semantic_colors=len(colors),maximum_row_palette_triplets=max(counts),row_patch_histogram=dict(counts),maximum_packet_bytes=81+2*max(counts),mean_packet_bytes=total/len(rows),all_rows_pixel_exact=True,normal_and_tired_preserved=True)
  cases.append(item);print(json.dumps(item),flush=True)
 bind(Path(__file__));bind(Path(__file__).with_name('probe_native_framebuffer_phase.py'))
 report=dict(passed=True,probe_only=True,runtime_integrated=False,ship_eligible=False,all_input_rows_roundtripped=True,scanline_patch_timing_verified=False,framebuffer_memory_allocated=False,whole_bout_pacing_verified=False,full_native_foreground_verified=False,cases=cases,source_bindings=bindings)
 (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
