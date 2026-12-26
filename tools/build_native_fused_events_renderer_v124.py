#!/usr/bin/env python3
"""Select mapper/event fusion in the actual sparse producer component."""
from pathlib import Path
import json
import sys
import generate_native_reused_renderer as generator
import build_native_group_payload_renderer_v123 as previous
from generate_native_fused_events_v124 import generate as fuse

ROOT = Path(__file__).resolve().parents[1]


def generate(out, sources, bind):
    result = previous.generate(out, sources, bind)
    bind(Path(__file__))
    return fuse(out, result, bind)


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
                 event_scratch_offset=120, event_scratch_bytes=18,
                 grouped_payload_and_expansion_in_assembly=True,
                 packed_v122_maps_integrated=False, complete_application_fit_verified=False)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
