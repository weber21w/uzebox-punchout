#!/usr/bin/env python3
"""Audit known native SPI costs against the old validated atlas layout.

This is NOT an allocator or a claim that dispatch metadata fits. It retains all
old VM/crowd/audio/pose storage, adds native pages/init/command growth and sizes
palette patches exactly. Reclaiming old Mac/font storage is conditional on the
native frontend replacing every consumer; new dispatch metadata is still unknown.
"""
import argparse,hashlib,json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--codecs',type=Path,nargs='+',required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    by_match={};bindings={};cases=[]
    def read(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    for directory in a.codecs:
        manifest=json.loads(read(directory/'validation.json'));assert manifest['passed']
        for case in manifest['cases']:
            assert case['match'] not in by_match;by_match[case['match']]=(directory,case)
    assert set(by_match)==set(range(14))
    for match,(directory,codec) in sorted(by_match.items()):
        old=json.loads(read(ROOT/f'build/128k-triplet-atlas/fight-{match:02}.json'))
        folder=directory/f'fight-{match:02}';normal=read(folder/'tables-normal.bin');tired=read(folder/'tables-tired.bin')
        pool=read(folder/'rows.bin');assert len(pool)==codec['row_pool_bytes']
        patch_count=sum(x!=y for x,y in zip(normal,tired));assert all(x==0 and y==134 for x,y in zip(normal,tired) if x!=y)
        native=read(ROOT/f'build/native-fight-data-v25/m{match:02}.bin')
        initial=read(ROOT/f'build/native-match-initializers-v31/init-{match:02}.bin')
        costs=dict(old_atlas_allocated=old['used_bytes'],row_pool_delta=len(pool)-old['row_pool_bytes'],
            native_rom_pages_and_map=len(native),native_first_round_initializer=len(initial),
            nine_byte_command_growth=2*(152*9-1024),palette_mode_patch=2+patch_count*2)
        retained=sum(costs.values());conditional_reclaim=12288+(22352-19024)
        cases.append(dict(match=match,known_costs=costs,palette_cells_changed=patch_count,
            retained_legacy_total=retained,retained_legacy_over=max(0,retained-131072),
            conditional_old_mac_and_font_reclaim=conditional_reclaim,
            after_conditional_reclaim=retained-conditional_reclaim,
            headroom_before_unmeasured_dispatch_metadata=131072-retained+conditional_reclaim))
    for name,digest in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    report=dict(audit_complete=True,allocator_implemented=False,runtime_integrated=False,
        capacity=131072,native_dispatch_metadata_bytes=None,round_two_three_initializers_allocated=False,
        conditional_reclaim_verified=False,baseline_layout='build/128k-triplet-atlas',cases=cases,
        source_bindings=bindings,tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (a.output/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(cases=[{k:c[k] for k in ('match','retained_legacy_over','headroom_before_unmeasured_dispatch_metadata')} for c in cases])))
if __name__=='__main__':main()
