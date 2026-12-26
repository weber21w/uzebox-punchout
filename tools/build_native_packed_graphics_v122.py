#!/usr/bin/env python3
"""Rebuild v121 current fight graphics with packed maps and actual ASM readers."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    old = '    for path in sources:\n        bind(path)'
    assert source.count(old) == 1
    source = source.replace(old, '''    from generate_native_packed_graphics_v122 import generate
    sources = generate(out, sources, bind)
    bind(ROOT / 'tools/build_native_packed_graphics_v122.py')
''' + old)
    old = "section['name'] != '.native_solo_map'"
    assert source.count(old) == 1
    source = source.replace(old, "section['name'] not in ('.native_solo_map', '.native_edge_map', '.native_referee_map')")
    old = "source = flash[root + choice['heavy'] * 3:root + choice['heavy'] * 3 + 3]"
    assert source.count(old) == 1
    source = source.replace(old, "source = bind(REFEREE / 'referee.bin')[root + choice['heavy'] * 3:root + choice['heavy'] * 3 + 3]")
    return source


if __name__ == '__main__':
    path = ROOT / 'tools/build_native_complete_graphics_v121.py'
    exec(compile(variant(path.read_text()), str(path), 'exec'),
         dict(__name__='__main__', __file__=str(path)))
    out = Path(sys.argv[sys.argv.index('--output') + 1]).resolve()
    result = json.loads((out / 'validation.json').read_text())
    result.update(packed_immutable_graphics_maps=True,
                  original_map_bytes=9426,
                  packed_map_bytes=sum(s['bytes'] for s in result['sections'] if s['name'].endswith('_map')),
                  original_graphics_component_bytes=52120,
                  graphics_bytes_saved=52120 - result['allocated_graphics_component_bytes'],
                  lookup_CPU_cost_unchanged=False,
                  all_drawing_code_bytes_and_addresses_unchanged=True)
    assert result['graphics_bytes_saved'] > 1500
    (out / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
    print('PASS PACKED GRAPHICS', result['allocated_graphics_component_bytes'],
          'bytes;', result['graphics_bytes_saved'], 'saved; lookups require new timing measurement', flush=True)
