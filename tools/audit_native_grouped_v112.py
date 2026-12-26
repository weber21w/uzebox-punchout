#!/usr/bin/env python3
"""Audit grouped selection, real live traffic, and the private cache ASM path."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    output=ROOT/'build/native-grouped-verification-v112.json';output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        assert bindings.get(str(path),actual)==actual,path;bindings[str(path)]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for p,h in value['source_bindings'].items():
            if p not in bindings:bind(p,h)
            else:assert bindings[p]==h,p
        return value
    previous=report(ROOT/'build/native-immutable-live-verification-v111.json');window=previous['optimistic_preparation_window']
    host=report(ROOT/'build/native-independent-group-host-v112/validation.json');assert host['profiles']==14 and host['all_eight_fine_results_equal_unchanged_original_C'] and host['all_record_program_bytes_and_unknown_masks_exact']
    assert host['counts']==dict(catalog_groups=42491,catalog_queries=339928,catalog_accepted_rows=275286,seeded_groups=1792,seeded_queries=14336,seeded_accepted_rows=381)
    assert host['group_payload_bytes']==4684772 and host['scalar_payload_bytes']==29257988 and host['group_read_calls']==238302 and host['scalar_read_calls']==2165824
    comparisons=[];asm_hashes=[];publication_hashes=[]
    def key(c):return tuple(c[n] for n in ('family','match','snapshot_file','snapshot','tired','buffer','wide'))
    def signatures(rows):return {key(c):(c['semantic_sha256'],c['command_sha256']) for c in rows}
    fault_expected={'read-epoch':6,'read-close':6,'read-owner':6,'write-epoch':3,'write-close':3,'write-owner':3,'preflight-rejection':9,'fresh-production-recovery':3}
    for compiler in ('avr','gcc16'):
        before=report(ROOT/f'build/native-immutable-live-{compiler}-v111/validation.json')
        build=report(ROOT/f'build/native-grouped-renderer-{compiler}-v112/validation.json');live=report(ROOT/f'build/native-grouped-live-{compiler}-v112/validation.json')
        decode=report(ROOT/f'build/native-cached-decode-{compiler}-v112/validation.json')
        selected_build=report(ROOT/f'build/native-grouped-asm-renderer-{compiler}-v112/validation.json');selected=report(ROOT/f'build/native-grouped-asm-live-{compiler}-v112/validation.json')
        publication=report(ROOT/f'build/native-grouped-publish-{compiler}-v112/validation.json')
        for b in (build,selected_build):assert b['all_eight_calibrated_graphics_sections_exact'] and b['all_flash_ranges_nonoverlapping'] and b['allocated_flash_bytes']<=65536
        assert live['profiles']==14 and len(live['fields'])==128 and live['grouped_cache_integrated'] and live['grouped_cache_bytes']==140 and live['owned_batch_bytes']==250 and live['maximum_emit_capacity']==90
        assert live['faults']==selected['faults']==fault_expected
        assert signatures(live['fields'])==signatures(before['fields'])
        for result in (live,selected):
            for name in ('live_foreground_SRAM_production_executed','live_mapper_glyph_row_selection_executed','foreground_and_semantic_rows_equal_verified_original_C','all_SPI_commands_exact','old_front_and_all_source_pixels_unchanged','actual_atomic_publication_executed','full_preparation_measured'):assert result[name],(compiler,name)
            for name in ('oracle_foreground_supplied_to_AVR','fits_optimistic_component_window','full_preparation_deadline_verified','actual_new_raster_replayed','field469_verified','whole_bout_pacing_verified','new_original_ROM_execution','ship_eligible'):assert not result[name],(compiler,name)
            for c in result['fields']:assert c['payload_writes']==1520 and sum(c['instruction_profile'].values())==c['prepare_clocks']
        assert selected['profiles']==1 and len(selected['fields'])==12 and {c['match'] for c in selected['fields']}=={13} and {c['tired'] for c in selected['fields']}=={0}
        assert signatures(selected['fields'])=={k:v for k,v in signatures(live['fields']).items() if k[1]==13 and k[4]==0}
        assert decode['cases']==3122 and decode['exact_C_ASM'] and decode['actual_AVR'] and decode['maximum_stack_bytes']['ASM']==10 and decode['per_call_SPI_transfers']==0
        assert decode['counts']['epoch-during-program-load']==24 and decode['new_static_SRAM_bytes']==0
        assert (min(r[2] for r in decode['valid_case_clocks']),max(r[2] for r in decode['valid_case_clocks']))==(199,225)
        asm_hashes.append(decode['result_sha256'])
        assert publication['counts']==dict(accepted=112,incoming_I0=87,incoming_I1=87,rejected=62)
        assert publication['IRQ_I_bit_restored'] and publication['all_front_metadata_stores_observed_with_I_clear'] and not publication['physical_preempting_ISR_executed'];publication_hashes.append(publication['result_sha256'])
        old={key(c):c for c in before['fields']};current={key(c):c for c in live['fields']};selected_map={key(c):c for c in selected['fields']}
        difficult=[c for c in live['fields'] if c['metadata_payload_reads']];ordinary=[c for c in live['fields'] if not c['metadata_payload_reads']]
        assert len(difficult)==8 and len(ordinary)==120
        for c in difficult:
            b=old[key(c)];assert b['metadata_payload_reads']==4990 and c['metadata_payload_reads']==1258 and c['payload_reads']==2831 and c['prepare_clocks']<b['prepare_clocks']
            assert c['dispatch_counts']['PO_NativeIndependent_CachedFind']==43 and c['dispatch_counts']['PO_NativeIndependent_CachedDecode']==43 and c['metadata_fault_positions']
        assert all(c['prepare_clocks']>old[key(c)]['prepare_clocks'] for c in ordinary)
        s=[c['prepare_clocks'] for c in live['fields'] if c['match']==11];hard=max(difficult,key=lambda c:c['prepare_clocks']);bhard=old[key(hard)]
        sh=[c for c in selected['fields'] if c['metadata_payload_reads']];assert len(sh)==4 and all(c['prepare_clocks']<current[key(c)]['prepare_clocks'] for c in sh)
        comparisons.append(dict(compiler=compiler,grouped_C_decode_component_flash=build['allocated_flash_bytes'],selected_ASM_decode_component_flash=selected_build['allocated_flash_bytes'],grouped_full_fields=128,selected_ASM_decode_fields=12,grouped_component_stack=live['maximum_stack_bytes'],selected_component_stack=selected['maximum_stack_bytes'],grouped_prepare_clocks=[min(c['prepare_clocks'] for c in live['fields']),max(c['prepare_clocks'] for c in live['fields'])],grouped_Sandman_clocks=[min(s),max(s)],ordinary_field_cost_increase=[min(c['prepare_clocks']-old[key(c)]['prepare_clocks'] for c in ordinary),max(c['prepare_clocks']-old[key(c)]['prepare_clocks'] for c in ordinary)],overlap_before_clocks=bhard['prepare_clocks'],overlap_grouped_clocks=hard['prepare_clocks'],overlap_selected_ASM_clocks=[min(c['prepare_clocks'] for c in sh),max(c['prepare_clocks'] for c in sh)],overlap_metadata_reads_before=4990,overlap_metadata_reads_after=1258,overlap_payload_only_serial_floor_after=(2831+1520)*16,cached_decode_C_clocks=[min(r[1] for r in decode['valid_case_clocks']),max(r[1] for r in decode['valid_case_clocks'])],cached_decode_ASM_clocks=[199,225]))
    assert len(set(asm_hashes))==len(set(publication_hashes))==1
    release=hashlib.sha256(bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])).hexdigest()
    for path in (Path(__file__),ROOT/'docs/native_grouped_v112.md'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,goal_complete=False,ship_eligible=False,new_release=False,previous_checkpoint='native-immutable-live-verification-v111.json',release_sha256=release,capacity=131072,profiles=14,minimum_free_bytes=previous['minimum_free_bytes'],grouped_original_C_catalog_queries=339928,grouped_fuzz_queries=14336,host_group_payload_bytes=4684772,host_scalar_payload_bytes=29257988,grouped_C_decode_full_fields_per_compiler=128,selected_ASM_cache_decode_fields_per_compiler=12,selected_ASM_cache_decode_profiles=1,selected_ASM_cache_decode_adversarial_cases_per_compiler=3122,selected_publication_cases_per_compiler=174,all_field_semantics_and_SPI_commands_exact=True,all_eight_calibrated_graphics_sections_byte_and_address_exact=True,group_cache_bytes=140,owned_command_batch_bytes=250,maximum_emit_capacity=90,no_new_static_SRAM=True,new_group_vector_and_invalidation_data_flow=True,private_cache_decoder_in_assembly=True,root_group_parser_and_RAM_expander_still_C=True,comparison=comparisons,ordinary_field_overhead_regression_measured=True,optimistic_preparation_window=window,full_preparation_deadline_verified=False,exact_input_and_incremental_reuse_not_yet_ported=True,actual_new_raster_replayed=False,physical_field469_verified=False,whole_bout_pacing_verified=False,new_original_ROM_execution=False,perfect_1_to_1_Mac_mechanics_verified=False,complete_application_flash_SRAM_and_IRQ_fit_verified=False,all_performance_critical_code_in_assembly=False,packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('PASS grouped v112:',len(bindings),'bindings; exact grouped fields and cached ASM; timing gap remains; goal ACTIVE / INCOMPLETE',flush=True)
if __name__=='__main__':main()
