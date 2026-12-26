#!/usr/bin/env python3
"""Compare full paired preparations with v106 without implying a deadline pass."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    bindings={};summaries=[]
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(ROOT/path));assert d['passed'],path
        for p,h in d['source_bindings'].items():bind(p,h)
        return d
    for cc in ('avr','gcc16'):
        fields=[]
        for suite in ('roster','referee'):
            old=report(f'build/native-paired-renderer-{suite}-{cc}-v106/validation.json')
            new=report(f'build/native-lookup-paired-{suite}-{cc}-v108/validation.json')
            assert new['fields']==old['fields'] and new['matching_rows']==old['matching_rows']
            for a,b in zip(new['fields_tested'],old['fields_tested']):
                for key in ('match','tired','snapshot_file','snapshot','warm','source_pool_warm','buffer','wide','capacity','command_sha256','semantic_sha256','field','SPI_traffic'):assert a[key]==b[key],(cc,suite,key,a['match'])
                fields.append(dict(suite=suite,match=a['match'],tired=a['tired'],snapshot=a['snapshot'],buffer=a['buffer'],warm=a['source_pool_warm'],previous_clocks=b['prepare_clocks'],clocks=a['prepare_clocks'],clocks_saved=b['prepare_clocks']-a['prepare_clocks']))
        assert len(fields)==128
        summaries.append(dict(compiler=cc,fields=fields,all_commands_semantics_field_and_SPI_traffic_unchanged=True,minimum_clocks_saved=min(c['clocks_saved'] for c in fields),maximum_clocks_saved=max(c['clocks_saved'] for c in fields),improved_fields=sum(c['clocks_saved']>0 for c in fields),regressed_fields=sum(c['clocks_saved']<0 for c in fields),unchanged_fields=sum(c['clocks_saved']==0 for c in fields),all_preparations_within_124440=all(c['clocks']<=124440 for c in fields)))
    bind(Path(__file__))
    output=ROOT/'build/native-lookup-performance-v108.json';output.write_text(json.dumps(dict(passed=True,component_only=True,ship_eligible=False,whole_bout_pacing_verified=False,cases=summaries,source_bindings=bindings),indent=2)+'\n')
    for c in summaries:print('MEASURED lookup pipeline',c['compiler'],'improved',c['improved_fields'],'regressed',c['regressed_fields'],'saved range',c['minimum_clocks_saved'],c['maximum_clocks_saved'],flush=True)
if __name__=='__main__':main()
