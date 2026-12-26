#!/usr/bin/env python3
"""Measure a full-frame triplet renderer's code alphabet without changing art.

Observes the unchanged independent row pixel oracle while the current C/SPI
lookup verifier runs. Paired normal/tired pixels distinguish Mac's mutable
black from an identical opponent color. Counts all three grid alignments.
A fitting alphabet alone does not prove framebuffer RAM/pacing or live art.
"""
import argparse,hashlib,json,sys
from collections import defaultdict
from pathlib import Path
import test_native_row_c_lookup as backend
R=Path(__file__).resolve().parents[1]

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
 normal={};codes=defaultdict(set);rgb=defaultdict(set);samples=defaultdict(int);patterns=defaultdict(set);normal_returns=tired_returns=0
 def observe(frame,event,value):
  nonlocal normal_returns,tired_returns
  if event!='return' or frame.f_code.co_name!='reference' or Path(frame.f_code.co_filename).name!='test_native_row_packed.py':return
  assert isinstance(value,bytes) and len(value)==224
  loc=frame.f_locals;match=frame.f_back.f_locals['match'];key=(match,id(loc['plan']),loc['fg'],loc['fine'],loc['scroll']);blue=loc['blue']
  if not loc['tired']:
   normal[key]=value;normal_returns+=1;return
  tired_returns+=1;other=normal.pop(key);samples[match]+=1;patterns[match].add(other+value)
  # (normal,tired) is the semantic color. This preserves both observed modes
  # with a common code assignment and distinct RGB tables.
  pixels=[(blue,blue)]*8+list(zip(other,value))+[(blue,blue)]*10
  for phase in (0,1,2):
   line=pixels[phase:phase+240]
   triples=set(zip(line[0::3],line[1::3],line[2::3]));codes[match].update(triples)
   rgb[match,False].update(tuple(c[0] for c in t) for t in triples);rgb[match,True].update(tuple(c[1] for c in t) for t in triples)
 argv=['test_native_row_c_lookup.py','--layouts',str(R/'build/native-row-linear-allocated-v45'),'--packed',str(R/'build/native-row-linear-v45'),'--lto','--output',str(out/'lookup')]
 old=sys.argv;sys.argv=argv;sys.setprofile(observe)
 try:backend.main()
 finally:sys.setprofile(None);sys.argv=old
 assert not normal and normal_returns==tired_returns and set(samples)==set(range(14))
 checks=json.loads((out/'lookup/validation.json').read_text());assert checks['passed']
 cases=[]
 for match in range(14):
  ordered=sorted(codes[match]);cases.append(dict(match=match,paired_rows=samples[match],semantic_triplets=len(ordered),normal_rgb_triplets=len(rgb[match,False]),tired_rgb_triplets=len(rgb[match,True]),fits_256=len(ordered)<=256,over=max(0,len(ordered)-256)))
  (out/f'triplets-{match:02}.json').write_text(json.dumps(ordered)+'\n')
  path=out/f'paired-rows-{match:02}.bin';path.write_bytes(b''.join(sorted(patterns[match])))
  cases[-1]['unique_paired_rows']=len(patterns[match]);cases[-1]['blue']=ordered[0][0][0] if False else (R/'build/native-row-linear-allocated-v45'/f'fight-{match:02}.bin').read_bytes()[32816]
 bindings={str(Path(__file__).resolve()):hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),str((out/'lookup/validation.json').resolve()):hashlib.sha256((out/'lookup/validation.json').read_bytes()).hexdigest()}
 for match in range(14):
  path=out/f'triplets-{match:02}.json';bindings[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
  path=out/f'paired-rows-{match:02}.bin';bindings[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
 report=dict(passed=True,probe_only=True,runtime_integrated=False,ship_eligible=False,source_pixels_unchanged=True,paired_rows=sum(samples.values()),all_three_grid_phases=True,common_normal_tired_code_assignment=True,all14_fit_alphabet=all(c['fits_256'] for c in cases),framebuffer_RAM_verified=False,whole_bout_pacing_verified=False,full_native_foreground_verified=False,cases=cases,source_bindings=bindings)
 (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(cases,indent=2),flush=True)
if __name__=='__main__':main()
