#!/usr/bin/env python3
"""Replay original-ROM staggered diagonals with the owned frame-script cache."""
from pathlib import Path
from test_native_mac_core_directions_avr import variant as directions
from test_native_frame_cache_core_v135 import variant as cached

ROOT = Path(__file__).resolve().parents[1]


if __name__ == '__main__':
    path = ROOT / 'tools/test_native_mac_core_avr.py'
    source = cached(directions(path.read_text()))
    old = "    bind(ROOT/'tools/test_native_resident_frame_core_v134.py')"
    assert source.count(old) == 1
    source = source.replace(old, old + "\n    bind(ROOT/'tools/test_native_frame_cache_core_v135.py')")
    exec(compile(source, str(path), 'exec'), dict(__name__='__main__', __file__=str(Path(__file__))))
