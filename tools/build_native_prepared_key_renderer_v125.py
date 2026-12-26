#!/usr/bin/env python3
"""Select compact foreground keys derived from the mapper-filtered selector."""
from pathlib import Path
import json
import sys
import generate_native_reused_renderer as generator
import build_native_fused_events_renderer_v124 as previous
from generate_native_prepared_key_v125 import generate as filtered

ROOT = Path(__file__).resolve().parents[1]


def generate(out, sources, bind):
    result = previous.generate(out, sources, bind)
    bind(Path(__file__))
    return filtered(out, result, bind)


if __name__ == '__main__':
    generator.generate = generate
    path = ROOT / 'tools/build_native_reused_renderer.py'
    source = path.read_text()
    old = "bind(ROOT/'src/NativeImmutableReuse.c').decode()"
    assert source.count(old) == 1
    source = source.replace(old, "__import__('build_native_guard_renderer').protocol(" + old + ')')
    old = "sections['native_reuse']=0xf100"
    assert source.count(old) == 1
    source = source.replace(old, old + r"\n    sections['native_popcount']=0xce00")
    exec(compile(source, str(path), 'exec'), dict(__name__='__main__', __file__=str(path)))
    out = Path(sys.argv[sys.argv.index('--output') + 1]).resolve()
    value = json.loads((out / 'validation.json').read_text())
    value.update(fused_mapper_foreground_events=True, mapper_cache_version=224,
                 foreground_preparation_uses_checked_field_selector=True,
                 normalized_key_offset=18, full_key_temporary_offset=21,
                 packed_v122_maps_integrated=False, complete_application_fit_verified=False)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
