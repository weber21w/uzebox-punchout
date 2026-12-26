#!/usr/bin/env python3
"""Check FG64 candidate semantics and aggregate SPI-byte cost, without allocation."""
import argparse,hashlib,json
from pathlib import Path
from build_native_foreground_index import lookup as original_lookup
from native_foreground_predecoded import compile_index,lookup,select
from test_native_foreground_index import result

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('index','layouts','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    layout_report=json.loads(bind(a.layouts/'validation.json'));assert layout_report['passed']
    index_report=json.loads(bind(a.index/'validation.json'));assert index_report['passed']
    cases=[];queries=0;groups_total=0
    for m in range(14):
        image=bind(a.layouts/f'fight-{m:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{m:02}.json'))
        old=bind(a.index/f'index-{m:02}.bin');groups=json.loads(bind(a.index/f'groups-{m:02}.json'))
        zero=int.from_bytes(image[32792:32796],'little')
        candidate,stats=compile_index(old,zero)
        path=a.output/f'index-{m:02}.bin';path.write_bytes(candidate);bind(path)
        for group in groups:
            key=bytes.fromhex(group['key']);plans=original_lookup(old,key);wire=lookup(candidate,key);assert wire is not None
            for anchor in range(9,240):
                for fine in range(8):
                    assert select(wire,anchor,zero,fine)==result(plans[fine],anchor,zero),(m,key.hex(),anchor,fine)
                    queries+=1
            groups_total+=1
        free=layout['free_bytes']-stats['delta'];assert free>=0
        row=dict(match=m,groups=len(groups),aggregate_free_bytes_after_swap=free,
            aggregate_free_after_second_3456byte_cache=free-3456,**stats);cases.append(row)
        print('PASS predecoded vector candidate',m,'delta',stats['delta'],'aggregate free',free,flush=True)
    for path in (Path(__file__),ROOT/'tools/native_foreground_predecoded.py',ROOT/'tools/build_native_foreground_index.py',ROOT/'tools/test_native_foreground_index.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    report=dict(passed=True,candidate_only=True,runtime_integrated=False,ship_eligible=False,
        format='FG64',vector_bytes=25,profiles=14,groups=groups_total,selection_equivalences=queries,
        all_legal_anchor_values_checked=True,all_eight_fine_rows_checked=True,
        keys_and_hash_chains_unchanged=True,whole_SPI_image_allocation_verified=False,
        AVR_decoder_implemented=False,CPU_savings_verified=False,graphics_assets_changed=False,
        minimum_aggregate_free_bytes=min(c['aggregate_free_bytes_after_swap'] for c in cases),
        minimum_aggregate_free_after_second_cache=min(c['aggregate_free_after_second_3456byte_cache'] for c in cases),
        cases=cases,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
