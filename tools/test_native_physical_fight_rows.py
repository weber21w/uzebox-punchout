#!/usr/bin/env python3
"""Validate the physical placement adapter with the existing live-row oracle."""
from pathlib import Path
from test_native_stable_fight_rows import variant as stable_variant,FONT
ROOT=Path(__file__).resolve().parents[1]


def variant(source):
    source=stable_variant(source)
    old="'NativeSoloMacGuard.c'";assert source.count(old)==1
    source=source.replace(old,"'NativeSoloMacPhysical.c'")
    old='    for path,digest in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_physical_fight_rows.py')\n"+old)
    return source


def main():
    base=ROOT/'tools/test_native_fight_rows.py'
    exec(compile(variant(base.read_text()),str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT))


if __name__=='__main__':main()
