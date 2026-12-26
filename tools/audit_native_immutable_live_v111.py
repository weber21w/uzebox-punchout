#!/usr/bin/env python3
"""Bind the actual PN54 live producer, exact outputs and measured timing gap."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    output=ROOT/'build/native-immutable-live-verification-v111.json';output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path),actual)==actual,path;bindings[str(path)]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for p,h in value['source_bindings'].items():
            if p not in bindings:bind(p,h)
            else:assert bindings[p]==h,p
        return value
    previous=report(ROOT/'build/native-immutable-verification-v110.json');window=previous['optimistic_preparation_window'];comparisons=[];signatures=[];publication_digests=[]
    for compiler in ('avr','gcc16'):
        build=report(ROOT/f'build/native-immutable-renderer-{compiler}-v111/validation.json')
        live=report(ROOT/f'build/native-immutable-live-{compiler}-v111/validation.json')
        publication=report(ROOT/f'build/native-immutable-publish-{compiler}-v111/validation.json')
        assert publication['counts']=={'accepted':112,'incoming_I0':87,'incoming_I1':87,'rejected':62}
        assert all(publication[k] for k in ('all14_catalogs','incoming_IRQ_I_both_values','IRQ_I_bit_restored','all_front_metadata_stores_observed_with_I_clear','public_state_and_ABI_verified'))
        assert not publication['physical_preempting_ISR_executed']
        publication_digests.append(publication['result_sha256'])
        assert build['build_only'] and build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping'] and build['allocated_flash_bytes']<=65536
        assert live['profiles']==14 and len(live['fields'])==128
        for k in ('live_foreground_SRAM_production_executed','live_mapper_glyph_row_selection_executed','foreground_and_semantic_rows_equal_verified_original_C','all_SPI_commands_exact','old_front_and_all_source_pixels_unchanged','actual_atomic_publication_executed','calibrated_graphics_sections_unchanged','full_preparation_measured'):assert live[k],(compiler,k)
        assert not live['oracle_foreground_supplied_to_AVR'] and not live['fits_optimistic_component_window'] and not live['full_preparation_deadline_verified']
        assert live['NR54_physical_decode_calls']==280 and live['per_field_payload_writes']==1520 and live['maximum_stack_bytes']<=320
        assert live['faults']=={'read-epoch':3,'read-close':3,'read-owner':3,'write-epoch':3,'write-close':3,'write-owner':3,'preflight-rejection':9,'fresh-production-recovery':3}
        assert not live['actual_new_raster_replayed'] and not live['field469_verified'] and not live['whole_bout_pacing_verified'] and not live['new_original_ROM_execution']
        rows=live['fields'];assert {c['match'] for c in rows}==set(range(14))
        for c in rows:
            assert c['payload_writes']==1520 and c['prepare_clocks']>window and sum(c['instruction_profile'].values())==c['prepare_clocks']
            assert sum(c[k] for k in ('entry_clocks','foreground_clocks','mapper_clocks','rows_and_commands_clocks','finish_clocks'))==c['prepare_clocks']
        signatures.append(sorted((c['family'],c['match'],c['snapshot_file'],c['snapshot'],c['tired'],c['buffer'],c['wide'],c['semantic_sha256'],c['command_sha256'],c['dispatch_counts']) for c in rows))
        sandman=[c['prepare_clocks'] for c in rows if c['match']==11];worst=max(rows,key=lambda c:c['prepare_clocks']);ordinary=[c for c in rows if not c['dispatch_counts'].get('PO_NativeIndependent_Decode',0)]
        # Payload alone is a strict lower bound: command/address/header SPI
        # transfers and every CPU instruction are omitted from this number.
        payload_floor=16*(worst['payload_reads']+worst['payload_writes']);assert payload_floor>window
        profile=worst['instruction_profile'];comparisons.append(dict(compiler=compiler,renderer_component_flash=build['allocated_flash_bytes'],component_stack_bytes=live['maximum_stack_bytes'],fields=128,exact_semantic_rows=128*144,prepare_clocks=[min(c['prepare_clocks'] for c in rows),max(c['prepare_clocks'] for c in rows)],Sandman_clocks=[min(sandman),max(sandman)],virtual_actor_fields=len(ordinary),physical_NR54_fields=128-len(ordinary),physical_NR54_decode_calls=live['NR54_physical_decode_calls'],worst_field=dict(match=worst['match'],snapshot_file=worst['snapshot_file'],snapshot=worst['snapshot'],tired=worst['tired'],buffer=worst['buffer'],wide=worst['wide'],clocks=worst['prepare_clocks'],metadata_payload_reads=worst['metadata_payload_reads'],total_payload_reads=worst['payload_reads'],payload_writes=worst['payload_writes'],payload_only_serial_floor=payload_floor,slowdown_over_optimistic_window=worst['prepare_clocks']/window,top_instruction_costs=sorted(profile.items(),key=lambda item:-item[1])[:16])))
    assert signatures[0]==signatures[1] and publication_digests[0]==publication_digests[1]
    release=hashlib.sha256(bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])).hexdigest()
    for path in (Path(__file__),ROOT/'docs/native_immutable_live_v111.md'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,goal_complete=False,ship_eligible=False,new_release=False,previous_checkpoint='native-immutable-verification-v110.json',release_sha256=release,capacity=131072,profiles=14,minimum_free_bytes=previous['minimum_free_bytes'],live_foreground_and_row_production_implemented=True,live_foreground_in_SRAM=True,oracle_foreground_injected=False,fields_per_compiler=128,exact_semantic_rows_per_compiler=18432,complete_SPI_commands_equal_across_compilers=True,atomic_publication_and_old_front_preservation_verified=True,all_eight_graphics_sections_byte_and_address_exact=True,comparison=comparisons,optimistic_preparation_window=window,all_measured_full_preparations_miss_window=True,worst_field_payload_floor_alone_exceeds_window=True,complete_application_flash_SRAM_and_IRQ_fit_verified=False,actual_new_raster_replayed=False,field469_handoff_verified=False,whole_bout_pacing_verified=False,new_original_ROM_execution=False,perfect_1_to_1_Mac_mechanics_verified=False,all_performance_critical_code_in_assembly=False,exact_input_and_incremental_cache_not_yet_ported=True,next_required_data_flow='Resolve/cache complete row vectors per stable fine-Y group; retain exact input reuse and update only proven changed rows/commands without skipping game updates',packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    result.update(publication_cases_per_compiler=174,incoming_IRQ_I_both_values_and_restoration_verified=True,physical_preempting_ISR_executed=False)
    output.write_text(json.dumps(result,indent=2)+'\n');print('PASS live v111:',len(bindings),'bindings; exact128fields/compiler; real-time gap remains; goal ACTIVE / INCOMPLETE',flush=True)
if __name__=='__main__':main()
