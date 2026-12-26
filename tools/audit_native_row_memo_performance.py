#!/usr/bin/env python3
"""Compare identical complete fields with the previous valid renderer."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    out=ROOT/'build/native-row-memo-performance-v105.json';out.write_text('{"passed":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(ROOT/path));assert d['passed'],path
        for p,h in d['source_bindings'].items():bind(p,h)
        return d
    def key(c):return tuple(c[k] for k in ('match','tired','snapshot_file','snapshot','warm','buffer','wide','capacity'))
    comparisons=[]
    for cc in ('avr','gcc16'):
        for suite in ('roster','referee'):
            old=report(f'build/native-table-byte-{suite}-{cc}-v102/validation.json')
            new=report(f'build/native-row-memo-renderer-{suite}-{cc}-v105/validation.json')
            reference={key(c):c for c in old['fields_tested']};cases=[]
            for c in new['fields_tested']:
                if c['evicted']:continue
                p=reference[key(c)]
                assert c['semantic_sha256']==p['semantic_sha256'] and c['command_sha256']==p['command_sha256'] and c['field']==p['field'],(cc,suite,key(c))
                cases.append(dict(match=c['match'],tired=c['tired'],snapshot=c['snapshot'],warm=c['warm'],previous_clocks=p['prepare_clocks'],current_clocks=c['prepare_clocks'],delta=c['prepare_clocks']-p['prepare_clocks']))
            assert len(cases)==len(reference)
            summary={}
            for warm in (False,True):
                selected=[c for c in cases if c['warm']==warm];deltas=[c['delta'] for c in selected]
                summary['warm' if warm else 'cold']=dict(fields=len(selected),faster=sum(d<0 for d in deltas),equal=sum(d==0 for d in deltas),slower=sum(d>0 for d in deltas),minimum_delta=min(deltas),maximum_delta=max(deltas))
            comparisons.append(dict(compiler=cc,suite=suite,summary=summary,cases=cases))
            print('COMPARED previous exact fields',cc,suite,summary,flush=True)
    bind(Path(__file__))
    out.write_text(json.dumps(dict(passed=True,audit_only=True,ship_eligible=False,complete_fields_equal_previous_semantics_commands_and_metadata=True,
        timing_gate_proved=False,comparisons=comparisons,source_bindings=bindings),indent=2)+'\n')
if __name__=='__main__':main()
