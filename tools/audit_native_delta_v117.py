#!/usr/bin/env python3
"""Bind selective snapshot evidence; retain all unmet full-game requirements."""
import hashlib,json
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-delta-verification-v117.json'
    output.write_text('{"passed":false,"goal_complete":false,"ship_eligible":false}\n')
    bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest()
        assert h is None or actual==h,path
        assert bindings.get(str(path),actual)==actual,path
        bindings[str(path)]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for p,h in v['source_bindings'].items():
            if p not in bindings:bind(p,h)
            else:assert bindings[p]==h,p
        return v
    prior=report(ROOT/'build/native-bitplanes-verification-v116.json');results=[];digests=[]
    def key(c):return tuple(c[k] for k in ('family','match','snapshot_file','snapshot','tired','buffer','wide'))
    def bounds(v):return [min(v),max(v)]
    for cc,count,flash in (('avr',5,62538),('gcc16',20,61782)):
        build=report(ROOT/f'build/native-delta-renderer-{cc}-v117/validation.json')
        live=report(ROOT/f'build/native-delta-live-{cc}-v117/validation.json')
        old=report(ROOT/f'build/native-bitplanes-live-{cc}-v116/validation.json')
        protocol=report(ROOT/f'build/native-delta-protocol-{cc}-v117-final/validation.json')
        assert build['allocated_flash_bytes']==flash and flash<65536
        assert build['all_eight_calibrated_graphics_sections_exact'] and build['all_flash_ranges_nonoverlapping']
        assert next(s['bytes'] for s in build['sections'] if s['name']=='.data')==58
        assert protocol['actual_AVR'] and protocol['profiles']==14 and protocol['state_bytes']==38 and protocol['core_ABI_bytes']==34
        assert sum(protocol['counts'].values())==3224 and protocol['counts']['seeded-dirty']==256
        assert protocol['delta_faults']==348 and protocol['counts']['delta-recovery-commit']==348
        assert len(protocol['delta_classes'])==112 and {(c['match'],c['flags']) for c in protocol['delta_classes']}=={(m,f) for m in range(14) for f in range(8)}
        for c in protocol['delta_classes']:
            f=c['flags'];assert c['reads']==(211 if f&4 else 0)
            assert c['writes']==39+bool(f&1)*32+bool(f&2)*256+bool(f&4)*211
        digests.append(protocol['result_sha256'])
        assert protocol['result_sha256']=='8944d66e631b7a7e9d9e2ff89c1390e030df6e61453a8ee3b812bc850649b213'
        assert len(live['fields'])==count and live['profiles']==3
        assert live['foreground_and_semantic_rows_equal_verified_original_C'] and live['all_SPI_commands_exact']
        assert live['old_front_and_all_source_pixels_unchanged'] and live['actual_atomic_publication_executed']
        assert not live['oracle_foreground_supplied_to_AVR'] and not live['whole_bout_pacing_verified'] and not live['field469_verified']
        faults=dict(live['faults']);assert faults.pop('delta-tail-preflight-rejection')==4*count
        assert faults==old['faults']
        oldmap={key(c):c for c in old['fields']};comparisons=[];categories=Counter()
        for c in live['fields']:
            b=oldmap[key(c)]
            assert (c['semantic_sha256'],c['command_sha256'])==(b['semantic_sha256'],b['command_sha256'])
            oldupdates={u['label']:u for u in b['reuse']}
            for u in c['reuse']:
                v=oldupdates[u['label']]
                assert (u['mode'],u['dirty_rows'],u['command_writes'],u['command_sha256'])==(v['mode'],v['dirty_rows'],v['command_writes'],v['command_sha256'])
                assert sum(u['instruction_profile'].values())==u['prepare_clocks']
                reads=u['payload_reads']-v['payload_reads'];writes=u['payload_writes']-v['payload_writes'];delta=u['prepare_clocks']-v['prepare_clocks']
                assert reads in (0,-211) and writes<=0
                if reads or writes:assert delta<0
                else:assert 0<=delta<100
                categories[f'reads{reads}/writes{writes}']+=1
                comparisons.append(dict(match=c['match'],buffer=c['buffer'],wide=c['wide'],label=u['label'],mode=u['mode'],dirty_rows=u['dirty_rows'],previous=v['prepare_clocks'],current=u['prepare_clocks'],read_delta=reads,write_delta=writes,clock_delta=delta))
        hits=[x for x in comparisons if x['mode']==2];changed=[x for x in comparisons if x['mode']!=2]
        assert all(x['current']<124439 for x in hits) and all(x['current']>124439 for x in changed)
        results.append(dict(compiler=cc,component_flash=flash,component_static_data=58,caller_state_bytes=38,extra_caller_bytes=4,component_live_stack=live['maximum_stack_bytes'],protocol_stack=protocol['maximum_stack_bytes'],protocol_cases=3224,protocol_delta_classes=112,protocol_commit_interruptions=348,tail_alias_rejections=4*count,live_base_fields=count,live_profiles=3,live_tired_settings=[0],preparations=len(comparisons),hit_clocks=bounds([x['current'] for x in hits]),changed_clocks=bounds([x['current'] for x in changed]),Sandman32_clocks=bounds([x['current'] for x in comparisons if x['match']==11 and x['dirty_rows']==32]),bookkeeping_overhead=bounds([x['clock_delta'] for x in comparisons if not x['read_delta'] and not x['write_delta']]),saved_clocks=bounds([-x['clock_delta'] for x in comparisons if x['read_delta'] or x['write_delta']]),SPI_delta_categories=dict(categories),comparison=comparisons))
    assert len(set(digests))==1
    for p in (Path(__file__),ROOT/'docs/native_delta_v117.md'):bind(p)
    release=hashlib.sha256(bind(ROOT/'dist/128k/PUNCHOUT.UZE',prior['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT/'src/PunchOutNativeVideo.h').decode()
    for p,h in bindings.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
    result=dict(passed=True,goal_complete=False,ship_eligible=False,component_only=True,new_release=False,previous_goal_turn='progress',previous_checkpoint='native-bitplanes-verification-v116.json',comparison=results,capacity=131072,profiles=14,minimum_free_bytes=2617,extra_caller_SRAM_bytes=4,new_static_SRAM_bytes=0,new_SPI_bytes=0,selected_conditional_commit_is_C=True,existing_checksum_mapper_row_batching_remain_ASM=True,caller_transaction_inputs_must_remain_immutable=True,complete_snapshot_bytes_and_conditional_transfer_addresses_verified=True,ready_last_interrupt_recovery_verified=True,all_eight_calibrated_graphics_sections_byte_and_address_exact=True,new_original_ROM_execution=False,complete_application_flash_SRAM_IRQ_audio_fit_verified=False,perfect_1_to_1_Mac_mechanics_verified=False,all_performance_critical_code_in_assembly=False,full_preparation_deadline_verified=False,whole_bout_pacing_verified=False,physical_field469_verified=False,release_sha256=release,packaging_requirement=prior['packaging_requirement'],source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS selective snapshot v117:',len(bindings),'bindings; exact snapshots/commands,348 interrupted commits per compiler; changed-field deadline remains; goal ACTIVE / INCOMPLETE',flush=True)

if __name__=='__main__':main()
