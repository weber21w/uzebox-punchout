#!/usr/bin/env python3
"""Connect component evidence to real packrom and executable drawing requirements.

An audit PASS means the findings were checked, not that a full game can ship.
The current component intentionally fails the full-target shipping gates.
"""
import hashlib,json,re
from pathlib import Path
from pose_avr_test_cpu import load,run
from test_native_mac_composite_rows import REGS
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/'build/native-shipping-gates-v120.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        assert bindings.get(str(path),actual)==actual,path;bindings[str(path)]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for p,h in v['source_bindings'].items():
            if p not in bindings:bind(p,h)
            else:assert bindings[p]==h,p
        return v
    previous=report(ROOT/'build/native-sparse-verification-v119.json')
    packrom=ROOT.parent.parent/'tools/packrom/packrom.cpp';source=bind(packrom).decode()
    limit=int(re.search(r'#define\s+MAX_PROG_SIZE\s+(\d+)',source)[1]);assert limit==61440
    assert 'addr < MAX_PROG_SIZE' in source and 'which are being ignored' in source
    validator=bind(ROOT/'tools/validate_triplet_campaign_release.py').decode();assert '<=61440' in validator
    # Reconstruct the actual legacy drawing dependencies used by the current
    # immutable Mac map. These dependencies were never included in the new
    # producer's .text; its command-equivalence proof does not assert they were.
    golden={}
    for path in (ROOT/'build/native-components-avr-v42/Playable.elf',ROOT/'build/native-extended-rows-v55/extension.elf',ROOT/'build/native-solo-mac-font-v71/solo.elf'):
        bind(path);program,_=load(path);golden.update(program)
    choices=json.loads(bind(ROOT/'build/native-solo-mac-font-v71/choices.json'))
    models=json.loads(bind(ROOT/'build/native-fight-row-gaps-v70/pure-Mac-templates.json'))
    rows=[(c,m) for c,m in zip(choices,models) if not c['dual']];assert len(rows)==1225
    touched=set()
    def fixture(c,model):
        mem=bytearray([165])*65536;mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
        regs={i:0 for i in range(32)};regs.update({reg:color for color,reg in REGS.items()});regs.update({1:0,3:0,4:0,5:9,28:c['x'],29:9})
        expected=bytearray([165]*224)
        for x,color,lookup in model['points']:assert not lookup;expected[x]=regs[REGS[color]]
        return mem,regs,bytes(expected)
    for c,model in rows:
        mem,regs,expected=fixture(c,model);trace=[]
        _,clock,_,_,_=run(golden,c['pc']*2,mem,0,0,0,0,registers=regs,hardware_stack=True,max_steps=2000,instruction_hook=lambda pc,*rest:trace.append(pc))
        assert clock==77 and mem[0x900:0x9e0]==expected;touched.update(trace)
    legacy_bytes=sum(golden[pc][2] for pc in touched);assert legacy_bytes==13520
    results=[];relocation_hashes=[];font_hashes=[]
    for cc in ('avr','gcc16'):
        folder=ROOT/f'build/native-sparse-renderer-{cc}-v119';component=report(folder/'validation.json')
        font_folder=ROOT/f'build/native-legacy-font-{cc}-v120';font=report(font_folder/'validation.json')
        assert font['font_bytes']==13520 and font['legacy_rows']==1225 and font['actual_pixel_ABI_cases']==4900 and font['drawing_clocks']==77
        assert font['all_static_control_flow_targets_relocated'] and font['absolute_CALL_JMP_widths_preserved'] and font['linker_relaxation_enabled']
        assert not font['runtime_integrated'] and not font['complete_app_fit_verified']
        relocation_hashes.append(hashlib.sha256(bind(font_folder/'relocations.json')).hexdigest());font_hashes.append(hashlib.sha256(bind(font_folder/'legacy-font.bin')).hexdigest())
        assert (font_folder/'legacy-font.bin').stat().st_size==font['font_bytes']
        relocation=json.loads((font_folder/'relocations.json').read_text());assert set(relocation)=={str(c['pc']) for c,m in rows}
        program,symbols=load(folder/'renderer.elf');flash=bind(folder/'renderer.bin').ljust(65536,b'\0')
        spans=component['sections'];outside=[dict(section=s['name'],start=max(s['load_address'],limit),end=s['load_address']+s['bytes'],bytes=s['load_address']+s['bytes']-max(s['load_address'],limit)) for s in spans if s['load_address']+s['bytes']>limit]
        assert all(s['bytes']>0 for s in outside)
        high=max(s['load_address']+s['bytes'] for s in spans)
        mismatches=[pc for pc in sorted(touched) if program.get(pc)!=golden[pc]];assert mismatches
        c,model=rows[0];mem,regs,expected=fixture(c,model);failure=None;clocks=None
        try:
            _,clocks,_,_,_=run(program,c['pc']*2,mem,0,0,0,0,registers=regs,flash=flash,hardware_stack=True,max_steps=300)
        except Exception as error:failure=dict(kind=type(error).__name__,message=str(error))
        draw_compatible=failure is None and clocks==77 and mem[0x900:0x9e0]==expected
        assert not draw_compatible
        results.append(dict(compiler=cc,component_allocated_flash=component['allocated_flash_bytes'],packrom_limit=limit,component_allocated_excess=max(0,component['allocated_flash_bytes']-limit),highest_component_load_end=high,bytes_in_boot_reserved_addresses=sum(v['bytes'] for v in outside),outside_program_sections=outside,required_legacy_draw_instruction_addresses=len(touched),required_legacy_draw_bytes=legacy_bytes,missing_or_different_calibrated_instructions=len(mismatches),same_address_legacy_pixel_ABI_verified=False,first_legacy_draw_witness=dict(class_id=c['class_id'],fine=c['fine'],word_pc=c['pc'],expected_clocks=77,actual_clocks=clocks,failure=failure),relocated_font_bytes=font['font_bytes'],relocated_font_pixel_ABI_cases=font['actual_pixel_ABI_cases'],relocated_font_entry_count=font['unique_entry_points'],relocated_font_stack=font['maximum_draw_stack_bytes'],relocated_font_pixel_digest=font['result_sha256'],separate_component_plus_legacy_instruction_bytes=component['allocated_flash_bytes']+legacy_bytes,combined_size_is_not_an_infeasibility_lower_bound=True,full_game_audio_kernel_not_added=True,all_shipping_gates_pass=False))
    assert len(set(relocation_hashes))==len(set(font_hashes))==1
    for path in (Path(__file__),ROOT/'tools/build_native_legacy_font_v120.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'docs/native_shipping_gates_v120.md'):bind(path)
    release=hashlib.sha256(bind(ROOT/'dist/128k/PUNCHOUT.UZE',previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT/'src/PunchOutNativeVideo.h').decode()
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,audit_only=True,goal_complete=False,ship_eligible=False,new_release=False,previous_goal_turn='progress',previous_checkpoint='native-sparse-verification-v119.json',packrom_program_limit=limit,boot_reserved_flash_bytes=4096,current_components_packageable=False,prior_component_64KiB_checks_do_not_prove_packrom_fit=True,calibrated_legacy_Mac_rows=1225,actual_missing_dependency_pixel_bytes_verified=legacy_bytes,relocated_legacy_font_implemented=True,relocation_pixel_ABI_cases_per_compiler=4900,draw_clocks=77,relocation_full_game_integration_verified=False,all_original_graphics_in_current_component_raster_verified=False,comparison=results,current_field469_and_whole_bout_verified=False,perfect_1_to_1_Mac_mechanics_verified=False,full_preparation_deadline_verified=False,complete_application_fit_verified=False,all_performance_critical_code_in_assembly=False,infeasibility_proved=False,single_padded_UZE_dependency_requirement_preserved=True,release_sha256=release,source_bindings=bindings)
    output.write_text(json.dumps(result,indent=2)+'\n');print('PASS full-target audit:',len(bindings),'bindings;60KiB packrom limit;13,520B relocated legacy dependency verified; shipping gates FAIL; goal ACTIVE / INCOMPLETE',flush=True)

if __name__=='__main__':main()
