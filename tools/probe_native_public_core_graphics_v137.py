#!/usr/bin/env python3
"""Measure real public gameplay exports with complete graphics, without test roots."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool
from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
from pose_avr_test_cpu import load
from probe_native_core_graphics_fit_v136 import LOCATIONS, GRAPHICS_ROOTS

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_ROOTS = ['PO_Init', 'PO_StartMatch', 'PO_SetInput', 'PO_Frame', 'PO_RamRead8', 'PO_RamWrite8',
                'PO_TableReset', 'PO_TableByte']
TEST_ROOTS = ['PO_CoreTest_Begin', 'PO_CoreTest_Frame', 'PO_CoreTest_Size', 'po_core_offsets']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args();out = args.output.resolve();out.mkdir(exist_ok=False)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or expected == digest, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    previous = json.loads(bind(ROOT / 'build/native-core-graphics-fit-verification-v136.json'))
    assert previous['passed']
    for path, digest in previous['source_bindings'].items():bind(path, digest)
    baseline = ROOT / f'build/native-core-graphics-fit-{args.compiler}-v136-r1'
    old = json.loads(bind(baseline / 'validation.json'));assert old['passed']
    core = ROOT / f'build/native-frame-cache-core-{args.compiler}-v135'
    objects = [p.with_suffix('.o') for p in sorted(core.glob('PunchOut*.c'))]
    objects += [core / (name + '.o') for name in ('core_test', 'NativeFrameScriptStorage', 'TrainingRow',
                  'CrowdBlend', 'spiram', 'NativeMacPackedInputABI', 'NativePackedMacSequenceABI', 'NativeFrameScriptCache')]
    assert set(objects) == set(core.glob('*.o'))
    graphics_objects = [baseline / f'graphics-{n:02}.o' for n in range(11)]
    for path in objects + graphics_objects:bind(path)
    sections = elf_sections(bind(baseline / 'graphics-control.elf'))
    assert sum(len(sections[name][1]) for name in ('.text', *LOCATIONS)) == 50328

    def link(stem, selected, graphics):
        target = out / (stem + '.elf');mapping = out / (stem + '.map')
        roots = PUBLIC_ROOTS + (GRAPHICS_ROOTS if graphics else [])
        command = [tool('avr-gcc'), '-mmcu=atmega644', '-flto', '-nostdlib',
                   '-Wl,--relax,--gc-sections,-e,PO_Frame,-Map,' + str(mapping)]
        command += ['-Wl,-u,' + name for name in roots]
        if graphics:command += [f'-Wl,--section-start={name}={at:#x}' for name, at in LOCATIONS.items()]
        command += [*map(str, selected), '-lc', '-lgcc', '-o', str(target)]
        path = out / (stem + '-command.json');path.write_text(json.dumps(command, indent=2) + '\n');bind(path)
        result = subprocess.run(command, capture_output=True, text=True)
        log = out / (stem + '.log');log.write_text(result.stdout + result.stderr);bind(log);bind(mapping)
        return target, mapping, result

    control, control_map, result = link('public-core', objects, False)
    assert result.returncode == 0, result.stderr
    bind(control);_, symbols = load(control)
    assert all(name in symbols for name in PUBLIC_ROOTS)
    assert not any(any(name.startswith(test) for test in TEST_ROOTS) for name in symbols)
    assert symbols['PO_Input_Poll'] == symbols['PO_NativeMacPackedInput_Poll']
    assert symbols['PO_MacSequence_Frame'] == symbols['PO_NativePackedMacSequence_Frame']
    assert 'PO_NativeFrameScript_Read' in symbols and 'PO_NativeFrameScript_ReadBlock' in symbols
    assert not any('kFrameScriptBank' in name for name in symbols)
    assert symbols['__data_end'] - symbols['__data_start'] == 2
    assert symbols['__bss_end'] - symbols['__bss_start'] == 35
    control_sections = map_sections(control_map)
    assert {s['name'] for s in control_sections} == {'.text', '.data'}
    public_bytes = sum(s['bytes'] for s in control_sections)
    target, mapping, result = link('public-combined-strict', objects + graphics_objects, True)
    assert result.returncode != 0 and 'overlap' in result.stderr.lower() and 'collect2: error:' in result.stderr
    assert not target.exists()
    combined = map_sections(mapping)
    assert {s['name'] for s in combined} == {'.text', '.data', *LOCATIONS}
    for name, at in LOCATIONS.items():
        section = next(s for s in combined if s['name'] == name)
        assert section['address'] == section['load_address'] == at and section['bytes'] == len(sections[name][1])
    total = sum(s['bytes'] for s in combined);assert total > 61440
    for path in (Path(__file__), ROOT / 'tools/avr_tools.py', ROOT / 'tools/audit_native_row_memo_fit.py',
                 ROOT / 'tools/build_native_row_memo_packed.py', ROOT / 'tools/pose_avr_test_cpu.py'):
        bind(path)
    for path, expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    value = dict(passed=True, diagnostic_only=True, compiler=args.compiler,
                 retained_original_tested_objects=True, public_exports=PUBLIC_ROOTS,
                 all_test_entry_points_and_offset_table_discarded=True,
                 original_ASM_input_and_Mac_sequence_and_frame_cache_retained=True,
                 public_core_allocated_flash_bytes=public_bytes, public_core_sections=control_sections,
                 complete_graphics_bytes=50328, combined_allocated_flash_bytes=total,
                 combined_sections=combined, application_limit=61440, excess_over_application_limit=total - 61440,
                 tested_harness_combined_bytes=old['combined_allocated_flash_bytes'],
                 reduction_vs_tested_harness_link=old['combined_allocated_flash_bytes'] - total,
                 static_initialized_bytes=2, static_bss_bytes=35,
                 all_complete_graphics_input_objects_unchanged=True, all_fixed_graphics_sections_retained=True,
                 linker_overlap_checks_enabled=True, expected_strict_link_rejection_verified=True,
                 rejected_combined_ELF_or_binary_or_UZE_produced=False,
                 original_game_start_and_optional_render_state_API_retained=True,
                 renderer_frontend_kernel_audio_upper_screen_excluded=True,
                 production_selected=False, combined_runtime_verified=False, public_API_runtime_verified=False,
                 full_SRAM_palette_ABI_reconciled=False, whole_game_feasibility_disproved=False,
                 goal_complete=False, ship_eligible=False, source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
    print('CONFIRMED public API core+complete graphics rejection:', args.compiler,
          public_bytes, 'core bytes;', total, 'combined;', total - 61440, 'over application limit', flush=True)


if __name__ == '__main__':main()
