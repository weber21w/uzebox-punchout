#!/usr/bin/env python3
"""Audit public gameplay roots and strict complete-graphics link rejection."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
from pose_avr_test_cpu import load
from probe_native_core_graphics_fit_v136 import LOCATIONS, GRAPHICS_ROOTS
from probe_native_public_core_graphics_v137 import PUBLIC_ROOTS, TEST_ROOTS

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-public-core-graphics-verification-v137.json'
    output.write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    def report(path):
        value = json.loads(bind(path));assert value['passed'], path
        for name, digest in value['source_bindings'].items():bind(name, digest)
        return value

    previous = report(ROOT / 'build/native-core-graphics-fit-verification-v136.json')
    results = []
    for cc, public_bytes, joint in (('avr', 30472, 80804), ('gcc16', 30890, 81218)):
        folder = ROOT / f'build/native-public-core-graphics-{cc}-v137'
        value = report(folder / 'validation.json')
        for name in ('diagnostic_only', 'retained_original_tested_objects',
                     'all_test_entry_points_and_offset_table_discarded',
                     'original_ASM_input_and_Mac_sequence_and_frame_cache_retained',
                     'all_complete_graphics_input_objects_unchanged', 'all_fixed_graphics_sections_retained',
                     'linker_overlap_checks_enabled', 'expected_strict_link_rejection_verified',
                     'original_game_start_and_optional_render_state_API_retained',
                     'renderer_frontend_kernel_audio_upper_screen_excluded'):
            assert value[name], name
        for name in ('production_selected', 'combined_runtime_verified', 'public_API_runtime_verified',
                     'rejected_combined_ELF_or_binary_or_UZE_produced', 'full_SRAM_palette_ABI_reconciled',
                     'whole_game_feasibility_disproved', 'goal_complete', 'ship_eligible'):
            assert not value[name], name
        assert value['compiler'] == cc and value['public_exports'] == PUBLIC_ROOTS
        assert value['public_core_allocated_flash_bytes'] == public_bytes
        assert value['combined_allocated_flash_bytes'] == joint and value['complete_graphics_bytes'] == 50328
        assert value['application_limit'] == 61440 and value['excess_over_application_limit'] == joint - 61440
        old = next(v for v in previous['compilers'] if v['compiler'] == cc)
        assert value['tested_harness_combined_bytes'] == old['combined_allocated_flash_bytes']
        assert value['reduction_vs_tested_harness_link'] == old['combined_allocated_flash_bytes'] - joint
        assert value['public_core_sections'] == map_sections(folder / 'public-core.map')
        assert value['combined_sections'] == map_sections(folder / 'public-combined-strict.map')
        assert sum(s['bytes'] for s in value['public_core_sections']) == public_bytes
        assert sum(s['bytes'] for s in value['combined_sections']) == joint
        _, symbols = load(folder / 'public-core.elf')
        assert all(name in symbols for name in PUBLIC_ROOTS)
        assert not any(any(name.startswith(test) for test in TEST_ROOTS) for name in symbols)
        assert symbols['PO_Input_Poll'] == symbols['PO_NativeMacPackedInput_Poll']
        assert symbols['PO_MacSequence_Frame'] == symbols['PO_NativePackedMacSequence_Frame']
        assert all(name in symbols for name in ('PO_NativeFrameScript_Read', 'PO_NativeFrameScript_ReadBlock'))
        assert not any('kFrameScriptBank' in name for name in symbols)
        assert symbols['__data_end'] - symbols['__data_start'] == value['static_initialized_bytes'] == 2
        assert symbols['__bss_end'] - symbols['__bss_start'] == value['static_bss_bytes'] == 35
        reference = elf_sections(bind(ROOT / f'build/native-core-graphics-fit-{cc}-v136-r1/graphics-control.elf'))
        for name, at in LOCATIONS.items():
            section = next(s for s in value['combined_sections'] if s['name'] == name)
            assert section['address'] == section['load_address'] == at and section['bytes'] == len(reference[name][1])
        for stem in ('public-core', 'public-combined-strict'):
            command = json.loads(bind(folder / (stem + '-command.json')))
            assert '-mmcu=atmega644' in command and '-flto' in command and '-nostdlib' in command
            assert any('--relax,--gc-sections,-e,PO_Frame,' in arg for arg in command)
            assert all('-Wl,-u,' + name in command for name in PUBLIC_ROOTS)
            assert not any(any(test in arg for test in TEST_ROOTS) for arg in command)
            assert not any(token in arg for arg in command for token in ('no-check-sections', 'allow-multiple-definition', '--defsym', '-Ttext', '--script'))
            if stem == 'public-combined-strict':assert all('-Wl,-u,' + name in command for name in GRAPHICS_ROOTS)
        log = bind(folder / 'public-combined-strict.log').decode()
        assert 'overlaps section .text' in log and 'collect2: error:' in log
        assert not any((folder / ('public-combined-strict' + suffix)).exists() for suffix in ('.elf', '.bin', '.uze', '.UZE'))
        results.append({key: value[key] for key in ('compiler', 'public_core_allocated_flash_bytes',
                        'combined_allocated_flash_bytes', 'excess_over_application_limit', 'reduction_vs_tested_harness_link')})
    for path in (Path(__file__), ROOT / 'tools/probe_native_public_core_graphics_v137.py',
                 ROOT / 'docs/native_public_core_graphics_v137.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    result = dict(passed=True, diagnostic_only=True, public_game_initialization_and_frame_API_retained=True,
                  no_test_entry_points_retained=True, strict_rejected_links_verified=True,
                  complete_graphics_original_objects_and_sections_retained=True,
                  runtime_verified=False, whole_game_feasibility_disproved=False,
                  full_goal_complete=False, goal_complete=False, ship_eligible=False,
                  production_selected=False, new_release=False, release_sha256=release,
                  compilers=results, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS public core/graphics fit audit:', len(bindings), 'bindings; test roots removed, joint output rejected', flush=True)


if __name__ == '__main__':main()
