#!/usr/bin/env python3
"""Bind roster display execution, stable glyph additions and exact drawing rows."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARSER=ROOT/'src/PunchOutNativeGlyph.c'
ARCHIVE=ROOT/'build/native-glyph-baseline-v53/PunchOutNativeGlyph.c'


def main():
    output=ROOT/'build/native-motion-verification-v54.json'
    output.write_text('{"passed":false,"status":"incomplete","ship_eligible":false}\n')
    bindings={};archived=0
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        assert bindings.get(str(path.resolve()),actual)==actual
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        nonlocal archived
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value.get('source_bindings',{}).items():
            source=Path(source)
            if source==PARSER and hashlib.sha256(source.read_bytes()).hexdigest()!=digest:
                source=ARCHIVE;archived+=1
            bind(source,digest)
        return value
    previous=report(ROOT/'build/native-motion-verification-v53.json')
    capture=report(ROOT/'build/native-roster-display-v54/validation.json')
    assert capture['fields']==14336 and capture['unique_snapshots']==7806
    assert capture['profiles']==list(range(14)) and capture['display_boundary']==0xa644
    assert capture['committed_hardware_height'] and not capture['post_entry_repairs']
    old=report(ROOT/'build/native-roster-glyphs-v54/validation.json')
    current=report(ROOT/'build/native-roster-glyphs-extended-v54/validation.json')
    assert old['missing_nonblank_classes']==29 and current['missing_nonblank_classes']==0
    assert current['all_observed_glyph_assets_represented'] and current['optional_extension_enabled']
    assert current['weighted_line_classification_queries']==2752512 and current['native_sprite_transfers']==1865634
    assert current['full_MMC2_renderer_trace_comparisons']==40
    assert current['sprite_heights_by_field']=={'8':8056,'16':6280}
    allocated=report(ROOT/'build/native-glyph-extended-allocated-v54/validation.json')
    assert allocated['original_classes']==214 and allocated['extension_classes']==29 and allocated['total_classes']==243
    assert allocated['original_class_ids_preserved'] and allocated['original_catalog_unchanged']
    assert allocated['extension_bytes']==342 and allocated['extension_pages']==2 and allocated['minimum_free_bytes']==5579
    parser=[report(ROOT/'build'/name/'validation.json') for name in ('native-glyph-parser-avr-v54','native-glyph-parser-gcc16-v54')]
    assert all(v['legacy_linked_binary_byte_identical'] and len(v['cases'])==2 for v in parser)
    avr=[report(ROOT/'build'/name/'validation.json') for name in ('native-glyph-extended-avr-v54','native-glyph-extended-gcc16-v54')]
    for value in avr:
        assert value['profiles']==14 and value['all_class_ids_tested_per_image']==243
        assert value['raw_select_calls']==3658 and value['line_state_calls']==662 and value['epoch_faults']==179
        assert value['real_sparse_mapper_and_extension_provider'] and value['real_kernel_SPI']
        assert value['completed_transfer_SPI_model'] and value['minimum_SPI_read_gap']>=16
        assert value['physical_stack_and_ABI_and_guards'] and value['new_extension_static_SRAM_bytes']==0
    templates=report(ROOT/'build/native-glyph-templates-v54/validation.json')
    assert templates['new_classes']==29 and templates['fine_rows']==232
    assert templates['old_rows_reused']==58 and templates['new_unique_rows']==154
    assert templates['row_clocks']==77 and templates['maximum_unpadded_clocks']==48
    assert templates['existing_font_AVR_cases']==232 and templates['new_font_AVR_cases']==620
    assert templates['new_standalone_font_bytes']==2884 and templates['original_CHR_geometry_exact']
    # The factored parser was not linked into the existing movement replay;
    # its unchanged executable and every gameplay/OAM input remain bound.
    symbols=subprocess.check_output(['nm',str(ROOT/'build/native-direct-core-v52/video.exe')],text=True)
    assert 'PO_NativeGlyph_' not in symbols
    for path in (PARSER,ROOT/'src/PunchOutNativeGlyphSelect.inc',ROOT/'src/PunchOutNativeGlyphExtend.c',
        ROOT/'src/PunchOutNativeGlyphExtend.h',ROOT/'src/PlayableNativeGlyphExtend.c',
        ROOT/'docs/native_roster_glyphs.md',Path(__file__)):bind(path)
    result=dict(passed=True,goal_complete=False,ship_eligible=False,new_release=False,release_sha256=previous['release_sha256'],
        previous_checkpoint='native-motion-verification-v53.json',archived_parser_bindings=archived,
        original_movement_replay_executable_unchanged=True,
        display_capture=dict(original_ROM_executed=True,profiles=14,fields=14336,snapshots=7806,
            boundary=0xa644,post_entry_repairs=False,committed_sprite_heights=[8,16]),
        glyph_classification=dict(weighted_line_queries=2752512,actual_C_sprite_transfers=1865634,
            missing_before=29,missing_after=0,base_classes=214,extension_classes=29,total_classes=243,
            original_class_ids_preserved=True),
        component_images=dict(format='PN52 with optional glyph extension',profiles=14,bytes_per_image=131072,
            minimum_free_bytes=5579,production_selected=False),
        AVR=dict(compilers=[v['compiler'] for v in avr],all_ids_per_image=243,raw_calls_per_compiler=3658,
            line_cases_per_compiler=662,epoch_faults_per_compiler=179,
            component_stack_bytes=[v['maximum_component_stack_bytes'] for v in avr]),
        new_templates=dict(fine_rows=232,reused=58,new_shapes=154,row_clocks=77,standalone_font_bytes=2884),
        full_native_foreground_composition_verified=False,row_program_extension_integrated=False,
        direct_record_raster_integrated=False,full_target_flash_fit_verified=False,
        field469_handoff_verified=False,whole_bout_pacing_verified=False,main_and_IRQ_stack_verified=False,
        packaging_requirement=previous['packaging_requirement'],source_bindings=bindings)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    output.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS v54:',len(bindings),'bindings;29 missing strips covered; goal ACTIVE / INCOMPLETE')


if __name__=='__main__':main()
