#!/usr/bin/env python3
"""Try a real strict core/complete-graphics link and preserve its fit evidence.

This is a sizing diagnostic, not a frontend or playable cartridge. All linker
overlap checks remain enabled; rejected output is never objcopied or packaged.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import tool
from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections

ROOT = Path(__file__).resolve().parents[1]
LOCATIONS = {'.native_complete_legacy_font': 0x800, '.native_solo_font': 0x8000,
             '.native_solo_map': 0xd000, '.native_solo_bridge': 0x7144,
             '.native_edge_font': 0x7200, '.native_edge_map': 0xe800,
             '.native_referee_font': 0x9600, '.native_referee_map': 0xc000,
             '.native_referee_bridge': 0x7e80}
CORE_ROOTS = ['PO_CoreTest_Size', 'PO_CoreTest_Begin', 'PO_TableReset', 'PO_TableByte', 'po_core_offsets']
GRAPHICS_ROOTS = ['PO_NativeSoloMac_Select', 'PO_NativeFightEdge_Select', 'PO_NativeReferee_Select',
                  'PO_NativeSoloMac_BridgePC',
                  'PO_NativeReferee_Clip', 'PO_NativeReferee_BridgePC', 'po_native_complete_legacy_start',
                  'native_solo_b_0', 'po_native_edge_blank', 'po_native_referee_font_start',
                  'PO_NativeSoloMac_Entry', 'po_native_referee_a_2']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args();out = args.output.resolve();out.mkdir(parents=True, exist_ok=True)
    (out / 'validation.json').write_text('{"passed":false,"ship_eligible":false,"goal_complete":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();digest = hashlib.sha256(raw).hexdigest()
        assert expected is None or digest == expected, path
        assert bindings.get(str(path), digest) == digest, path
        bindings[str(path)] = digest
        return raw

    for name in ('native-frame-cache-verification-v135.json',):
        report = json.loads(bind(ROOT / 'build' / name));assert report['passed']
        for path, digest in report['source_bindings'].items():bind(path, digest)
    core = ROOT / f'build/native-frame-cache-core-{args.compiler}-v135'
    graphics = ROOT / f'build/native-packed-graphics-{args.compiler}-v122'
    gproof = json.loads(bind(graphics / 'validation.json'));assert gproof['passed']
    for path, digest in gproof['source_bindings'].items():
        if path in bindings:assert bindings[path] == digest, path
        else:bind(path, digest)
    core_objects = [path.with_suffix('.o') for path in sorted(core.glob('PunchOut*.c'))]
    core_objects += [core / (stem + '.o') for stem in ('core_test', 'NativeFrameScriptStorage', 'TrainingRow', 'CrowdBlend',
                     'spiram', 'NativeMacPackedInputABI', 'NativePackedMacSequenceABI', 'NativeFrameScriptCache')]
    assert set(core_objects) == set(core.glob('*.o'))
    for path in core_objects:bind(path)

    def link(stem, objects, roots, placements, entry):
        elf = out / (stem + '.elf');mapping = out / (stem + '.map');log = out / (stem + '.log')
        assert not elf.exists(), ('Do not reuse an existing diagnostic ELF', elf)
        command = [tool('avr-gcc'), '-mmcu=atmega644', '-flto', '-nostdlib',
                   '-Wl,--relax,--gc-sections,-e,' + entry + ',-Map,' + str(mapping)]
        command += ['-Wl,-u,' + name for name in roots]
        command += [f'-Wl,--section-start={name}={address:#x}' for name, address in placements.items()]
        command += [*map(str, objects), '-lc', '-lgcc', '-o', str(elf)]
        path = out / (stem + '-command.json');path.write_text(json.dumps(command, indent=2) + '\n');bind(path)
        assert not any('no-check-sections' in x or 'allow-multiple-definition' in x for x in command)
        result = subprocess.run(command, capture_output=True, text=True)
        log.write_text(result.stdout + result.stderr);bind(log);bind(mapping)
        return elf, mapping, result

    control, _, result = link('core-control', core_objects, CORE_ROOTS, {}, 'PO_CoreTest_Frame')
    assert result.returncode == 0, result.stderr
    bind(control);binary = out / 'core-control.bin'
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(control), str(binary)], check=True)
    assert bind(binary) == bind(core / 'core.bin'), 'Retained input objects did not reproduce the tested core'
    sources = [graphics / 'complete-legacy.s', graphics / 'PackedSoloMap.s',
               ROOT / 'build/native-solo-mac-font-v71/font.s', ROOT / 'build/native-fight-edge-font-v74/font.s',
               graphics / 'PackedEdgeMap.s', ROOT / 'build/native-referee-font-v76/font.s',
               graphics / 'PackedRefereeMap.s', graphics / 'PackedSoloLookup.s', graphics / 'PackedEdgeLookup.s',
               graphics / 'PackedRefereeLookup.s', ROOT / 'src/NativeRefereeClip.s']
    gfx_objects = []
    for number, source in enumerate(sources):
        bind(source);obj = out / f'graphics-{number:02}.o'
        subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-x', 'assembler-with-cpp', '-c', str(source), '-o', str(obj)], check=True)
        bind(obj);gfx_objects.append(obj)
    gcontrol, _, result = link('graphics-control', gfx_objects, GRAPHICS_ROOTS, LOCATIONS, 'PO_NativeSoloMac_Select')
    assert result.returncode == 0, result.stderr
    observed = elf_sections(bind(gcontrol));reference = elf_sections(bind(graphics / 'graphics.elf'))
    for name in ('.text', *LOCATIONS):assert observed[name] == reference[name], ('Graphics control differs', name)
    graphics_bytes = sum(len(observed[name][1]) for name in ('.text', *LOCATIONS))
    assert graphics_bytes == 50328
    elf, mapping, result = link('combined-strict', [*core_objects, *gfx_objects], CORE_ROOTS + GRAPHICS_ROOTS, LOCATIONS, 'PO_CoreTest_Frame')
    assert result.returncode != 0 and 'overlap' in result.stderr.lower() and 'collect2: error:' in result.stderr
    assert not elf.exists(), 'A rejected link must not leave a deployable ELF'
    sections = map_sections(mapping)
    assert set(s['name'] for s in sections) == {'.text', '.data', *LOCATIONS}
    for name, address in LOCATIONS.items():
        section = next(s for s in sections if s['name'] == name)
        assert section['address'] == address and section['bytes'] == len(reference[name][1])
    intervals = sorted((s['load_address'], s['load_address'] + s['bytes'], s['name']) for s in sections)
    overlaps = [dict(left=a[2], right=b[2], start=max(a[0], b[0]), end=min(a[1], b[1]))
                for i, a in enumerate(intervals) for b in intervals[i + 1:] if max(a[0], b[0]) < min(a[1], b[1])]
    assert overlaps
    total = sum(s['bytes'] for s in sections);assert total > 61440
    for path in (Path(__file__), ROOT / 'tools/avr_tools.py', ROOT / 'tools/audit_native_row_memo_fit.py',
                 ROOT / 'tools/build_native_row_memo_packed.py'):bind(path)
    for path, digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    value = dict(passed=True, diagnostic_only=True, expected_strict_link_rejection_verified=True, compiler=args.compiler,
                 exact_tested_core_binary_reproduced=True, complete_graphics_sections_and_addresses_exact=True,
                 all_complete_graphics_retained_with_GC=True, complete_graphics_bytes=graphics_bytes,
                 combined_allocated_flash_bytes=total, application_limit=61440, excess_over_application_limit=total - 61440,
                 combined_main_text_bytes=next(s['bytes'] for s in sections if s['name'] == '.text'),
                 combined_link_returncode=result.returncode, overlaps=overlaps, sections=sections,
                 linker_overlap_checks_enabled=True, rejected_ELF_or_binary_or_UZE_produced=False,
                 renderer_frontend_kernel_audio_upper_screen_excluded=True, full_SRAM_palette_ABI_reconciled=False,
                 combined_runtime_verified=False, whole_game_feasibility_disproved=False, goal_complete=False,
                 ship_eligible=False, production_selected=False, source_bindings=bindings)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
    print('CONFIRMED strict core+complete graphics rejection:', args.compiler, total, 'bytes;', total - 61440,
          'over application limit BEFORE producer/frontend/kernel/upper screen', flush=True)


if __name__ == '__main__':main()
