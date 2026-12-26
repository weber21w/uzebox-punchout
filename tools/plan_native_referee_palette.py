#!/usr/bin/env python3
"""Search complete referee source rows using actual shared-red constraints."""
import argparse,hashlib,json,sys
from pathlib import Path
from native_referee_palette import resident,options,search,solve_milp
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--matches',type=int,nargs='+',default=list(range(14)));p.add_argument('--attempts',type=int,default=128)
    p.add_argument('--milp',action='store_true')
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-compressed-seed-allocated-v75')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        bindings[str(path.resolve())]=actual;return raw
    folder=ROOT/'build/native-referee-representation-audit-v74';prior=json.loads(bind(folder/'validation.json'));assert prior['passed']
    for path,h in prior['source_bindings'].items():bind(Path(path),h)
    models=[m for m in json.loads(bind(folder/'models.json')) if not m['exact_font_plus_bridge_fits']]
    allocation=json.loads(bind(a.layouts/'validation.json'));assert allocation['passed']
    for path,h in allocation['source_bindings'].items():bind(Path(path),h)
    results=[]
    for match in a.matches:
        data=resident(a.layouts,match)
        for ext in ('bin','json'):bind(a.layouts/f'fight-{match:02}.{ext}')
        opts=options(models,data['blue']);result=search(data,opts,attempts=a.attempts)
        print('SEARCH shared-red referee',match,result,flush=True)
        if not result['feasible']:
            result=search(data,opts,mode='recode',attempts=a.attempts)
            print('SEARCH full-palette referee',match,result,flush=True)
        if not result['feasible'] and a.milp:
            sys.path.insert(0,str(ROOT/'build/referee-solver-libs'))
            result=solve_milp(data,opts)
            print('MILP full-palette referee',match,result,flush=True)
        item=dict(match=match,**result);results.append(item)
        (a.output/f'plan-{match:02}.json').write_text(json.dumps(item,indent=2)+'\n');bind(a.output/f'plan-{match:02}.json')
    for path in (Path(__file__),ROOT/'tools/native_referee_palette.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,audit_only=True,runtime_integrated=False,ship_eligible=False,
        all_requested_plans_feasible=all(r['feasible'] for r in results),cases=results,
        source_geometry_exact=True,crowd_and_body_shared_red_constraints=True,actual_images_written=False,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
