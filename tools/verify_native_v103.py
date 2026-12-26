#!/usr/bin/env python3
"""Bind complete retained-display coverage and semantic invalidation evidence."""
import hashlib
import json
from pathlib import Path
import zlib
ROOT=Path(__file__).resolve().parents[1]


def main():
    output=ROOT/'build/native-motion-verification-v103.json';output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(path));assert d['passed'],path
        for path,h in d['source_bindings'].items():bind(path,h)
        return d
    prior=report(ROOT/'build/native-motion-verification-v102.json');assert not prior['goal_complete'] and not prior['ship_eligible']
    reuse=report(ROOT/'build/native-display-reuse-v103/validation.json');mask=report(ROOT/'build/native-row-invalidation-v103/validation.json')
    assert reuse['audit_only'] and reuse['all_rows_resolved'] and reuse['original_ROM_captured_inputs']
    assert not reuse['fresh_ROM_execution'] and not reuse['actual_AVR_execution'] and not reuse['source_cache_lifetime_proved']
    assert not reuse['pixel_equivalence_proved'] and not reuse['timing_gate_proved'] and not reuse['ship_eligible']
    assert reuse['totals']==dict(unique_snapshots=7806,updates=14336,accepted_rows=2248128,unresolved_rows=0,
        complete_native_input_repeats=9068,comparable_row_transitions=4120704,same_semantic_rows=3298376,full_semantic_field_repeats=18556)
    assert reuse['result_sha256']=='27b5b93dad3cc1a4fcea730565aeb3696f8943df2d115fe0095e076a73ccbe7a'
    assert mask['audit_only'] and mask['original_ROM_captured_inputs'] and not mask['production_row_cache_implemented']
    assert not mask['actual_AVR_execution'] and not mask['source_cache_lifetime_proved'] and not mask['epoch_failure_protocol_proved'] and not mask['timing_gate_proved']
    assert mask['totals']==dict(transitions=14308,dirty_rows_per_color=561178,clean_rows_per_color=1499174,
        checked_row_transitions=4120704,proven_clean_rows=2998348,conservatively_dirty_but_equal_rows=300028)
    assert mask['result_sha256']=='b090c6a2d4374f12a9ad8a5a13cf99175da2ba3b0dec2c64939569a4aae6cd78'
    assert len(reuse['cases'])==len(mask['cases'])==28
    for r,m in zip(reuse['cases'],mask['cases']):
        assert (r['match'],r['profile'])==(m['match'],m['profile']) and not r['unresolved_rows']
        assert m['proven_clean_rows']<=r['same_semantic_rows'] and m['checked_row_transitions']==r['comparable_row_transitions']
        raw=zlib.decompress(bind(ROOT/'build/native-row-invalidation-v103'/f"m{m['match']:02}-{m['profile']}.mask.z"))
        assert len(raw)==m['transitions']*18 and sum(b.bit_count() for b in raw)==m['dirty_rows_per_color']
    bind(ROOT/'docs/native_semantic_row_memo_audit.md');bind(Path(__file__))
    bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(prior);result.update(passed=True,previous_checkpoint='native-motion-verification-v102.json',previous_goal_turn='progress',current_goal_turn='progress',
        all_retained_display_rows_resolved_by_host_oracle=True,retained_display_rows=2248128,semantic_row_transitions=4120704,
        conservative_clean_row_transitions=2998348,production_row_cache_implemented=False,new_release=False,goal_complete=False,ship_eligible=False,
        semantic_row_reuse_audit=reuse['totals'],row_invalidation_audit=mask['totals'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('VERIFIED v103:',len(bindings),'bindings; retained displays/mask reference PASS; goal ACTIVE / INCOMPLETE')

if __name__=='__main__':main()
