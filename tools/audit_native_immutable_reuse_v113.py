#!/usr/bin/env python3
"""Bind the IF01 allocation, actual full/partial/hit execution and remaining gap."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    output=ROOT/'build/native-immutable-reuse-verification-v113.json';output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        assert bindings.get(str(path),actual)==actual,path;bindings[str(path)]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,h in value['source_bindings'].items():
            if path not in bindings:bind(path,h)
            else:assert bindings[path]==h,path
        return value
    previous=report(ROOT/'build/native-grouped-verification-v112.json')
    allocation=report(ROOT/'build/native-immutable-reuse-allocated-v113/validation.json')
    assert allocation['profiles']==14 and allocation['capacity']==131072 and allocation['image_ABI']=='PN54' and allocation['reuse_format']=='IF01'
    assert allocation['new_allocated_bytes']==0 and not allocation['row_memo_region_present'] and allocation['all_other_bytes_and_regions_unchanged'] and allocation['minimum_free_bytes']==2617
    for m in range(14):
        current=bind(ROOT/f'build/native-immutable-reuse-allocated-v113/fight-{m:02}.bin');old=bind(ROOT/f'build/native-immutable-allocated-v110/fight-{m:02}.bin')
        layout=json.loads(bind(ROOT/f'build/native-immutable-reuse-allocated-v113/fight-{m:02}.json'));cache=next(r for r in layout['regions'] if r['name']=='native_field_reuse');assert cache['bytes']==1664 and not any('row_memo' in r['name'] for r in layout['regions'])
        allowed=set(range(cache['address'],cache['address']+1664))|set(range(130464,130488));assert len(current)==len(old)==131072 and all(a==b or i in allowed for i,(a,b) in enumerate(zip(current,old)))
    results=[];protocol_digests=[];publication_digests=[]
    for cc,n,colors in (('avr',8,[0]),('gcc16',16,[0,1])):
        build=report(ROOT/f'build/native-reused-renderer-{cc}-v113/validation.json');live=report(ROOT/f'build/native-reused-live-{cc}-v113/validation.json');protocol=report(ROOT/f'build/native-reuse-protocol-{cc}-v113/validation.json');alternating=report(ROOT/f'build/native-reused-alternation-{cc}-v113/validation.json');publication=report(ROOT/f'build/native-reused-publish-{cc}-v113/validation.json')
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping'] and build['allocated_flash_bytes']<65536
        assert next(s['bytes'] for s in build['sections'] if s['name']=='.data')==58
        assert live['profiles']==2 and len(live['fields'])==n and {c['match'] for c in live['fields']}=={0,11} and sorted({c['tired'] for c in live['fields']})==colors
        assert live['foreground_and_semantic_rows_equal_verified_original_C'] and live['all_SPI_commands_exact'] and live['old_front_and_all_source_pixels_unchanged'] and live['actual_atomic_publication_executed'] and live['immutable_exact_input_and_dirty_reuse_executed']
        assert not live['oracle_foreground_supplied_to_AVR'] and not live['full_preparation_deadline_verified'] and not live['whole_bout_pacing_verified'] and not live['field469_verified'] and not live['new_original_ROM_execution']
        old_live=report(ROOT/f'build/native-grouped-live-{cc}-v112/validation.json')
        def key(c):return tuple(c[k] for k in ('family','match','snapshot_file','snapshot','tired','buffer','wide'))
        reference={key(c):(c['semantic_sha256'],c['command_sha256']) for c in old_live['fields']}
        assert all((c['semantic_sha256'],c['command_sha256'])==reference[key(c)] for c in live['fields'])
        updates=[u for c in live['fields'] for u in c['reuse']];assert len(updates)==n*21//2
        hits=[u for u in updates if u['mode']==2];partial=[u for u in updates if u['mode']==3 and u['dirty_rows']<=64];fallback=[u for u in updates if u['mode']==3 and u['dirty_rows']>64]
        assert len(hits)==n*3//2 and len(partial)==n*5//2 and len(fallback)==n*7//2
        assert {u['dirty_rows'] for u in partial}=={24,32,64}
        assert all(u['payload_writes']==u['command_writes']==0 and u['prepare_clocks']<124439 for u in hits)
        assert all(u['command_writes']==u['dirty_rows']*9 and u['payload_writes']==u['command_writes']+539 and u['prepare_clocks']>124439 for u in partial)
        assert all(u['command_writes']==1520 and u['payload_writes']==2059 and u['prepare_clocks']>124439 for u in fallback)
        assert all(sum(u['instruction_profile'].values())==u['prepare_clocks'] for u in updates)
        faults=live['faults'];assert faults['reuse-late-ready-recovery']==n
        for event in ('epoch','close','owner'):assert faults['reuse-read-'+event]==n and faults['reuse-write-'+event]==3*n
        assert protocol['actual_AVR'] and protocol['profiles']==14 and protocol['counts']['seeded-dirty']==256 and sum(protocol['counts'].values())==915 and protocol['canonical_image_code_pairing_verified'] and protocol['no_command_or_pixel_writes'];protocol_digests.append(protocol['result_sha256'])
        assert len(alternating['fields'])==1
        alt=[u for u in alternating['fields'][0]['reuse'] if u['label'].startswith('alternating-publication-')];assert len(alt)==4 and [u['mode'] for u in alt]==[1,2,2,2] and all(not u['payload_writes'] for u in alt[1:])
        assert alternating['faults']['reuse-cache-alias-rejection']==5
        assert publication['counts']==dict(accepted=112,incoming_I0=87,incoming_I1=87,rejected=62) and publication['IRQ_I_bit_restored'] and publication['all_front_metadata_stores_observed_with_I_clear'] and not publication['physical_preempting_ISR_executed'];publication_digests.append(publication['result_sha256'])
        def bounds(values):return [min(u['prepare_clocks'] for u in values),max(u['prepare_clocks'] for u in values)]
        results.append(dict(compiler=cc,component_flash=build['allocated_flash_bytes'],component_static_data=58,component_live_stack=live['maximum_stack_bytes'],live_base_fields=n,live_profiles=2,reuse_preparations=len(updates),hits=len(hits),partial=len(partial),full_fallback=len(fallback),hit_clocks=bounds(hits),partial_clocks=bounds(partial),full_fallback_clocks=bounds(fallback),sandman_32_row_clocks=bounds([u for u in partial if u['dirty_rows']==32]),protocol_cases=915,publication_cases=174,alternating_publications=4))
    assert len(set(protocol_digests))==len(set(publication_digests))==1
    release=hashlib.sha256(bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT/'src/PunchOutNativeVideo.h').decode()
    for path in (Path(__file__),ROOT/'docs/native_immutable_reuse_v113.md'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,goal_complete=False,ship_eligible=False,new_release=False,previous_goal_turn='progress',previous_checkpoint='native-grouped-verification-v112.json',capacity=131072,profiles=14,minimum_free_bytes=2617,new_SPI_bytes=0,cache_bytes=1664,cache_state_SRAM_bytes=34,stream_SRAM_bytes=31,component_static_data_increase_bytes=32,exact_inputs_and_partial_commands_verified=True,all_eight_calibrated_graphics_sections_byte_and_address_exact=True,comparison=results,protocol_result_sha256=protocol_digests[0],release_sha256=release,production_native_video_enabled=False,full_preparation_deadline_verified=False,whole_bout_pacing_verified=False,physical_field469_verified=False,new_original_ROM_execution=False,perfect_1_to_1_Mac_mechanics_verified=False,complete_application_flash_SRAM_IRQ_audio_fit_verified=False,all_performance_critical_code_in_assembly=False,packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('PASS immutable reuse v113:',len(bindings),'bindings; exact/partial paths; changed-frame deadline remains; goal ACTIVE / INCOMPLETE',flush=True)
if __name__=='__main__':main()
