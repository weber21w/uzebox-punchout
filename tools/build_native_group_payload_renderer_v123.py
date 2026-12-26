#!/usr/bin/env python3
"""Select ASM grouped payload expansion in the sparse producer component.

This retains the producer's calibrated maps for semantic/timing comparisons.
It does not integrate the missing legacy shaders or prove a complete target.
"""
from pathlib import Path
import json
import sys

import generate_native_reused_renderer as generator
import build_native_sparse_renderer as previous
from generate_native_group_payload_v123 import generate as payload
from pose_avr_test_cpu import load

ROOT = Path(__file__).resolve().parents[1]


def generate(out, sources, bind):
    result = previous.generate(out, sources, bind)
    bind(Path(__file__))
    return payload(out, result, bind)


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
    _, symbols = load(out / 'renderer.elf')
    table = symbols['po_native_immutable_popcounts']
    assert table == 0xce00
    assert (out / 'renderer.bin').read_bytes()[table:table + 256] == bytes(i.bit_count() for i in range(256))
    value = json.loads((out / 'validation.json').read_text())
    value.update(popcount_table_address=table, popcount_table_bytes=256,
                 popcount_table_alignment_and_contents_verified=True, sparse_empty_byte_advances=True,
                 grouped_payload_and_expansion_in_assembly=True,
                 packed_v122_maps_integrated=False, complete_application_fit_verified=False)
    (out / 'validation.json').write_text(json.dumps(value, indent=2) + '\n')
