#!/usr/bin/env python3
"""Retain strict public-entry geometry/alias fuzz for the traversal body."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    parent=ROOT/'tools/test_native_placed_rows_fuzz.py'
    source=parent.read_text().replace('PO_NativeFightRows_PlacedBuild','PO_NativeFightRows_TraversalBuild')
    old="bind(ROOT/'tools/test_native_placed_rows_fuzz.py')"
    assert source.count(old)==1
    source=source.replace(old,old+";bind(ROOT/'tools/test_native_traversal_rows_fuzz.py')")
    exec(compile(source,str(parent),'exec'),dict(__name__='__main__',__file__=str(parent)))
