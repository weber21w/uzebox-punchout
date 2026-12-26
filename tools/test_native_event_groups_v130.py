#!/usr/bin/env python3
"""Keep all original latch/key/event/guard cases for the combined metadata pass."""
from pathlib import Path
from generate_native_event_groups_v130 import mapper as optimized
from test_native_fused_events_v124 import variant as previous, events

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    source = previous(source)
    old = 'inc.write_text(mapper(original.read_text()))'
    assert source.count(old) == 1
    source = source.replace(old, 'inc.write_text(optimized(mapper(original.read_text())))')
    old = '    for path,h in bindings.items():assert'
    assert source.count(old) == 1
    source = source.replace(old, "    bind(ROOT/'tools/test_native_event_groups_v130.py');bind(ROOT/'tools/generate_native_event_groups_v130.py')\n" + old)
    return source


if __name__ == '__main__':
    base = ROOT / 'tools/test_native_mapper_batch.py'
    exec(compile(variant(base.read_text()), str(base), 'exec'),
         dict(__name__='__main__', __file__=str(base), fused_events=events, optimized=optimized))
