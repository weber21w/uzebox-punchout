#!/usr/bin/env python3
"""Verify strict rejected target links and the exact independent controls."""
import hashlib
import json
from pathlib import Path

from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
from probe_native_core_graphics_fit_v136 import LOCATIONS, GRAPHICS_ROOTS, CORE_ROOTS

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / 'build/native-core-graphics-fit-verification-v136.json'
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

    previous = report(ROOT / 'build/native-frame-cache-verification-v135.json')
    results = []
    for cc, expected in (('avr', 80942), ('gcc16', 81216)):
        folder = ROOT / f'build/native-core-graphics-fit-{cc}-v136-r1'
        value = report(folder / 'validation.json')
        for name in ('diagnostic_only', 'expected_strict_link_rejection_verified',
                     'exact_tested_core_binary_reproduced', 'complete_graphics_sections_and_addresses_exact',
                     'all_complete_graphics_retained_with_GC', 'linker_overlap_checks_enabled',
                     'renderer_frontend_kernel_audio_upper_screen_excluded'):
            assert value[name], name
        for name in ('rejected_ELF_or_binary_or_UZE_produced', 'combined_runtime_verified',
                     'whole_game_feasibility_disproved', 'full_SRAM_palette_ABI_reconciled',
                     'goal_complete', 'ship_eligible', 'production_selected'):
            assert not value[name], name
        assert value['compiler'] == cc and value['combined_link_returncode'] != 0
        assert value['application_limit'] == 61440 and value['combined_allocated_flash_bytes'] == expected
        assert value['excess_over_application_limit'] == expected - 61440
        assert value['sections'] == map_sections(folder / 'combined-strict.map')
        assert sum(s['bytes'] for s in value['sections']) == expected
        assert value['complete_graphics_bytes'] == 50328
        observed = elf_sections(bind(folder / 'graphics-control.elf'))
        original = elf_sections(bind(ROOT / f'build/native-packed-graphics-{cc}-v122/graphics.elf'))
        for name in ('.text', *LOCATIONS):assert observed[name] == original[name], name
        assert sum(len(observed[name][1]) for name in ('.text', *LOCATIONS)) == 50328
        assert bind(folder / 'core-control.bin') == bind(ROOT / f'build/native-frame-cache-core-{cc}-v135/core.bin')
        for stem in ('core-control', 'graphics-control', 'combined-strict'):
            command = json.loads(bind(folder / (stem + '-command.json')))
            assert '-mmcu=atmega644' in command and '-flto' in command and '-nostdlib' in command
            assert any('--relax,--gc-sections,' in arg for arg in command)
            assert not any(x in arg for arg in command for x in ('no-check-sections', 'allow-multiple-definition', '--defsym', '-Ttext', '--script'))
            roots = CORE_ROOTS if stem == 'core-control' else GRAPHICS_ROOTS if stem == 'graphics-control' else CORE_ROOTS + GRAPHICS_ROOTS
            assert all('-Wl,-u,' + name in command for name in roots)
        log = bind(folder / 'combined-strict.log').decode()
        assert 'overlaps section .text' in log and 'collect2: error:' in log
        assert value['overlaps'] and all(o['start'] < o['end'] for o in value['overlaps'])
        assert not any((folder / ('combined-strict' + suffix)).exists() for suffix in ('.elf', '.bin', '.uze', '.UZE'))
        results.append({key: value[key] for key in ('compiler', 'combined_allocated_flash_bytes',
                        'excess_over_application_limit', 'combined_main_text_bytes', 'sections', 'overlaps')})
    for path in (Path(__file__), ROOT / 'tools/probe_native_core_graphics_fit_v136.py',
                 ROOT / 'docs/native_core_graphics_fit_v136.md'):
        bind(path)
    release = hashlib.sha256(bind(ROOT / 'dist/128k/PUNCHOUT.UZE', previous['release_sha256'])).hexdigest()
    assert '#define PO_NATIVE_VIDEO 0' in bind(ROOT / 'src/PunchOutNativeVideo.h').decode()
    for path, expected in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected, path
    result = dict(passed=True, diagnostic_only=True, strict_rejected_links_verified=True,
                  complete_graphics_exact_controls=True, original_tested_core_exact_controls=True,
                  test_initialization_still_in_retained_core=True, public_API_footprint_not_yet_measured=True,
                  actual_combined_runtime_verified=False, full_goal_complete=False, goal_complete=False,
                  ship_eligible=False, production_selected=False, new_release=False,
                  release_sha256=release, compilers=results, source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS strict core/graphics fit audit:', len(bindings), 'bindings; no deployable joint output', flush=True)


if __name__ == '__main__':main()
