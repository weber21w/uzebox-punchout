#!/usr/bin/env python3
"""Retain full producer/IRQ checks and measure the new mapper-before-FG order."""
from pathlib import Path
import test_native_sparse_renderer as sparse

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    old = "call_at=stages['PO_NativeForegroundSRAM_Fill'];mapper_at=stages['PO_NativeFieldBatch_Begin'];"
    assert source.count(old) == 1
    source = source.replace(old, "call_at=stages['PO_NativeFieldBatch_Begin'];mapper_at=call_at;fg_at=stages['PO_NativeForegroundSRAM_Fill'];")
    old = 'assert 0<=call_at<mapper_at<begin_at<finish_at<cost'
    assert source.count(old) == 1
    source = source.replace(old, 'assert 0<=mapper_at<fg_at<begin_at<finish_at<cost')
    old = 'foreground_clocks=mapper_at-call_at,mapper_clocks=begin_at-mapper_at'
    assert source.count(old) == 1
    source = source.replace(old, 'foreground_clocks=begin_at-fg_at,mapper_clocks=fg_at-mapper_at')
    old = "\n    bind(ROOT/'tools/test_native_sparse_renderer.py')"
    assert source.count(old) == 1
    return source.replace(old, old + "\n    bind(ROOT/'tools/test_native_fused_events_renderer_v124.py')")


def main():
    def compile_fused(source, filename, mode, *args, **kwargs):
        if str(filename).endswith('test_native_immutable_renderer.py'):
            source = variant(source)
        return compile(source, filename, mode, *args, **kwargs)
    sparse.compile = compile_fused
    try:
        sparse.main()
    finally:
        del sparse.compile


if __name__ == '__main__':
    main()
