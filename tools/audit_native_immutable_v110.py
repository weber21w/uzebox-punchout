#!/usr/bin/env python3
"""Audit PN54/IR54/NR54 prototype evidence without asserting a playable release."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    output=ROOT/'build/native-immutable-verification-v110.json';output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve()
        if str(path) in bindings:
            if h is not None:assert bindings[str(path)]==h,path
            return path.read_bytes()
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path;bindings[str(path)]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for p,h in value['source_bindings'].items():bind(p,h)
        return value
    previous=report(ROOT/'build/native-motion-verification-v108.json')
    feasibility=report(ROOT/'build/native-realtime-feasibility-v109.json')
    allocation=report(ROOT/'build/native-immutable-allocated-v110/validation.json');host=report(ROOT/'build/native-independent-host-v110/validation.json')
    assert allocation['profiles']==14 and allocation['capacity']==131072 and allocation['minimum_free_bytes']==2617
    assert allocation['image_ABI']=='PN54' and allocation['metadata_format']=='NR54' and allocation['source_format']=='IR54'
    assert all(allocation[k] for k in ('all_source_records_byte_exact','all_metadata_graph_edges_rebound','all_metadata_programs_semantically_exact','all_other_graphics_audio_ROM_assets_unchanged'))
    assert not allocation['runtime_implemented'] and not allocation['ship_eligible'] # allocation's original scope, not later runtime evidence
    assert host['counts']==dict(queries=339928,accepted=275286,misses=64642) and host['all_original_C_query_results_and_program_bytes_exact']
    comparisons=[];decode_digests=[];source_digests=[];command_digests=[];push_digests=[]
    for compiler in ('avr','gcc16'):
        decoder=report(ROOT/f'build/native-independent-{compiler}-v110/validation.json')
        sources=report(ROOT/f'build/native-immutable-sources-{compiler}-v110/validation.json')
        commands=report(ROOT/f'build/native-immutable-commands-{compiler}-v110/validation.json')
        push=report(ROOT/f'build/native-immutable-push-{compiler}-v110/validation.json')
        assert decoder['profiles']==14 and decoder['exact_C_ASM'] and decoder['actual_AVR_and_kernel_SPI'] and decoder['cases']==36913 and decoder['selected_programs']==34269
        assert sources['profiles']==14 and sources['exact_C_ASM'] and sources['actual_AVR_and_kernel_SPI'] and sources['counts']['all-source-IDs']==17539 and sum(sources['counts'].values())==20335
        assert sources['row_digest']==allocation['row_digest'] and sources['no_runtime_source_reads_or_writes']
        assert sources['maximum_stack_bytes']['ASM_address']==0 and max(r[2] for r in sources['address_clocks'])==145
        assert commands['counts']=={'fields':128,'failure-and-fresh-recovery':12,'admission-before-SPI':8}
        assert commands['actual_publication_executed'] and commands['exact_C_ASM_state_and_SPI_commands'] and commands['old_front_and_all_source_pixels_unchanged']
        assert commands['per_field_payload_writes']==1520 and commands['per_field_payload_reads']==0 and commands['semantic_fields_supplied_by_verified_original_C']
        assert not commands['metadata_and_foreground_production_executed'] and not commands['full_preparation_deadline_verified']
        assert push['cases']==3981 and push['exact_C_ASM'] and push['actual_AVR_and_kernel_SPI']
        assert {c['match'] for c in commands['fields']}==set(range(14))
        for v in (decoder,sources,commands,push):assert v['component_only'] and not v['ship_eligible'] and not v['field469_verified'] and not v['whole_bout_pacing_verified']
        decode_digests.append(decoder['result_sha256']);source_digests.append(sources['result_sha256']);command_digests.append(commands['result_sha256']);push_digests.append(push['result_sha256'])
        costs=[c['ASM_clocks'] for c in commands['fields']];selected=[c['ASM_clocks'] for c in commands['fields'] if c['match']==11 and not c['tired']]
        assert max(costs)<feasibility['optimistic_preparation_window']
        # Decoder cost is not added as an invented full-field estimate: the
        # real producer must establish how many rows need each path and cache.
        comparisons.append(dict(compiler=compiler,address_clocks=[min(r[2] for r in sources['address_clocks']),max(r[2] for r in sources['address_clocks'])],command_only_clocks=[min(costs),max(costs)],Sandman_color0_command_only_clocks=[min(selected),max(selected)],command_only_remaining_optimistic_clocks=feasibility['optimistic_preparation_window']-max(costs),independent_decoder_clocks=[min(r[2] for r in decoder['valid_case_clocks']),max(r[2] for r in decoder['valid_case_clocks'])],independent_decoder_ASM_average=sum(r[2] for r in decoder['valid_case_clocks'])/len(decoder['valid_case_clocks']),independent_decoder_C_average=sum(r[1] for r in decoder['valid_case_clocks'])/len(decoder['valid_case_clocks']),full_preparation_measured=False))
    for hashes in (decode_digests,source_digests,command_digests,push_digests):assert len(set(hashes))==1
    release=ROOT/'dist/128k/PUNCHOUT.UZE';release_hash=hashlib.sha256(bind(release,previous['release_sha256'])).hexdigest()
    for p in (Path(__file__),ROOT/'docs/native_immutable_v110.md'):bind(p)
    # Recheck every inherited binding after the complete audit. No observed
    # completed report can hide a file modified while this audit was running.
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    result=dict(passed=True,component_only=True,goal_complete=False,ship_eligible=False,new_release=False,previous_full_checkpoint='native-motion-verification-v108.json',feasibility_review='native-realtime-feasibility-v109.json',release_sha256=release_hash,capacity=131072,minimum_free_bytes=2617,profiles=14,source_rows=17539,row_digest=allocation['row_digest'],metadata_host_queries=339928,decoder_AVR_cases_per_compiler=36913,source_AVR_cases_per_compiler=20335,command_fields_per_compiler=128,Push_adversarial_cases_per_compiler=3981,per_field_command_SPI_reads=0,per_field_command_SPI_writes=1520,per_field_source_SPI_reads=0,per_field_source_SPI_writes=0,actual_back_command_publication=True,old_front_and_all_source_pixels_unchanged=True,source_address_Push_emit_in_assembly=True,independent_selected_decode_in_assembly=True,independent_burst_reader_still_C=True,independent_decode_ASM_currently_slower_than_C=True,comparison= comparisons,optimistic_preparation_window=feasibility['optimistic_preparation_window'],full_foreground_and_metadata_producer_integrated=False,full_field_deadline_verified=False,actual_composited_raster_replayed=False,physical_field469_handoff_verified=False,whole_bout_pacing_verified=False,perfect_1_to_1_Mac_mechanics_verified=False,new_original_ROM_execution_this_checkpoint=False,full_application_flash_SRAM_and_IRQ_fit_verified=False,all_performance_critical_code_in_assembly=False,packaging_requirement='One padded PUNCHOUT.UZE using packrom dependency= with all assets embedded; no EEPROM/runtime sidecars',source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('PASS immutable v110:',len(bindings),'bindings; component prototype only; goal ACTIVE / INCOMPLETE',flush=True)
if __name__=='__main__':main()
