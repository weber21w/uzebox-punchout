#!/usr/bin/env python3
"""Run real incremental FG64 staging with stable IDs and PT52 segmentation."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def stable_variant(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old;source=source.replace(old,new)
    replace("'NativeForegroundRowsDelta.c'", "'NativeForegroundRowsStableDelta.c'")
    replace("                assert ok and bytes(bus.image[at:at+432])==expected", '''                assert ok
                actual=bytearray(bus.image[at:at+432])
                remap=json.loads(bind(a.layouts/f'mapping-{match:02}.json'))['mapping']
                for off in range(0,432,3):
                    rid=int.from_bytes(actual[off:off+2],'little')
                    actual[off:off+2]=int(remap.get(str(rid),rid)).to_bytes(2,'little')
                assert bytes(actual)==expected''')
    replace('incremental_foreground=True,', 'stable_foreground=True,multiple_PT52_segments=True,incremental_foreground=True,')
    replace('    for path,h in bindings.items():assert',
        "    for p in (ROOT/'tools/test_native_stable_foreground_stage.py',ROOT/'tools/generate_native_stable_foreground_stage.py',ROOT/'src/NativeForegroundRowsStableBase.inc',ROOT/'src/NativeForegroundRowsDelta.c'):bind(p)\n    for path,h in bindings.items():assert")
    return source


def main():
    base=ROOT/'tools/test_native_delta_foreground_rows.py';source=base.read_text()
    old='    return source\n';assert source.count(old)==1
    source=source.replace(old,'    return stable_variant(source)\n')
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),stable_variant=stable_variant))


if __name__=='__main__':main()
