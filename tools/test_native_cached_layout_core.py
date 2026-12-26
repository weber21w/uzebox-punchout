#!/usr/bin/env python3
"""Replay the real FC67 images through core/OAM/tile hooks against ROM NMIs.

This checks newly allocated candidate bytes through the production sparse
reader. The frontend remains the host test frontend; no AVR speed claim.
"""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    base=ROOT/'tools/test_native_video_core.py';source=base.read_text()
    old="assert seed_manifest['passed'] and seed_manifest['extension'] == 'NV51'"
    assert source.count(old)==1
    source=source.replace(old,"assert seed_manifest['passed'] and seed_manifest['foreground_cache'] == 'FC67' and seed_manifest['capacity'] == 131072")
    old='    for path, digest in bindings.items():\n'
    assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_cached_layout_core.py')\n    bind(ROOT/'tools/test_native_video_core.py')\n"+old)
    old='        resident_data_allocated=False, ship_eligible=False,'
    assert source.count(old)==1
    source=source.replace(old,'        FC67_candidate_images=True,exact_foreground_cache_executed=False,\n        resident_data_allocated=False, ship_eligible=False,')
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
if __name__=='__main__':main()
