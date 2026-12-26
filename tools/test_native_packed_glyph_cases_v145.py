#!/usr/bin/env python3
"""Execute every packed case lookup against the original compiled draw stencils.

All current compiled stencils and referee clips are compared with the old
executed shader. This is a producer leaf, not a full OAM/frame implementation.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import subprocess

from avr_tools import tool
from audit_native_row_memo_fit import elf_sections
from build_native_row_memo_packed import map_sections
from native_tagged_glyphs_v144 import colors, color, clipped_referee
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]
DRAW = 'PO_NativeTaggedGlyph_Draw'
CASE = 'PO_NativePackedGlyph_DrawCase'
PALETTE = 'PO_NativeTaggedGlyph_BuildPalette'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    args = parser.parse_args()
    out = ROOT / f'build/native-packed-glyph-decoder-{args.compiler}-v145'
    out.mkdir(exist_ok=True)
    output = out / 'validation.json'
    output.write_text('{"passed":false,"ship_eligible":false}\n')
    bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve()
        raw = path.read_bytes(); h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    catalog_dir = ROOT / f'build/native-packed-glyph-cases-{args.compiler}-v145'
    proof = json.loads(bind(catalog_dir / 'validation.json')); assert proof['passed']
    for path, sha in proof['source_bindings'].items():
        bind(path, sha)
    manifest = json.loads(bind(catalog_dir / 'catalog.json'))
    cases = manifest['cases']; roles = manifest['roles']
    assert len(cases) == 3671 and len(roles) == 12
    source = ROOT / 'src/NativeTaggedGlyph.s'
    header = ROOT / 'src/NativeTaggedGlyph.h'
    bind(source); bind(header)
    case_source = ROOT / 'src/NativePackedGlyphCase.s'
    case_header = ROOT / 'src/NativePackedGlyphCase.h'
    bind(case_source); bind(case_header)
    obj = out / 'glyph.o'; catalog_obj = out / 'catalog.o'; case_obj = out / 'case.o'
    elf = out / 'glyph.elf'; binary = out / 'glyph.bin'
    for src, dst in ((source, obj), (case_source, case_obj), (catalog_dir / 'catalog.S', catalog_obj)):
        subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-x', 'assembler-with-cpp', '-c',
                        str(src), '-o', str(dst)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib',
                    '-Wl,--relax,--gc-sections,-e,' + CASE + ',-u,' + PALETTE,
                    str(case_obj), str(obj), str(catalog_obj), '-o', str(elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(elf), str(binary)], check=True)
    for p in (obj, case_obj, catalog_obj, elf, binary): bind(p)
    code = binary.read_bytes(); flash = code.ljust(65536, b'\0')
    program, symbols = load(elf)
    assert symbols['PO_NativeTaggedCatalog_CaseCount'] == len(cases)
    data_base = symbols['PO_NativeTaggedCatalog_Data']
    case_base = symbols['PO_NativePackedGlyph_Cases']
    role_base = symbols['PO_NativeTaggedCatalog_Roles']
    assert flash[data_base:data_base + 13410] == bind(catalog_dir / 'catalog.bin')
    assert flash[case_base:case_base + 9203] == bind(catalog_dir / 'case-map.bin')
    assert flash[role_base:role_base + 24] == bind(catalog_dir / 'roles.bin')
    base = bytearray((i * 29 + 17) & 255 for i in range(65536))
    base[0x5d:0x5f] = (4351).to_bytes(2, 'little')
    seed = 0x46914402; rng = random.Random(seed); counts = Counter()
    cycles = Counter(); palette_cycles = Counter(); digest = hashlib.sha256()
    peak_stack = 0; palette_cache = {}; executed_ids = set()

    def execute(entry, mem, registers, wanted, readable, flash_allowed, image=flash, good=True,
                expected=None, stack_limit=8, source_program=program, source_symbols=symbols):
        nonlocal peak_stack
        before = bytes(mem); lpm = []; final = {}
        registers = {**{r: rng.randrange(256) for r in range(32)}, 1: 0, **registers}

        def trace(pc, clock, r, memory):
            if source_program[pc][0] == 'lpm':
                lpm.append(r[30] + 256 * r[31])

        _, clocks, _, writes, reads = run(source_program, source_symbols[entry], mem, 0, 0, 0, 0,
            registers=registers, registers_out=final, flash=image, hardware_stack=True,
            instruction_hook=trace, max_steps=10000)
        assert final[24] == int(good) and final[1] == 0, (entry, final[24], good)
        assert mem[0x5d:0x5f] == (4351).to_bytes(2, 'little')
        stack = {at for at in writes if 4352 - stack_limit <= at < 4352}
        peak_stack = max(peak_stack, 4352 - min(stack) if stack else 0)
        assert set(writes) == set(wanted) | stack, ('write mask', entry, set(writes) ^ (set(wanted) | stack))
        assert set(reads) <= set(readable) | stack, ('read bounds', entry, set(reads) - set(readable) - stack)
        assert set(lpm) <= set(flash_allowed), ('flash bounds', entry, set(lpm) - set(flash_allowed))
        if expected is not None:
            for at, value in expected.items(): assert mem[at] == value, (entry, at, mem[at], value)
        guarded = bytearray(before)
        for at in set(wanted) | stack: guarded[at] = mem[at]
        assert mem == guarded, ('whole-memory guard', entry)
        return clocks, final, lpm

    def build_palette(lut, fixed, page=0x600):
        key = lut, tuple(fixed.items()), page
        if key in palette_cache: return palette_cache[key]
        mem = bytearray(base); mem[0x100:0x200] = lut
        mem[0x500:0x505] = bytes(fixed[r] for r in range(16, 21))
        expected = {page: 0, **{page + role['id']: color((role['kind'], role['value']), lut, fixed) for role in roles}}
        clocks, _, lpm = execute(PALETTE, mem,
            {24: page & 255, 25: page >> 8, 22: 0, 23: 1, 20: 0, 21: 5},
            expected, set(range(0x100, 0x200)) | set(range(0x500, 0x505)),
            range(role_base, role_base + 24), expected=expected, stack_limit=2)
        assert lpm == list(range(role_base, role_base + 24))
        palette_cycles[clocks] += 1; counts['actual_ASM_palette_builds'] += 1
        palette_cache[key] = bytes(mem[page:page + 13])
        return palette_cache[key]

    old_dir = ROOT / f'build/native-packed-graphics-{args.compiler}-v122'
    old_program, old_symbols = load(old_dir / 'graphics.elf')
    bind(old_dir / 'graphics.elf')
    old_flash = bind(old_dir / 'graphics.bin').ljust(65536, b'\0')
    offsets = manifest['record_offsets'] + [proof['glyph_bytes']]

    def case_entry(index):
        family = next(f for f in manifest['case_layout'] if f['first'] <= index < f['first'] + f['count'])
        return family['byte_offset'] + (index - family['first']) * family['width'] // 8

    def draw_case(case_id, limit, lut, fixed):
        case = cases[case_id]; page = 0x600
        palette = build_palette(lut, fixed, page)
        mem = bytearray(base); mem[page:page + 13] = palette
        points = {0x900 + case['anchor'] + x: palette[role]
                  for x, role in case['points'] if x < limit and case['anchor'] + x < 224}
        at = data_base + offsets[case['record_id']]
        end = data_base + offsets[case['record_id'] + 1]
        clocks, _, lpm = execute(CASE, mem,
            {24: 0, 25: 9, 22: case_id & 255, 23: case_id >> 8, 20: limit, 18: 0, 19: 6},
            points, range(page, page + 13), set(range(at, end)) | set(range(case_base + case_entry(case_id), case_base + case_entry(case_id) + 4)),
            expected=points)
        assert lpm[:4] == list(range(case_base + case_entry(case_id), case_base + case_entry(case_id) + 4))
        cycles[clocks] += 1; executed_ids.add(case_id)
        geometry = {int(k): v for k, v in case['registers'].items()}; pc = case['pc']
        if case['kind'] == 'referee': pc, geometry = clipped_referee(case, limit, old_symbols)
        geometry = {int(k): v for k, v in geometry.items()}
        old_mem = bytearray(base); old_mem[0x100:0x200] = lut
        _, old_clocks, _, writes, _ = run(old_program, pc, old_mem, 0, 0, 0, 0,
            registers={1: 0, 3: 0, 4: 0, 5: 9, **fixed, **geometry}, flash=old_flash,
            hardware_stack=True, max_steps=2000)
        assert old_clocks == 77
        visible = {at for at in writes if 0x900 <= at < 0x9e0}
        assert visible == set(points), ('old/new opacity', case_id, limit)
        assert old_mem[0x900:0x9e0] == mem[0x900:0x9e0], ('old/new pixels', case_id, limit)
        digest.update(case_id.to_bytes(2, 'little') + bytes((limit,)))
        digest.update(mem[0x900:0x9e0])

    for i, case in enumerate(cases):
        for limit in (range(65) if case['kind'] == 'referee' else (255,)):
            for mode in range(2 if case['kind'] == 'referee' else 4):
                draw_case(i, limit, *colors(mode, rng))
                counts['referee_clips' if case['kind'] == 'referee' else case['kind']] += 1
        if i % 256 == 255: print('PASS actual compact stencil', i + 1, args.compiler, flush=True)
    assert len(executed_ids) == 3671
    assert sum(counts[k] for k in ('legacy', 'Mac', 'edge', 'referee_clips')) == 58280

    # Primitive records are supplied as flash fixtures outside linked code/data.
    # Their independent token lists provide the expected opacity and pixels.
    def primitive(record, tokens, x=0, limit=255, target=0x900, page=0x600, good=True, flash_at=0xf000):
        mem = bytearray(base)
        palette = bytes([0] + [0 if n % 3 == 0 else (n * 29) & 255 for n in range(1, 16)])
        if page: mem[page:page + 16] = palette
        image = bytearray(flash); image[flash_at:flash_at + len(record)] = record
        points = {target + x + i: palette[v] for i, v in enumerate(tokens)
                  if v and i < limit and x + i < 224} if good else {}
        execute(DRAW, mem, {24: target & 255, 25: target >> 8, 22: flash_at & 255,
            23: flash_at >> 8, 20: x, 18: limit, 16: page & 255, 17: page >> 8},
            points, range(page, page + 16), range(flash_at, flash_at + len(record)),
            image=image, good=good, expected=points, stack_limit=2)
        counts['primitive_and_guard_cases'] += 1

    for role in range(13):
        for n in range(1, 17):
            command = bytes((15, 0)) if role == 0 and n == 16 else bytes((role * 16 + n - 1,))
            primitive(bytes((n,)) + command, [role] * n)
    for n in range(1, 17):
        for start in range(16):
            tokens = [(start + k) % 16 for k in range(n)]
            padded = tokens + [0] * (n % 2)
            record = bytes((n, 0xd0 + n - 1, *(padded[k] + 16 * padded[k + 1] for k in range(0, len(padded), 2))))
            primitive(record, tokens)
    for n in range(16, 225):
        primitive(bytes((224, 15, n - 16)) + (b'\x10' * (224 - n)), [0] * n + [1] * (224 - n))
    for x in range(256):
        for limit in (0, 1, 7, 16, 223, 255):
            primitive(bytes((16, 0x3f)), [3] * 16, x=x, limit=limit,
                      target=0x8d3 if x % 2 else 0xfdc, page=0x300 if x % 2 else 0x600)
    for limit in range(256): primitive(bytes((224,)) + b'\x1f' * 14, [1] * 224, limit=limit)
    for span in range(225, 256): primitive(bytes((span,)), [], good=False)
    for command in range(0xe0, 0x100): primitive(bytes((1, command)), [], good=False)
    for extension in range(209, 256): primitive(bytes((224, 15, extension)), [], good=False)
    for page in (0, *range(0x601, 0x700)):
        primitive(b'\x01\x10', [], page=page, good=False)
    primitive(b'\x01\x10', [], target=0, good=False)
    primitive(b'\0', [])
    primitive(b'\x01\x10', [1], flash_at=0)
    # Full high-byte domain and exact directory boundary, with no flash access.
    for case_id in sorted({len(cases), 65535, *(hi * 256 + lo for hi in range(256) for lo in (0, 127, 255))}):
        if case_id < len(cases): continue
        execute(CASE, bytearray(base), {24: 0, 25: 9, 22: case_id & 255, 23: case_id >> 8,
            20: 255, 18: 0, 19: 6}, set(), set(), set(), good=False, stack_limit=0)
        counts['invalid_case_directory_guards'] += 1
    for page, lut, fixed in ((0, 0x100, 0x500), (0x601, 0x100, 0x500), (0x600, 0, 0x500), (0x600, 0x100, 0)):
        execute(PALETTE, bytearray(base), {24: page & 255, 25: page >> 8,
            22: lut & 255, 23: lut >> 8, 20: fixed & 255, 21: fixed >> 8},
            set(), set(), set(), good=False, stack_limit=0)
        counts['palette_pointer_guards'] += 1
    for kind, value in ((3, 0), (1, 15), (1, 21)):
        image = bytearray(flash); image[role_base:role_base + 2] = bytes((kind, value))
        execute(PALETTE, bytearray(base), {24: 0, 25: 6, 22: 0, 23: 1, 20: 0, 21: 5},
            {0x600}, set(), range(role_base, role_base + 2), image=image, good=False,
            expected={0x600: 0}, stack_limit=2)
        counts['malformed_dictionary_guards'] += 1

    # Compile a public C caller, then execute its calls and real flash directory.
    shim = out / 'uzebox.h'; shim.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;\ntypedef uint16_t u16;\n')
    caller = out / 'api.c'; caller.write_text('#include "NativeTaggedGlyph.h"\n#include "NativePackedGlyphCase.h"\n'
        'u8 api(void){if(!PO_NativeTaggedGlyph_BuildPalette((u8*)0x600,(const u8*)0x100,(const u8*)0x500))return 0;'
        'return PO_NativePackedGlyph_DrawCase((u8*)0x900,10,255,(const u8*)0x600);}\n')
    caller_obj = out / 'api.o'; caller_elf = out / 'api.elf'; caller_bin = out / 'api.bin'
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-Os', '-I' + str(out), '-I' + str(ROOT / 'src'),
                    '-c', str(caller), '-o', str(caller_obj)], check=True)
    subprocess.run([tool('avr-gcc'), '-mmcu=atmega644', '-nostdlib', '-Wl,--relax,--gc-sections,-e,api',
                    str(caller_obj), str(case_obj), str(obj), str(catalog_obj), '-o', str(caller_elf)], check=True)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(caller_elf), str(caller_bin)], check=True)
    for path in (shim, caller, caller_obj, caller_elf, caller_bin): bind(path)
    api_program, api_symbols = load(caller_elf)
    api_mem = bytearray(base); lut, fixed = colors(1, rng)
    api_mem[0x100:0x200] = lut; api_mem[0x500:0x505] = bytes(fixed[r] for r in range(16, 21))
    palette = {r['id']: color((r['kind'], r['value']), lut, fixed) for r in roles}
    points = {0x900 + cases[10]['anchor'] + x: palette[role] for x, role in cases[10]['points']}
    expected = {0x600: 0, **{0x600 + k: v for k, v in palette.items()}, **points}
    execute('api', api_mem, {}, expected,
        set(range(0x100, 0x200)) | set(range(0x500, 0x505)) | set(range(0x600, 0x60d)),
        range(len(caller_bin.read_bytes())), image=caller_bin.read_bytes().ljust(65536, b'\0'),
        expected=expected, stack_limit=16, source_program=api_program, source_symbols=api_symbols)
    counts['compiled_public_C_caller'] += 1

    # Real public-core roots, with all catalog entries, role metadata and APIs.
    joint = []
    original = json.loads(bind(ROOT / f'build/native-public-core-graphics-{args.compiler}-v137/public-core-command.json'))
    for name, raster in (('core-plus-glyph', False), ('core-plus-glyph-raster', True)):
        target_elf = out / (name + '.elf'); target_map = out / (name + '.map')
        command = [x.replace(str(ROOT / f'build/native-public-core-graphics-{args.compiler}-v137/public-core.map'), str(target_map)) for x in original]
        command[-1] = str(target_elf)
        additions = [str(case_obj), str(obj), str(catalog_obj), '-Wl,-u,' + CASE + ',-u,' + PALETTE,
                     '-Wl,--defsym=__TEXT_REGION_LENGTH__=61440']
        if raster:
            raster_obj = ROOT / f'build/native-mask-raster-{args.compiler}-v141/active.o'
            bind(raster_obj)
            additions = [str(raster_obj), *additions, '-Wl,-u,PO_NativeMaskRaster_Active']
        insertion = next(i for i, x in enumerate(command) if x.endswith('.o')) if raster else len(command) - 2
        command[insertion:insertion] = additions
        command_file = out / (name + '-command.json'); command_file.write_text(json.dumps(command, indent=2) + '\n'); bind(command_file)
        for value in command:
            if value.endswith('.o'): bind(value)
        result = subprocess.run(command, capture_output=True, text=True)
        log = out / (name + '-link.log'); log.write_text(result.stdout + result.stderr); bind(log); bind(target_map)
        sections = map_sections(target_map)
        allocated = sum(s['bytes'] for s in sections)
        end = max(s['load_address'] + s['bytes'] for s in sections)
        fits = result.returncode == 0
        relocated = 0
        if fits:
            assert allocated <= 61440 and end <= 61440
            bind(target_elf)
            joint_program, joint_symbols = load(target_elf)
            for symbol in (DRAW, CASE, PALETTE, 'PO_NativeTaggedCatalog_Data', 'PO_NativePackedGlyph_Cases', 'PO_NativeTaggedCatalog_Roles',
                           'PO_Init', 'PO_StartMatch', 'PO_SetInput', 'PO_Frame', 'PO_RamRead8', 'PO_RamWrite8', 'PO_TableReset', 'PO_TableByte'):
                assert symbol in joint_symbols, symbol
            joint_bin = out / (name + '.bin')
            subprocess.run([tool('avr-objcopy'), '-O', 'binary', str(target_elf), str(joint_bin)], check=True)
            joint_flash = bind(joint_bin).ljust(65536, b'\0')
            jd = joint_symbols['PO_NativeTaggedCatalog_Data']
            jc = joint_symbols['PO_NativePackedGlyph_Cases']
            jr = joint_symbols['PO_NativeTaggedCatalog_Roles']
            for mode in range(2):
                lut, fixed = colors(mode, rng)
                mem = bytearray(base); mem[0x100:0x200] = lut
                mem[0x500:0x505] = bytes(fixed[r] for r in range(16, 21))
                palette = {role['id']: color((role['kind'], role['value']), lut, fixed) for role in roles}
                resolved = {0x600: 0, **{0x600 + k: v for k, v in palette.items()}}
                execute(PALETTE, mem, {24: 0, 25: 6, 22: 0, 23: 1, 20: 0, 21: 5},
                    resolved, set(range(0x100, 0x200)) | set(range(0x500, 0x505)),
                    range(jr, jr + 24), image=joint_flash, expected=resolved, stack_limit=2,
                    source_program=joint_program, source_symbols=joint_symbols)
                template = bytes(mem)
                for i, case in enumerate(cases):
                    points = {0x900 + case['anchor'] + x: palette[role] for x, role in case['points']}
                    at = jd + offsets[case['record_id']]; record_end = jd + offsets[case['record_id'] + 1]
                    execute(CASE, bytearray(template), {24: 0, 25: 9, 22: i & 255, 23: i >> 8,
                        20: 255, 18: 0, 19: 6}, points, range(0x600, 0x60d),
                        set(range(at, record_end)) | set(range(jc + case_entry(i), jc + case_entry(i) + 4)),
                        image=joint_flash, expected=points, source_program=joint_program, source_symbols=joint_symbols)
                    relocated += 1
        else:
            assert raster and end > 61440 and not target_elf.exists(), result.stderr
            assert 'overflowed' in result.stderr or 'will not fit' in result.stderr
        joint.append(dict(name=name, strict_61440_link_passed=fits, returncode=result.returncode,
                          allocated_flash_bytes=allocated, flash_load_end=end, excess_bytes=max(0, end - 61440),
                          relocated_stencil_cases=relocated, sections=sections, full_application=False))
        print('MEASURED strict component link', args.compiler, name, allocated, 'bytes; fits', fits, flush=True)

    sections = elf_sections(elf.read_bytes())
    assert all(not raw for name, (_, raw) in sections.items() if name in ('.data', '.bss', '.eeprom'))
    for name in (Path(__file__).name, 'native_tagged_glyphs_v144.py', 'pose_avr_test_cpu.py',
                 'avr_tools.py', 'audit_native_row_memo_fit.py', 'build_native_row_memo_packed.py'):
        bind(ROOT / 'tools' / name)
    for path, sha in bindings.items(): assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == sha, path
    report = dict(passed=True, component_only=True, compiler=args.compiler, seed=seed,
        cases=dict(counts), all_case_ids_executed=len(executed_ids), executed_old_new_comparisons=58280,
        exact_visible_pixels_and_opacity=True, actual_ASM_role_resolution=True,
        palette_host_sources_provided=True, flash_case_directory_executed=True,
        whole_memory_guards=True, flash_read_bounds=True, C_ABI_preserved=True,
        peak_observed_stack_including_C_fixture=peak_stack, direct_draw_stack_bytes=2, case_draw_stack_bytes=8,
        palette_cycles={str(k): v for k, v in sorted(palette_cycles.items())},
        case_draw_cycle_histogram={str(k): v for k, v in sorted(cycles.items())},
        case_draw_cycle_min=min(cycles), case_draw_cycle_max=max(cycles),
        catalog_runtime_bytes=22637, component_flash_bytes=len(code),
        component_code_and_alignment_bytes=len(code) - 22637, static_SRAM_bytes=0,
        joint_links=joint, result_sha256=digest.hexdigest(),
        game_OAM_or_pose_selector_implemented=False, full_frame_graphics_verified=False,
        field469_verified=False, whole_bout_pacing_verified=False,
        full_application_fit_verified=False, production_selected=False,
        ship_eligible=False, goal_complete=False, source_bindings=bindings)
    output.write_text(json.dumps(report, indent=2) + '\n')
    print('PASS actual packed case decoder', args.compiler, dict(counts), 'cycles', min(cycles), max(cycles), flush=True)


if __name__ == '__main__': main()
