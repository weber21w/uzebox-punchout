#!/usr/bin/env python3
"""Bind the snapshot ASM/gating changes and retain all incomplete goal gates."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    output=ROOT/'build/native-snapshot-asm-verification-v115.json';output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        assert bindings.get(str(path),actual)==actual,path;bindings[str(path)]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,h in value['source_bindings'].items():
            if path not in bindings:bind(path,h)
            else:assert bindings[path]==h,path
        return value
    previous=report(ROOT/'build/native-batch-patch-verification-v114.json');potential=report(ROOT/'build/native-fg-cache-potential-v115.json');assert potential['audit_only'] and not potential['actual_cache_implemented']
    sequence=report(ROOT/'build/mac-sequence-ROM-v115/validation.json')
    assert sequence['actual_original_ROM_executed'] and sequence['host_C_only'] and sequence['cases']==20528 and sequence['command_handlers_checked']==36 and sequence['rom_statuses']==23 and sequence['trajectory_frames']==11776 and sequence['sequence_read_callback'] and sequence['dispatch_trace'] and not sequence['excluded_dispatch_bytes']
    for mode in (0,1):
        for n in (4,6):assert potential['total'].get(f'{mode}-{n}-hits',0)==0 and potential['total'][f'{mode}-{n}-queries']==114570
    results=[];leaf_hashes=[];protocol_hashes=[]
    def key(c):return tuple(c[k] for k in ('family','match','snapshot_file','snapshot','tired','buffer','wide'))
    def bounds(v):return [min(u['prepare_clocks'] for u in v),max(u['prepare_clocks'] for u in v)]
    for cc,count in (('avr',5),('gcc16',20)):
        build=report(ROOT/f'build/native-snapshot-asm-renderer-{cc}-v115/validation.json');live=report(ROOT/f'build/native-snapshot-asm-live-{cc}-v115/validation.json');old=report(ROOT/f'build/native-adaptive-batch-live-{cc}-v114/validation.json');leaves=report(ROOT/f'build/native-snapshot-leaves-{cc}-v115/validation.json');protocol=report(ROOT/f'build/native-snapshot-protocol-{cc}-v115/validation.json');alt=report(ROOT/f'build/native-snapshot-alternation-{cc}-v115/validation.json');pub=report(ROOT/f'build/native-snapshot-publish-{cc}-v115/validation.json')
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping'] and build['allocated_flash_bytes']<65536
        assert next(s['bytes'] for s in build['sections'] if s['name']=='.data')==58
        assert live['profiles']==3 and len(live['fields'])==count and {c['tired'] for c in live['fields']}=={0}
        assert live['foreground_and_semantic_rows_equal_verified_original_C'] and live['all_SPI_commands_exact'] and live['old_front_and_all_source_pixels_unchanged'] and live['actual_atomic_publication_executed']
        assert not live['oracle_foreground_supplied_to_AVR'] and not live['full_preparation_deadline_verified'] and not live['whole_bout_pacing_verified'] and not live['field469_verified'] and not live['new_original_ROM_execution']
        oldmap={key(c):c for c in old['fields']};comparisons=[]
        for c in live['fields']:
            before=oldmap[key(c)];assert (c['semantic_sha256'],c['command_sha256'])==(before['semantic_sha256'],before['command_sha256'])
            oldupdates={u['label']:u for u in before['reuse']}
            for u in c['reuse']:
                b=oldupdates[u['label']];assert (u['mode'],u['dirty_rows'],u['payload_reads'],u['payload_writes'],u['command_writes'],u['command_sha256'])==(b['mode'],b['dirty_rows'],b['payload_reads'],b['payload_writes'],b['command_writes'],b['command_sha256'])
                assert sum(u['instruction_profile'].values())==u['prepare_clocks'] and u['prepare_clocks']<b['prepare_clocks'],(cc,c['match'],u['label'])
                comparisons.append(dict(match=c['match'],buffer=c['buffer'],wide=c['wide'],label=u['label'],dirty_rows=u['dirty_rows'],previous=b['prepare_clocks'],current=u['prepare_clocks']))
        updates=[u for c in live['fields'] for u in c['reuse']];hits=[u for u in updates if u['mode']==2];changed=[u for u in updates if u['mode']!=2]
        assert all(not u['payload_writes'] and u['prepare_clocks']<124439 for u in hits) and all(u['prepare_clocks']>124439 for u in changed)
        assert live['faults']==old['faults'] and live['faults']['reuse-late-ready-recovery']==count
        assert leaves['actual_AVR'] and leaves['exact_C_ASM'] and leaves['cases']==4175 and leaves['counts']['seeded-callback']==1024 and leaves['callback_emitter_stubbed_for_leaf_unit_only'] and leaves['new_static_SRAM_bytes']==0
        assert leaves['maximum_stack_bytes']['ASM']==5;leaf_hashes.append(leaves['result_sha256'])
        sumtests=[c for c in leaves['case_clocks'] if c[0]=='sum'];assert sumtests[512][2]==2286 and sumtests[512][1]>5000
        assert protocol['actual_AVR'] and protocol['profiles']==14 and sum(protocol['counts'].values())==915 and protocol['snapshot_input_comparison_and_dirty_masks_exact'];protocol_hashes.append(protocol['result_sha256'])
        assert protocol['result_sha256']=='f77319c339f183bf740e199167eb81342aee834533da8b9f34a8ca581257d38b'
        a=[u for u in alt['fields'][0]['reuse'] if u['label'].startswith('alternating-publication-')];assert [u['mode'] for u in a]==[1,2,2,2] and alt['faults']['reuse-cache-alias-rejection']==5
        assert pub['counts']==dict(accepted=112,incoming_I0=87,incoming_I1=87,rejected=62) and pub['IRQ_I_bit_restored'] and pub['all_front_metadata_stores_observed_with_I_clear'] and not pub['physical_preempting_ISR_executed']
        results.append(dict(compiler=cc,component_flash=build['allocated_flash_bytes'],component_static_data=58,component_live_stack=live['maximum_stack_bytes'],live_base_fields=count,live_profiles=3,live_tired_settings=[0],preparations=len(updates),hit_clocks=bounds(hits),changed_clocks=bounds(changed),sandman_32_row_clocks=bounds([u for u in updates if u['mode']==3 and u['dirty_rows']==32]),leaf_C_ASM_cases=4175,protocol_cases=915,publication_cases=174,comparison=comparisons))
    assert len(set(leaf_hashes))==len(set(protocol_hashes))==1
    release=hashlib.sha256(bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])).hexdigest();assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT/'src/PunchOutNativeVideo.h').decode()
    for path in (Path(__file__),ROOT/'docs/native_snapshot_asm_v115.md'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,goal_complete=False,ship_eligible=False,new_release=False,previous_goal_turn='progress',previous_checkpoint='native-batch-patch-verification-v114.json',capacity=131072,profiles=14,minimum_free_bytes=2617,new_SPI_bytes=0,new_static_SRAM_bytes=0,ASM_checksum_and_partial_callback_verified=True,exact_no_op_dirty_helper_gating_verified=True,all_eight_calibrated_graphics_sections_byte_and_address_exact=True,comparison=results,release_sha256=release,foreground_cache_added=False,full_preparation_deadline_verified=False,whole_bout_pacing_verified=False,physical_field469_verified=False,new_original_ROM_execution=True,new_ROM_execution_scope='20528 host-C $8319 sequencer and poll/select comparisons; excludes hardware stack, full contact/rewards/scheduler and video timing',perfect_1_to_1_Mac_mechanics_verified=False,complete_application_flash_SRAM_IRQ_audio_fit_verified=False,all_performance_critical_code_in_assembly=False,packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('PASS snapshot ASM v115:',len(bindings),'bindings; exact callbacks/checksums; changed-field deadline remains; goal ACTIVE / INCOMPLETE',flush=True)
if __name__=='__main__':main()
