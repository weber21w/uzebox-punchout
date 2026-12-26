#!/usr/bin/env python3
"""Run the unchanged deterministic C/coordinator fuzz with ASM actor decoding."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_assembly_rows_fuzz.py'
    source=base.read_text().replace('PO_NativeFightRows_AssemblyBuild','PO_NativeFightRows_ActorBuild')
    old="    for path in (Path(__file__), ROOT/'tools/pose_avr_test_cpu.py', ROOT/'tools/native_cache_spi.py'):"
    assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_actor_rows_fuzz.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
