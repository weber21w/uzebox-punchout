#!/usr/bin/env python3
"""Compare every real CF01 field with previous full paired output and cost."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    bindings={};fields=[]
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(ROOT/path));assert d['passed'],path
        for p,h in d['source_bindings'].items():bind(p,h)
        return d
    for suite,n in (('roster',112),('referee',16)):
        old=report(f'build/native-lookup-paired-{suite}-gcc16-v108/validation.json');new=report(f'build/native-field-reuse-{suite}-gcc16-v109/validation.json')
        assert new['fields']==old['fields']==n and new['whole_field_reuse_integrated']
        assert new['produced_rows']==new['cached_rows']==n//2*144
        assert len(new['whole_field_reuse_faults'])==12 and len(new['recovery_preparations'])==3
        for a,b in zip(new['fields_tested'],old['fields_tested']):
            for key in ('match','tired','snapshot_file','snapshot','warm','source_pool_warm','buffer','wide','capacity','command_sha256','semantic_sha256','field'):assert a[key]==b[key],(suite,key,a['match'])
            if a['cached_field']:assert not a['SPI_traffic']['payload_writes'] and a['prepare_clocks']<124440
            fields.append(dict(suite=suite,match=a['match'],tired=a['tired'],snapshot=a['snapshot'],buffer=a['buffer'],cached=a['cached_field'],previous_clocks=b['prepare_clocks'],clocks=a['prepare_clocks'],clocks_saved=b['prepare_clocks']-a['prepare_clocks'],SPI_traffic=a['SPI_traffic']))
    hits=[c for c in fields if c['cached']];misses=[c for c in fields if not c['cached']]
    assert len(fields)==128 and len(hits)==len(misses)==64
    for p in (Path(__file__),ROOT/'tools/test_native_field_reuse_renderer.py',ROOT/'tools/native_field_reuse_renderer_faults.py'):bind(p)
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler='gcc16',commands_semantics_and_field_match_v108=True,fields=fields,cache_hits=64,producer_preparations=64,hit_min_clocks=min(c['clocks'] for c in hits),hit_max_clocks=max(c['clocks'] for c in hits),hit_min_clocks_saved=min(c['clocks_saved'] for c in hits),hit_max_clocks_saved=max(c['clocks_saved'] for c in hits),all_hits_below_124440=True,all_hits_zero_SPI_writes=True,miss_min_clocks=min(c['clocks'] for c in misses),miss_max_clocks=max(c['clocks'] for c in misses),miss_min_extra_clocks=min(-c['clocks_saved'] for c in misses),miss_max_extra_clocks=max(-c['clocks_saved'] for c in misses),all_misses_slower=all(c['clocks_saved']<0 for c in misses),changing_input_sequence_verified=False,field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (ROOT/'build/native-field-reuse-performance-v109.json').write_text(json.dumps(result,indent=2)+'\n')
    print('MEASURED real CF01',len(hits),'hits',result['hit_min_clocks'],result['hit_max_clocks'],'zero SPI writes;',len(misses),'misses',result['miss_min_clocks'],result['miss_max_clocks'],'slower',result['all_misses_slower'],flush=True)
if __name__=='__main__':main()
