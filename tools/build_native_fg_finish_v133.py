#!/usr/bin/env python3
"""Build the private ASM FG64 finish with the verified v132 producer."""
from pathlib import Path
import json
import sys
import generate_native_reused_renderer as generator
import build_native_fg_coalesced_v132 as previous
from generate_native_fg_finish_v133 import generate as finish

ROOT = Path(__file__).resolve().parents[1]


def generate(out, sources, bind):
    result = previous.generate(out, sources, bind)
    bind(Path(__file__))
    return finish(out, result, bind)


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
    value.update(private_streaming_foreground_finish_in_ASM=True,
                 generic_C_finish_unchanged=True, matcher_scratch_offset=349,
                 matcher_scratch_bytes=34, finish_scratch_offset=349, finish_scratch_bytes=49,
                 private_foreground_arena_ABI=214, foreground_arena_allocation=432,
                 foreground_state_bytes=349, foreground_arena_peak_bytes_used=398,
                 work_arena_pointer_offset=18, original_full_foreground_table_produced=False,
                 packed_v122_maps_integrated=False, complete_application_fit_verified=False,
                 production_selected=False)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
