#!/usr/bin/env python3
"""Execute every valid10..250 command-batch capacity through the real plan."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True);bindings={};cases=[]
    (args.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or digest==expected,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    for capacity in range(10,251,10):
        folder=args.output/f'capacity-{capacity:03}'
        with (args.output/f'capacity-{capacity:03}.log').open('w') as log:
            subprocess.run([sys.executable,str(ROOT/'tools/test_native_fight_plan_batch_bounds.py'),
                '--prepared',str(args.prepared),'--output',str(folder),
                '--matches','11','--colors','0','--capacity',str(capacity),'--faults'],stdout=log,stderr=subprocess.STDOUT,check=True)
        value=json.loads(bind(folder/'validation.json'));assert value['passed']
        for path,digest in value['source_bindings'].items():bind(path,digest)
        assert value['fields']==2 and value['matching_rows']==288 and len(value['transfer_faults'])==14
        cases.append(dict(capacity=capacity,fields=value['fields'],maximum_stack_bytes=value['maximum_stack_bytes'],fields_tested=value['fields_tested']))
        print('PASS plan batch capacity',capacity,flush=True)
    bind(Path(__file__))
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,ship_eligible=False,capacities=list(range(10,251,10)),
        fields=50,matching_rows=7200,configured_batch_tail_canaries=True,
        transfer_namespace_and_init_faults=350,cases=cases,source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
