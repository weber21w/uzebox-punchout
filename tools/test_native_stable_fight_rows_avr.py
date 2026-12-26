#!/usr/bin/env python3
"""Repeat the real AVR joined producer with actual stable-FG host fixtures."""
from pathlib import Path
from test_native_fight_rows_overlay_avr import variant as overlay_variant,FONT
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=overlay_variant(source)
    for old,new in (
        ("ROOT/'build/native-fight-rows-overlay-host-v71'","ROOT/'build/native-stable-fight-rows-host-v72'"),
        ("ROOT/'build/native-foreground-cache-allocated-v67'","ROOT/'build/native-stable-foreground-allocated-v72'"),
        ('solo_Mac_overlay=True,','stable_foreground=True,solo_Mac_overlay=True,'),
    ):
        assert source.count(old)==1,old;source=source.replace(old,new)
    old='    for path,h in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_stable_fight_rows_avr.py')\n"+old)
    return source


def main():
    base=ROOT/'tools/test_native_fight_rows_avr.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT))


if __name__=='__main__':main()
