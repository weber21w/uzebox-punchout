#!/usr/bin/env python3
"""Compare all captured referee displays, beyond the previous sample."""
from pathlib import Path
from test_native_referee_fight_pixels import referee_variant
ROOT=Path(__file__).resolve().parents[1]


def all_variant(source):
    for old,new in (("host=ROOT/'build/native-referee-fight-rows-host-v76'","host=ROOT/'build/native-referee-all-displays-host-v76'"),
                    ('assert before.keys()==after.keys()','assert before.keys()<=after.keys()'),
                    ("assert compared==prior['rows']","assert compared>=prior['rows']"),
                    ('exact_referee=True,','every_captured_referee_display_included=True,exact_referee=True,'),
                    ('    for path,h in bindings.items():assert',"    bind(ROOT/'tools/test_native_referee_all_fight_pixels.py')\n    for path,h in bindings.items():assert")):
        assert source.count(old)==1,old;source=source.replace(old,new)
    return source


if __name__=='__main__':
    base=ROOT/'tools/test_native_collected_fight_pixels.py';source=base.read_text()
    old="    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))";assert source.count(old)==1
    source=source.replace(old,"    source=all_variant(referee_variant(source))\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),referee_variant=referee_variant,all_variant=all_variant))
