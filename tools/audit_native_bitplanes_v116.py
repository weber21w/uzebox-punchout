#!/usr/bin/env python3
"""Bind eight-lane mapper evidence without weakening the whole-game gates."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-bitplanes-verification-v116.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert h is None or h==actual,path
        assert bindings.get(str(path),actual)==actual,path
        bindings[str(path)]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for p,h in v['source_bindings'].items():
            if p not in bindings:bind(p,h)
            else:assert bindings[p]==h,p
        return v
    prior=report(ROOT/'build/native-snapshot-asm-verification-v115.json')
    results=[]
    def key(c):return tuple(c[k] for k in ('family','match','snapshot_file','snapshot','tired','buffer','wide'))
    def bounds(xs):return [min(xs),max(xs)]
    for cc,fields in (('avr',5),('gcc16',20)):
        build=report(ROOT/f'build/native-bitplanes-renderer-{cc}-v116/validation.json')
        oldbuild=report(ROOT/f'build/native-snapshot-asm-renderer-{cc}-v115/validation.json')
        unit=report(ROOT/f'build/native-field-bitplanes-unit-{cc}-v116/validation.json')
        live=report(ROOT/f'build/native-bitplanes-live-{cc}-v116/validation.json')
        old=report(ROOT/f'build/native-snapshot-asm-live-{cc}-v115/validation.json')
        assert build['allocated_flash_bytes']==oldbuild['allocated_flash_bytes']+8
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert build['allocated_flash_bytes']<65536
        assert next(s['bytes'] for s in build['sections'] if s['name']=='.data')==58
        assert unit['fields']==1883 and unit['fuzz_fields']==256 and unit['captured_distinct_fields']==143
        assert unit['pattern_address_line_comparisons']==451920 and unit['actual_query_comparisons']==22510
        assert unit['foreground_key_comparisons']==11639 and unit['group_mask_comparisons']==33894
        assert unit['invalid_cases']==21 and unit['background_IRQ_faults']==4
        assert unit['maximum_component_stack_bytes']==20 and unit['maximum_query_clocks']==84
        assert unit['actual_AVR_and_physical_stack'] and unit['ABI_OAM_and_workspace_guards']
        assert unit['new_SPI_bytes']==unit['new_static_SRAM_bytes']==0
        assert len(live['fields'])==fields and live['profiles']==3
        assert live['foreground_and_semantic_rows_equal_verified_original_C'] and live['all_SPI_commands_exact']
        assert live['old_front_and_all_source_pixels_unchanged'] and live['actual_atomic_publication_executed']
        assert not live['oracle_foreground_supplied_to_AVR'] and not live['whole_bout_pacing_verified']
        assert not live['field469_verified'] and not live['full_preparation_deadline_verified']
        assert live['faults']==old['faults'] and live['maximum_stack_bytes']==old['maximum_stack_bytes']
        oldmap={key(c):c for c in old['fields']};comparisons=[]
        for c in live['fields']:
            b=oldmap[key(c)]
            assert (c['semantic_sha256'],c['command_sha256'])==(b['semantic_sha256'],b['command_sha256'])
            assert c['mapper_clocks']<b['mapper_clocks'] and c['prepare_clocks']<b['prepare_clocks']
            oldupdates={u['label']:u for u in b['reuse']}
            for u in c['reuse']:
                v=oldupdates[u['label']]
                exact=('mode','dirty_rows','payload_reads','payload_writes','command_writes','command_sha256')
                assert tuple(u[k] for k in exact)==tuple(v[k] for k in exact)
                assert sum(u['instruction_profile'].values())==u['prepare_clocks']
                assert u['prepare_clocks']<=v['prepare_clocks']
                if u['mode']!=2:assert u['prepare_clocks']<v['prepare_clocks']
                comparisons.append(dict(match=c['match'],buffer=c['buffer'],wide=c['wide'],label=u['label'],mode=u['mode'],dirty_rows=u['dirty_rows'],previous=v['prepare_clocks'],current=u['prepare_clocks']))
        hits=[x for x in comparisons if x['mode']==2];changed=[x for x in comparisons if x['mode']!=2]
        assert all(x['current']<124439 for x in hits) and all(x['current']>124439 for x in changed)
        results.append(dict(compiler=cc,component_flash=build['allocated_flash_bytes'],component_static_data=58,component_live_stack=live['maximum_stack_bytes'],unit_fields=1883,pattern_fetch_line_comparisons=451920,live_base_fields=fields,live_profiles=3,live_tired_settings=[0],preparations=len(comparisons),unchanged_clocks=bounds([x['current'] for x in hits]),changed_clocks=bounds([x['current'] for x in changed]),Sandman32_clocks=bounds([x['current'] for x in comparisons if x['match']==11 and x['dirty_rows']==32]),mapper_clock_pairs=[dict(match=c['match'],old=oldmap[key(c)]['mapper_clocks'],new=c['mapper_clocks']) for c in live['fields']],comparison=comparisons))
    for p in (Path(__file__),ROOT/'docs/native_bitplanes_v116.md'):bind(p)
    release=hashlib.sha256(bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT/'src/PunchOutNativeVideo.h').decode()
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    result=dict(passed=True,goal_complete=False,ship_eligible=False,component_only=True,new_release=False,previous_goal_turn='progress',previous_checkpoint='native-snapshot-asm-verification-v115.json',comparison=results,capacity=131072,profiles=14,minimum_free_bytes=2617,new_static_SRAM_bytes=0,new_SPI_bytes=0,sprite_count_scratch_bytes=120,caller_workspace_bytes_unchanged=448,first_eight_saturation_original_pattern_fetch_model_verified=True,original_ROM_captured_fields_used=True,new_original_ROM_execution=False,all_eight_calibrated_graphics_sections_byte_and_address_exact=True,complete_application_flash_SRAM_IRQ_audio_fit_verified=False,perfect_1_to_1_Mac_mechanics_verified=False,all_performance_critical_code_in_assembly=False,full_preparation_deadline_verified=False,whole_bout_pacing_verified=False,physical_field469_verified=False,release_sha256=release,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS bitplane mapper v116:',len(bindings),'bindings; exact sprite evaluation/commands; changed-field deadline still missed; goal ACTIVE / INCOMPLETE',flush=True)

if __name__=='__main__':main()
