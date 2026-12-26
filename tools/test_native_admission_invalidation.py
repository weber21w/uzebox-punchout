#!/usr/bin/env python3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_foreground_memo_avr.py';source=base.read_text()
    old="            if not entered:assert not (set(writes)&set(range(WORK+34,WORK+341)))"
    assert source.count(old)==1
    source=source.replace(old,old+"\n            if entered:assert mem[WORK+357]==255\n            else:assert WORK+357 not in writes")
    old='    for path,sha in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_admission_invalidation.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
