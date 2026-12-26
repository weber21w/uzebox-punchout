#!/usr/bin/env python3
"""Bind exact private guard ASM and live timings without claiming game completion."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-guard-verification-v118.json'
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
    prior=report(ROOT/'build/native-delta-verification-v117.json');results=[];digests=[]
    def key(c):return tuple(c[k] for k in ('family','match','snapshot_file','snapshot','tired','buffer','wide'))
    def bounds(v):return [min(v),max(v)]
    for cc,count,flash in (('avr',5,62800),('gcc16',20,62074)):
        folder=ROOT/f'build/native-guard-fast-renderer-{cc}-v118'
        build=report(folder/'validation.json');leaves=report(ROOT/f'build/native-guard-fast-leaves-{cc}-v118/validation.json')
        live=report(ROOT/f'build/native-guard-fast-live-{cc}-v118/validation.json');old=report(ROOT/f'build/native-delta-live-{cc}-v117/validation.json')
        assert build['allocated_flash_bytes']==flash<65536 and build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert next(s['bytes'] for s in build['sections'] if s['name']=='.data')==58
        assert build['popcount_table_address']==0xce00 and build['popcount_table_bytes']==256 and build['popcount_table_alignment_and_contents_verified']
        assert bind(folder/'renderer.bin')[0xce00:0xcf00]==bytes(i.bit_count() for i in range(256))
        assert 'return po_native_source_front;' in bind(folder/'io.c').decode()
        provider=bind(ROOT/'src/PlayableNativeSourceCache.c').decode()
        assert 'u8 PO_NativeSourceCache_IsOpen(void){return po_native_prepare_open;}' in provider
        assert 'u8 PO_NativeSourceCache_Epoch(void){return po_epoch;}' in provider
        assert leaves['actual_AVR'] and leaves['exact_C_ASM'] and leaves['C_reference_without_LTO'] and leaves['providers_are_selected_volatile_globals']
        assert leaves['cases']==15936 and leaves['counts']['read-boundary-IRQ']==48 and leaves['counts']['count-byte']==4608
        assert leaves['counts']['seeded-Admitted']==leaves['counts']['seeded-Window']==leaves['counts']['seeded-Count']==1024
        assert leaves['maximum_stack_bytes']=={'C':11,'ASM':0}
        assert leaves['clock_ranges']['PO_NativeImmutableReuse_Count']['ASM']==[171,171]
        digests.append(leaves['result_sha256']);assert leaves['result_sha256']=='b9bfa63e8b5f19b370f34e0f77f3d1ff9ea462ec449e39fbe0ee48ec6fb35d77'
        assert len(live['fields'])==count and live['profiles']==3
        assert live['foreground_and_semantic_rows_equal_verified_original_C'] and live['all_SPI_commands_exact']
        assert live['old_front_and_all_source_pixels_unchanged'] and live['actual_atomic_publication_executed']
        assert not live['oracle_foreground_supplied_to_AVR'] and not live['whole_bout_pacing_verified'] and not live['field469_verified']
        assert live['faults']==old['faults'] and live['maximum_stack_bytes']==old['maximum_stack_bytes']
        oldmap={key(c):c for c in old['fields']};comparisons=[]
        for c in live['fields']:
            b=oldmap[key(c)];assert (c['semantic_sha256'],c['command_sha256'])==(b['semantic_sha256'],b['command_sha256'])
            assert c['prepare_clocks']<b['prepare_clocks']
            oldupdates={u['label']:u for u in b['reuse']}
            for u in c['reuse']:
                v=oldupdates[u['label']]
                same=('mode','dirty_rows','payload_reads','payload_writes','command_writes','command_sha256')
                assert tuple(u[k] for k in same)==tuple(v[k] for k in same)
                assert sum(u['instruction_profile'].values())==u['prepare_clocks']
                saved=v['prepare_clocks']-u['prepare_clocks']
                assert saved==0 if u['mode']==2 else saved>0
                comparisons.append(dict(match=c['match'],buffer=c['buffer'],wide=c['wide'],label=u['label'],mode=u['mode'],dirty_rows=u['dirty_rows'],previous=v['prepare_clocks'],current=u['prepare_clocks'],saved_clocks=saved))
        hits=[x for x in comparisons if x['mode']==2];changed=[x for x in comparisons if x['mode']!=2]
        assert all(x['current']<124439 for x in hits) and all(x['current']>124439 for x in changed)
        results.append(dict(compiler=cc,component_flash=flash,component_static_data=58,caller_state_bytes=38,extra_caller_bytes=0,popcount_flash_bytes=256,popcount_flash_address=0xce00,component_live_stack=live['maximum_stack_bytes'],leaf_C_ASM_cases=15936,leaf_logical_IRQ_cases=48,leaf_stack=leaves['maximum_stack_bytes'],live_base_fields=count,live_profiles=3,live_tired_settings=[0],preparations=len(comparisons),hit_clocks=bounds([x['current'] for x in hits]),changed_clocks=bounds([x['current'] for x in changed]),Sandman32_clocks=bounds([x['current'] for x in comparisons if x['match']==11 and x['dirty_rows']==32]),changed_saved_clocks=bounds([x['saved_clocks'] for x in changed]),comparison=comparisons))
    assert len(set(digests))==1
    for p in (Path(__file__),ROOT/'docs/native_guard_v118.md'):bind(p)
    release=hashlib.sha256(bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT/'src/PunchOutNativeVideo.h').decode()
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    result=dict(passed=True,goal_complete=False,ship_eligible=False,component_only=True,new_release=False,previous_goal_turn='progress',previous_checkpoint='native-delta-verification-v117.json',comparison=results,capacity=131072,profiles=14,minimum_free_bytes=2617,new_static_SRAM_bytes=0,new_caller_SRAM_bytes=0,new_SPI_bytes=0,selected_admission_window_failure_count_are_ASM=True,all_eight_calibrated_graphics_sections_byte_and_address_exact=True,new_original_ROM_execution=False,physical_preempting_ISR_executed=False,complete_application_flash_SRAM_IRQ_audio_fit_verified=False,perfect_1_to_1_Mac_mechanics_verified=False,all_performance_critical_code_in_assembly=False,full_preparation_deadline_verified=False,whole_bout_pacing_verified=False,physical_field469_verified=False,release_sha256=release,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS guard ASM v118:',len(bindings),'bindings;15936 exact C/ASM cases per compiler; original graphics/commands; changed-field deadline remains; goal ACTIVE / INCOMPLETE',flush=True)

if __name__=='__main__':main()
