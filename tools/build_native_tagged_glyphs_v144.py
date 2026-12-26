#!/usr/bin/env python3
"""Extract complete compiled draw stencils into palette-independent flash data."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import struct

from native_tagged_glyphs_v144 import FIXED, source_cases, clipped_referee, tag_inputs, classify, colors, color, encode_record
from pose_avr_test_cpu import load, run

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', choices=('avr', 'gcc16'), required=True)
    args = parser.parse_args();out = ROOT / f'build/native-tagged-glyphs-{args.compiler}-v144'
    out.mkdir(parents=True, exist_ok=True);output = out / 'validation.json'
    output.write_text('{"passed":false,"ship_eligible":false}\n');bindings = {}

    def bind(path, expected=None):
        path = Path(path).resolve();raw = path.read_bytes();h = hashlib.sha256(raw).hexdigest()
        assert expected is None or h == expected, path
        assert bindings.get(str(path), h) == h, path
        bindings[str(path)] = h
        return raw

    previous = json.loads(bind(ROOT / 'build/native-mask-stream-fused-verification-v143.json'));assert previous['passed']
    gfx = ROOT / f'build/native-packed-graphics-{args.compiler}-v122'
    program, symbols = load(gfx / 'graphics.elf');bind(gfx / 'graphics.elf')
    flash = bind(gfx / 'graphics.bin').ljust(65536, b'\0')
    cases = source_cases(ROOT, gfx, bind, symbols);seed = 0x46914401;rng = random.Random(seed)
    base = bytearray((i * 29 + 17) & 255 for i in range(65536));base[0x5d:0x5f] = (4351).to_bytes(2, 'little')
    all_roles = set();tag_checks = 0;checks = Counter();digest = hashlib.sha256();padding_writes = 0

    def draw(pc, geometry, lut, fixed):
        nonlocal padding_writes
        mem = bytearray(base);mem[0x100:0x200] = lut
        regs = {1: 0, 3: 0, 4: 0, 5: 9, **fixed, **{int(k): v for k, v in geometry.items()}}
        _, clocks, _, writes, reads = run(program, pc, mem, 0, 0, 0, 0,
            registers=regs, flash=flash, hardware_stack=True, max_steps=2000)
        assert clocks == 77
        assert not any(0x900 <= at < 0x9e0 for at in reads), 'Not a static write stencil'
        padding_writes += sum(0x9e0 <= at < 0xb00 for at in writes)
        return {at - 0x900: mem[at] for at in writes if 0x900 <= at < 0x9e0}

    for i, case in enumerate(cases):
        tagged = [draw(case['pc'], case['registers'], *tag_inputs(t)) for t in range(3)]
        assert tagged[0].keys() == tagged[1].keys() == tagged[2].keys()
        symbolic = {x: classify(tuple(p[x] for p in tagged)) for x in tagged[0]}
        case['symbolic'] = symbolic;all_roles.update(symbolic.values());tag_checks += 3
        modes = range(4) if case['kind'] != 'referee' else ()
        for mode in modes:
            lut, fixed = colors(mode, rng);actual = draw(case['pc'], case['registers'], lut, fixed)
            expected = {x: color(role, lut, fixed) for x, role in symbolic.items()}
            assert actual == expected, (case['kind'], case['key'], mode)
            checks[case['kind']] += 1;digest.update(bytes(v for _, v in sorted(actual.items())))
        if case['kind'] == 'referee':
            assert min(symbolic, default=case['referee_model']['left']) == case['referee_model']['left']
            for limit in range(65):
                pc, geometry = clipped_referee(case, limit, symbols)
                for mode in range(2):
                    lut, fixed = colors(mode, rng);actual = draw(pc, geometry, lut, fixed)
                    expected = {x: color(role, lut, fixed) for x, role in symbolic.items()
                                if x - case['referee_model']['left'] < limit}
                    assert actual == expected, (case['key'], limit, mode)
                    checks['referee_clips'] += 1;digest.update(bytes(v for _, v in sorted(actual.items())))
        if i % 256 == 255:print('PASS tagged stencil extraction', i + 1, args.compiler, flush=True)
    assert sum(checks.values()) == 58280 and tag_checks == 11013
    roles = sorted(all_roles);assert len(roles) <= 15
    role_ids = {r: i + 1 for i, r in enumerate(roles)}
    for c in cases:
        symbolic = c.pop('symbolic');anchor = min(symbolic, default=0)
        c['anchor'] = anchor;c['points'] = [[x - anchor, role_ids[r]] for x, r in sorted(symbolic.items())]
        c['record'] = encode_record(c['points'])
    records = sorted({c['record'] for c in cases});ids = {r: i for i, r in enumerate(records)}
    data = bytearray();offsets = []
    for record in records:offsets.append(len(data));data.extend(record)
    assert len(data) < 65536
    case_data = bytearray()
    for c in cases:
        c['record_id'] = ids[c.pop('record')]
        case_data += struct.pack('<HB', offsets[c['record_id']], c['anchor'])
    files = {'catalog.bin': bytes(data), 'offsets.bin': b''.join(struct.pack('<H', n) for n in offsets),
             'case-map.bin': bytes(case_data), 'roles.bin': bytes(v for role in roles for v in role)}
    for name, raw in files.items():(out / name).write_bytes(raw);bind(out / name)
    manifest = dict(roles=[dict(id=i + 1, kind=r[0], value=r[1]) for i, r in enumerate(roles)], cases=cases,
                    record_offsets=offsets, records=len(records))
    path = out / 'catalog.json';path.write_text(json.dumps(manifest, separators=(',', ':')) + '\n');bind(path)
    assembly = out / 'catalog.S'
    code = []
    for name, label in (('catalog.bin', 'Data'), ('case-map.bin', 'Cases'), ('roles.bin', 'Roles')):
        code += [f'.section .progmem.data.PO_NativeTaggedCatalog_{label},"a",@progbits',
                 f'.global PO_NativeTaggedCatalog_{label}', f'PO_NativeTaggedCatalog_{label}:',
                 f'.incbin "{out / name}"']
    code += ['.global PO_NativeTaggedCatalog_CaseCount', f'.set PO_NativeTaggedCatalog_CaseCount,{len(cases)}']
    assembly.write_text('\n'.join(code) + '\n');bind(assembly)
    for name in (Path(__file__).name, 'native_tagged_glyphs_v144.py', 'pose_avr_test_cpu.py',
                 'native_independent_codec.py', 'native_independent_payloads.py', 'avr_tools.py'):
        bind(ROOT / 'tools' / name)
    for name, h in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == h, name
    result = dict(passed=True, component_only=True, compiler=args.compiler, seed=seed,
                  base_stencils=len(cases), source_tag_executions=tag_checks,
                  source_color_and_clip_regression_cases=dict(checks), source_regression_total=sum(checks.values()),
                  semantic_roles=len(roles), unique_records=len(records), catalog_bytes=len(data),
                  case_map_bytes=len(case_data), offset_directory_bytes=len(files['offsets.bin']),
                  role_dictionary_bytes=len(files['roles.bin']), offset_directory_is_diagnostic_only=True,
                  total_catalog_runtime_bytes=sum(len(v) for k, v in files.items() if k != 'offsets.bin'),
                  source_colors_and_opacity_exact=True, palette_role_provenance_preserved=True,
                  all_current_compiled_drawing_stencils=True, old_invisible_scratch_padding_writes_not_reproduced=True,
                  actual_row_selection_or_OAM_producer=False, full_frame_graphics_verified=False,
                  full_application_fit_verified=False, production_selected=False, ship_eligible=False,
                  goal_complete=False, result_sha256=digest.hexdigest(), source_bindings=bindings)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS tagged catalog', args.compiler, len(records), 'records', len(roles), 'roles;', result['total_catalog_runtime_bytes'], 'runtime bytes', flush=True)


if __name__ == '__main__':main()
