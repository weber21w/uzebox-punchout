#!/usr/bin/env python3
"""Compare the selected faster branch with original C, not the first ASM draft."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
    path=ROOT/'tools/test_native_guard_leaves.py';source=path.read_text()
    old="ROOT/'src/NativeImmutableAdmission.s'";assert source.count(old)==1
    source=source.replace(old,"prepared/'NativeImmutableAdmission.s'")
    old='    for path,h in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_guard_fast_leaves.py')\n"+old)
    exec(compile(source,str(path),'exec'),dict(__name__='__main__',__file__=str(path)))
