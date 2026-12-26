#!/usr/bin/env python3
"""Bind sparse-loop equivalence and live skip IRQ rejection; retain full goal."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-sparse-verification-v119.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path),actual)==actual,path;bindings[str(path)]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for p,h in v['source_bindings'].items():
            if p not in bindings:bind(p,h)
            else:assert bindings[p]==h,p
        return v
    prior=report(ROOT/'build/native-guard-verification-v118.json');results=[];digests=[]
    def key(c):return tuple(c[k] for k in ('family','match','snapshot_file','snapshot','tired','buffer','wide'))
    def bounds(v):return [min(v),max(v)]
    for cc,count,flash,recoveries in (('avr',5,62854,9),('gcc16',20,62128,36)):
        build=report(ROOT/f'build/native-sparse-renderer-{cc}-v119/validation.json')
        unit=report(ROOT/f'build/native-sparse-loop-{cc}-v119/validation.json')
        live=report(ROOT/f'build/native-sparse-live-{cc}-v119/validation.json');old=report(ROOT/f'build/native-guard-fast-live-{cc}-v118/validation.json')
        assert build['allocated_flash_bytes']==flash<65536 and build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert next(s['bytes'] for s in build['sections'] if s['name']=='.data')==58
        assert build['popcount_table_address']==0xce00 and build['popcount_table_alignment_and_contents_verified']
        assert build['sparse_empty_byte_advances']
        assert unit['actual_AVR'] and unit['old_new_callback_order_and_gap_invalidation_exact'] and unit['row_composer_and_callback_stubbed_for_loop_unit_only']
        assert unit['cases']==1293 and unit['recorded_callbacks']==46142 and unit['counts']['empty-tail-IRQ']==6
        assert unit['maximum_stack_bytes']=={'old':82,'new':82}
        assert unit['clock_ranges_by_kind']['no-reuse-full'][:2]==unit['clock_ranges_by_kind']['no-reuse-full'][2:]
        digests.append(unit['result_sha256']);assert unit['result_sha256']=='d9ec5d6dc11cc431afb3f63230900bd7ff0d4522ef3a51664bd33503a1063f73'
        assert len(live['fields'])==count and live['profiles']==3
        assert live['foreground_and_semantic_rows_equal_verified_original_C'] and live['all_SPI_commands_exact'] and live['old_front_and_all_source_pixels_unchanged']
        assert live['actual_atomic_publication_executed'] and not live['oracle_foreground_supplied_to_AVR']
        assert not live['whole_bout_pacing_verified'] and not live['field469_verified']
        assert live['maximum_stack_bytes']==old['maximum_stack_bytes']
        faults=dict(live['faults'])
        for event in ('epoch','close','owner'):assert faults.pop('sparse-skip-'+event)==recoveries//3
        assert faults.pop('sparse-skip-recovery')==recoveries and faults==old['faults']
        oldmap={key(c):c for c in old['fields']};comparisons=[];recovery_results=[]
        for c in live['fields']:
            b=oldmap[key(c)];assert (c['semantic_sha256'],c['command_sha256'])==(b['semantic_sha256'],b['command_sha256'])
            assert c['prepare_clocks']==b['prepare_clocks']
            oldupdates={u['label']:u for u in b['reuse']}
            for u in c['reuse']:
                assert sum(u['instruction_profile'].values())==u['prepare_clocks']
                if u['label'].startswith('sparse-fault-recovery-'):
                    reference=next(x for x in c['reuse'] if x['label']=='native-snapshot-47')
                    assert u['mode']==1 and u['command_writes']==1520 and u['command_sha256']==reference['command_sha256']
                    recovery_results.append(dict(match=c['match'],buffer=c['buffer'],wide=c['wide'],label=u['label'],prepare_clocks=u['prepare_clocks']))
                    continue
                v=oldupdates[u['label']];same=('mode','dirty_rows','payload_reads','payload_writes','command_writes','command_sha256')
                assert tuple(u[k] for k in same)==tuple(v[k] for k in same)
                saved=v['prepare_clocks']-u['prepare_clocks']
                if u['mode']==3 and u['dirty_rows']<=127:assert saved>0
                else:assert saved==0
                comparisons.append(dict(match=c['match'],buffer=c['buffer'],wide=c['wide'],label=u['label'],mode=u['mode'],dirty_rows=u['dirty_rows'],previous=v['prepare_clocks'],current=u['prepare_clocks'],saved_clocks=saved))
        assert len(recovery_results)==recoveries
        hits=[x for x in comparisons if x['mode']==2];changed=[x for x in comparisons if x['mode']!=2];partial=[x for x in comparisons if x['mode']==3 and x['dirty_rows']<=127]
        assert all(x['current']<124439 for x in hits) and all(x['current']>124439 for x in changed)
        results.append(dict(compiler=cc,component_flash=flash,component_static_data=58,caller_state_bytes=38,component_live_stack=live['maximum_stack_bytes'],loop_cases=1293,loop_callback_records=46142,loop_unit_stack=unit['maximum_stack_bytes'],loop_composer_stubbed_only_in_unit=True,live_base_fields=count,live_profiles=3,live_tired_settings=[0],canonical_preparations=len(comparisons),additional_actual_skip_fault_recoveries=recoveries,hit_clocks=bounds([x['current'] for x in hits]),changed_clocks=bounds([x['current'] for x in changed]),Sandman32_clocks=bounds([x['current'] for x in comparisons if x['match']==11 and x['dirty_rows']==32]),partial_saved_clocks=bounds([x['saved_clocks'] for x in partial]),comparison=comparisons,recoveries=recovery_results))
    assert len(set(digests))==1
    for p in (Path(__file__),ROOT/'docs/native_sparse_v119.md'):bind(p)
    release=hashlib.sha256(bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT/'src/PunchOutNativeVideo.h').decode()
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    result=dict(passed=True,goal_complete=False,ship_eligible=False,component_only=True,new_release=False,previous_goal_turn='progress',previous_checkpoint='native-guard-verification-v118.json',comparison=results,capacity=131072,profiles=14,minimum_free_bytes=2617,new_static_SRAM_bytes=0,new_caller_SRAM_bytes=0,new_SPI_bytes=0,empty_mask_byte_advances_verified=True,selected_rows_callbacks_and_cache_gap_invalidation_exact=True,live_skip_epoch_close_owner_rejection_and_cold_recovery_verified=True,all_eight_calibrated_graphics_sections_byte_and_address_exact=True,new_original_ROM_execution=False,physical_preempting_ISR_executed=False,complete_application_flash_SRAM_IRQ_audio_fit_verified=False,perfect_1_to_1_Mac_mechanics_verified=False,all_performance_critical_code_in_assembly=False,full_preparation_deadline_verified=False,whole_bout_pacing_verified=False,physical_field469_verified=False,release_sha256=release,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS sparse rows v119:',len(bindings),'bindings;1293 loop cases per compiler; actual skip faults/recovery; changed-field deadline remains; goal ACTIVE / INCOMPLETE',flush=True)

if __name__=='__main__':main()
