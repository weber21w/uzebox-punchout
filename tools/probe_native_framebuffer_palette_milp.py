#!/usr/bin/env python3
"""Bound the lossless triplet alphabet; only palette variables are integer."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from scipy.optimize import milp,Bounds,LinearConstraint
from scipy.sparse import coo_matrix
from probe_native_framebuffer_phase import options

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--match',type=int,default=0);p.add_argument('--seconds',type=float,default=45);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 source=json.loads((a.source/'validation.json').read_text());assert source['passed'];case=source['cases'][a.match];blue=case['blue'];raw=(a.source/f'paired-rows-{a.match:02}.bin').read_bytes();rows=[raw[i:i+448] for i in range(0,len(raw),448)]
 groups=set(tuple(sorted({frozenset(c) for c in options(r,blue)},key=lambda c:(len(c),sorted(c)))) for r in rows);allcolors=sorted(set().union(*(c for g in groups for c in g)));forced=set()
 while True:
  previous=len(forced)
  for g in groups:forced.update(set.intersection(*(set(c) for c in g)))
  reduced=set()
  for g in groups:
   choices={c-frozenset(forced) for c in g}
   if frozenset() in choices:continue
   choices={c for c in choices if not any(other<c for other in choices)}
   reduced.add(tuple(sorted(choices,key=lambda c:(len(c),sorted(c)))))
  groups=reduced
  if len(forced)==previous:break
 colors=sorted(set().union(*(c for g in groups for c in g)));ids={c:i for i,c in enumerate(colors)};groups=sorted(groups,key=lambda g:[sorted(c) for c in g]);base=len(colors);variables=base+sum(map(len,groups));ii=[];jj=[];vv=[];lo=[];hi=[];var=base
 for g in groups:
  row=len(lo);lo.append(1);hi.append(np.inf)
  for choice in g:
   ii.append(row);jj.append(var);vv.append(1)
   for color in choice:
    ii.extend([len(lo)]*2);jj.extend([var,ids[color]]);vv.extend([1,-1]);lo.append(-np.inf);hi.append(0)
   var+=1
 matrix=coo_matrix((np.asarray(vv,dtype=float),(ii,jj)),shape=(len(lo),variables)).tocsc();integrality=np.zeros(variables);integrality[:base]=1;cost=np.zeros(variables);cost[:base]=1
 print('MILP',len(rows),'rows',len(groups),'constraints groups',len(forced),'forced',base,'binary',variables-base,'continuous',len(lo),'inequalities',flush=True)
 result=milp(cost,integrality=integrality,bounds=Bounds(np.zeros(variables),np.ones(variables)),constraints=LinearConstraint(matrix,np.asarray(lo),np.asarray(hi)),options=dict(time_limit=a.seconds,mip_rel_gap=0))
 chosen=set(forced)
 if result.x is not None:chosen.update(c for c,i in ids.items() if result.x[i]>.5)
 valid=result.x is not None and all(any(set(c)<=chosen for c in options(row,blue)) for row in rows)
 certificate=sorted(chosen) if valid else []
 if valid:(a.output/'palette.json').write_text(json.dumps(certificate)+'\n')
 bindings={str(p.resolve()):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(__file__).with_name('probe_native_framebuffer_phase.py'),a.source/'validation.json',a.source/f'paired-rows-{a.match:02}.bin']}
 report=dict(passed=True,probe_only=True,match=a.match,rows=len(rows),forced_colors=len(forced),status=int(result.status),message=result.message,incumbent_palette_size=len(certificate) if valid else None,incumbent_verified=valid,lower_bound=(float(result.mip_dual_bound)+len(forced)) if getattr(result,'mip_dual_bound',None) is not None else None,optimal=result.status==0,fits_256=valid and len(certificate)<=256,whole_bout_pacing_verified=False,source_bindings=bindings)
 (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2),flush=True)
if __name__=='__main__':main()
