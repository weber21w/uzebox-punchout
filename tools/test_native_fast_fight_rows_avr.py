#!/usr/bin/env python3
"""Run the live producer with both ASM band memo and ordered row-key scan."""
from pathlib import Path
from test_native_memo_fight_rows_avr import variant as memo_variant,FONT
ROOT=Path(__file__).resolve().parents[1]


def main():
    base=ROOT/'tools/test_native_fight_rows_avr.py';source=memo_variant(base.read_text())
    old="'PunchOutNativeRow.c'";assert source.count(old)==1
    source=source.replace(old,"'NativeRowForegroundSupport.c','NativeRowForeground.s'")
    old='assembly_band_memo=True,';assert source.count(old)==1
    source=source.replace(old,'assembly_ordered_foreground_key=True,assembly_band_memo=True,')
    old='    for path,h in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    for path in (ROOT/'tools/test_native_fast_fight_rows_avr.py',ROOT/'src/PunchOutNativeRow.c'):bind(path)\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base),FONT=FONT))


if __name__=='__main__':main()
