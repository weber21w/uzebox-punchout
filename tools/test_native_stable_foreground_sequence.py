#!/usr/bin/env python3
"""Replay consecutive ROM displays with unchanged origins and stable FG IDs."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    base=ROOT/'tools/test_native_foreground_delta_sequence.py'
    source=base.read_text()
    old='                expected=expected_cache[identity]'
    assert source.count(old)==1
    source=source.replace(old,old+'''
                remap=json.loads(bind(a.layouts/f'mapping-{match:02}.json'))['mapping']
                mapped=bytearray(expected)
                for off in range(0,432,3):
                    rid=int.from_bytes(mapped[off:off+2],'little')
                    mapped[off:off+2]=int(remap.get(str(rid),rid)).to_bytes(2,'little')
                expected=bytes(mapped)''')
    old='        original_ROM_display_inputs=True,';assert source.count(old)==1
    source=source.replace(old,'        stable_foreground=True,actual_FG64_index=True,original_ROM_display_inputs=True,')
    old='    for path,h in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_stable_foreground_sequence.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))


if __name__=='__main__':main()
