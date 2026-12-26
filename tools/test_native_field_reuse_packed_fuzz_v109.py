#!/usr/bin/env python3
"""Repeat exact CF01 C/ASM matrix with the relocated Init and far helper calls."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
wrapper=ROOT/'tools/test_native_field_reuse_fuzz.py'
setup=wrapper.read_text();line="exec(compile(source,str(reference),'exec'))";assert setup.count(line)==1
exec(compile(setup.replace(line,''),str(wrapper),'exec'))
before="sources=[ROOT/'src/NativeFieldReuse.s',fixture"
assert source.count(before)==1
source=source.replace(before,"""from build_native_field_reuse_packed_v109 import split
    backend=out/'NativeFieldReusePacked.s';backend.write_text(split(bind(ROOT/'src/NativeFieldReuse.s').decode()))
    bind(ROOT/'tools/build_native_field_reuse_packed_v109.py');bind(ROOT/'tools/test_native_field_reuse_fuzz.py')
    sources=[backend,fixture""")
before="roots='-Wl,--gc-sections,--relax,-e,PO_NativeFieldReuseReference_Init'";assert source.count(before)==1
source=source.replace(before,"roots='-Wl,--section-start=.native_cf_init=0xfca0,--gc-sections,--relax,-e,PO_NativeFieldReuseReference_Init'")
exec(compile(source,str(reference),'exec'))
