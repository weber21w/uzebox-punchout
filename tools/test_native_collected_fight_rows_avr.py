#!/usr/bin/env python3
"""Execute ASM memo/key/edge paths using compacted real128K source images."""
from pathlib import Path
from test_native_edge_fight_rows_avr import variant as edge_variant,FONT,EDGE
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=edge_variant(source)
    for old,new in (("ROOT/'build/native-edge-fight-rows-host-v74'","ROOT/'build/native-collected-fight-rows-host-v75'"),
                    ("ROOT/'build/native-stable-foreground-allocated-v72'","ROOT/'build/native-referee-ready-allocated-v75'"),
                    ('fixed_background_edge=True,','source_collection=True,referee_source_images=True,fixed_background_edge=True,')):
        assert source.count(old)==1,old;source=source.replace(old,new)
    old='    for path,h in bindings.items():assert';assert source.count(old)==1
    return source.replace(old,"    bind(ROOT/'tools/test_native_collected_fight_rows_avr.py')\n"+old)


if __name__=='__main__':
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT,EDGE=EDGE))
