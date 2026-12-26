#!/usr/bin/env python3
"""Bind the actual ASM, broad experiment, adaptive live checks and timing gap."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    output=ROOT/'build/native-batch-patch-verification-v114.json';output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path),actual)==actual,path;bindings[str(path)]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,h in value['source_bindings'].items():
            if path not in bindings:bind(path,h)
            else:assert bindings[path]==h,path
        return value
    previous=report(ROOT/'build/native-immutable-reuse-verification-v113.json');results=[];fg_digests=[];row_digests=[]
    input_log=bind(ROOT/'build/mac-input-original-ROM-v114.log').decode()
    assert 'PASS 16640 ROM differential cases' in input_log and 'action streams and attract mode excluded' in input_log
    for path in ('tools/test_mac_input_rom.py','tools/mini6502.py','tools/test_live_fight_graphics_bridge.py','src/PunchOutInput.c','src/PunchOutInput.h','src/PunchOutCore.h','assets/punchout.nes'):bind(ROOT/path)
    def key(c):return tuple(c[k] for k in ('family','match','snapshot_file','snapshot','tired','buffer','wide'))
    def bounds(values):return [min(u['prepare_clocks'] for u in values),max(u['prepare_clocks'] for u in values)]
    for cc,count in (('avr',5),('gcc16',20)):
        build=report(ROOT/f'build/native-adaptive-batch-renderer-{cc}-v114/validation.json');live=report(ROOT/f'build/native-adaptive-batch-live-{cc}-v114/validation.json');broad=report(ROOT/f'build/native-broad-batch-live-{cc}-v114/validation.json');fg=report(ROOT/f'build/native-foreground-patch-asm-{cc}-v114/validation.json');rows=report(ROOT/f'build/native-batch-patch-asm-{cc}-v114/validation.json');alt=report(ROOT/f'build/native-adaptive-batch-alternation-{cc}-v114/validation.json');pub=report(ROOT/f'build/native-adaptive-batch-publish-{cc}-v114/validation.json')
        selected=json.loads(bind(ROOT/f'build/native-adaptive-batch-renderer-{cc}-v114/adaptive-selection.json'));assert selected==dict(maximum_partial_rows=127,dense_rows_use_full_producer=True,early_dense_detection_before_mapper=True)
        assert json.loads(bind(ROOT/f'build/native-adaptive-batch-renderer-{cc}-v114/batch-selection.json'))['row_assembly']
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping'] and build['allocated_flash_bytes']<65536
        assert next(s['bytes'] for s in build['sections'] if s['name']=='.data')==58
        assert live['profiles']==broad['profiles']==3 and len(live['fields'])==len(broad['fields'])==count
        assert {c['match'] for c in live['fields']}=={0,11,13} and {c['tired'] for c in live['fields']}=={0}
        for value in (live,broad):
            assert value['foreground_and_semantic_rows_equal_verified_original_C'] and value['all_SPI_commands_exact'] and value['old_front_and_all_source_pixels_unchanged'] and value['actual_atomic_publication_executed']
            assert not value['oracle_foreground_supplied_to_AVR'] and not value['full_preparation_deadline_verified'] and not value['whole_bout_pacing_verified'] and not value['field469_verified'] and not value['new_original_ROM_execution']
        original=report(ROOT/f'build/native-grouped-live-{cc}-v112/validation.json');known={key(c):(c['semantic_sha256'],c['command_sha256']) for c in original['fields']}
        assert all((c['semantic_sha256'],c['command_sha256'])==known[key(c)] for c in live['fields'])
        broad_map={key(c):{u['label']:u for u in c['reuse']} for c in broad['fields']}
        updates=[u for c in live['fields'] for u in c['reuse']];partial=[u for u in updates if u['mode']==3 and u['dirty_rows']<=127];dense=[u for u in updates if u['mode']==3 and u['dirty_rows']>127];hits=[u for u in updates if u['mode']==2]
        assert partial and dense and hits
        assert {u['dirty_rows'] for u in partial}>={24,32,48,64,80,121}
        for u in updates:
            assert sum(u['instruction_profile'].values())==u['prepare_clocks']
            if u['mode']==2:assert not u['payload_writes'] and not u['command_writes'] and u['prepare_clocks']<124439
            elif u['mode']==1 or u['dirty_rows']>127:assert u['command_writes']==1520 and u['payload_writes']==2059
            else:assert u['command_writes']>=u['dirty_rows']*9 and u['command_writes']<=u['dirty_rows']*10-1 and u['payload_writes']==u['command_writes']+539 and u['prepare_clocks']>124439
        assert live['faults']['reuse-late-ready-recovery']==count
        for event in ('epoch','close','owner'):assert live['faults']['reuse-read-'+event]==count and live['faults']['reuse-write-'+event]==count*3
        assert fg['actual_AVR'] and fg['exact_C_ASM'] and fg['profiles']==14 and fg['cases']==350 and fg['counts']['seeded-mask']==128 and fg['no_SPI_writes'] and fg['mapper_and_inputs_unchanged'];fg_digests.append(fg['result_sha256'])
        assert rows['actual_AVR'] and rows['exact_C_ASM'] and rows['profiles']==14 and rows['cases']==251 and rows['counts']['seeded-mask']==128 and rows['counts']['interrupted-batch']==18 and rows['independent_temporal_bytes_exact'] and rows['both_command_buffers_verified'];row_digests.append(rows['result_sha256'])
        assert len(alt['fields'])==1 and alt['faults']['reuse-cache-alias-rejection']==5
        alternations=[u for u in alt['fields'][0]['reuse'] if u['label'].startswith('alternating-publication-')];assert [u['mode'] for u in alternations]==[1,2,2,2]
        assert pub['counts']==dict(accepted=112,incoming_I0=87,incoming_I1=87,rejected=62) and pub['IRQ_I_bit_restored'] and pub['all_front_metadata_stores_observed_with_I_clear'] and not pub['physical_preempting_ISR_executed']
        comparisons=[];old=report(ROOT/f'build/native-reused-live-{cc}-v113/validation.json');oldmap={key(c):{u['label']:u for u in c['reuse']} for c in old['fields']}
        for c in live['fields']:
            if key(c) not in oldmap:continue
            for u in c['reuse']:
                prior=oldmap[key(c)][u['label']];experiment=broad_map[key(c)][u['label']]
                assert u['command_sha256']==prior['command_sha256']==experiment['command_sha256']
                comparisons.append(dict(match=c['match'],buffer=c['buffer'],wide=c['wide'],label=u['label'],dirty_rows=u['dirty_rows'],previous=prior['prepare_clocks'],all_dirty_batched=experiment['prepare_clocks'],adaptive=u['prepare_clocks']))
        for n in (32,64,80,121):assert all(c['adaptive']<c['previous'] for c in comparisons if c['dirty_rows']==n and c['label'].startswith('native-snapshot-'))
        assert any(c['all_dirty_batched']>c['previous'] and c['adaptive']<c['previous'] for c in comparisons if c['dirty_rows']>127 and c['label'].startswith('native-snapshot-'))
        results.append(dict(compiler=cc,component_flash=build['allocated_flash_bytes'],component_static_data=58,component_live_stack=live['maximum_stack_bytes'],live_base_fields=count,live_profiles=3,live_tired_settings=[0],preparations=len(updates),hit_clocks=bounds(hits),partial_clocks=bounds(partial),dense_clocks=bounds(dense),sandman_32_row_clocks=bounds([u for u in partial if u['dirty_rows']==32]),Joe_80_row_clocks=bounds([u for u in partial if u['dirty_rows']==80]),foreground_C_ASM_cases=350,batch_C_ASM_cases=251,publication_cases=174,comparison=comparisons))
    assert len(set(fg_digests))==len(set(row_digests))==1
    release=hashlib.sha256(bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])).hexdigest();assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT/'src/PunchOutNativeVideo.h').decode()
    for path in (Path(__file__),ROOT/'docs/native_batch_patch_v114.md'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,goal_complete=False,ship_eligible=False,new_release=False,previous_goal_turn='progress',previous_checkpoint='native-immutable-reuse-verification-v113.json',capacity=131072,profiles=14,new_SPI_bytes=0,minimum_free_bytes=2617,foreground_coordinator_and_batch_row_coordinator_in_assembly=True,shared_IO_helpers_and_snapshot_and_grouped_parser_still_C=True,all_eight_calibrated_graphics_sections_byte_and_address_exact=True,selected_maximum_partial_rows=127,broad144_regression_measured_and_avoided=True,new_static_SRAM_bytes=0,comparison=results,release_sha256=release,full_preparation_deadline_verified=False,whole_bout_pacing_verified=False,physical_field469_verified=False,new_original_ROM_execution=True,new_ROM_execution_scope='16640 host-C input-history and human fight-selection leaves only; action streams and attract mode excluded',perfect_1_to_1_Mac_mechanics_verified=False,complete_application_flash_SRAM_IRQ_audio_fit_verified=False,all_performance_critical_code_in_assembly=False,packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('PASS batch patch v114:',len(bindings),'bindings; ASM/batched/adaptive exact; changed-field deadline remains; goal ACTIVE / INCOMPLETE',flush=True)
if __name__=='__main__':main()
