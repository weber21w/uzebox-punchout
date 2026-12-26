#!/usr/bin/env python3
"""Exact C/ASM field transactions, malformed inputs, payload and SPI failures."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
reference=ROOT/'tools/test_native_field_reuse_spi.py'
source=reference.read_text()
for before,after in [
    ("ROOT/'src/NativeFieldReuseReference.c',fixture", "ROOT/'src/NativeFieldReuse.s',fixture"),
    ("for n in ('Probe','Prepare','Commit'))", "for n in ('Probe','Prepare','Commit'))+',-u,__data_start,-u,__data_end,-u,__bss_end'"),
    ("protocol_is_C_reference=True", "protocol_is_C_reference=False,protocol_backend_in_assembly=True,direct_C_ASM_cases=len(planned),direct_counts=direct_counts,direct_sha256=direct_digest.hexdigest()"),
    ("for path in (Path(__file__),ROOT/", "for path in (Path(__file__),reference,ROOT/"),
]:
    assert source.count(before)==1,before
    source=source.replace(before,after)
position=source.index('    for path in (Path(__file__),')
extra=(ROOT/'tools/native_field_reuse_differential.py').read_text()
source=source[:position]+''.join('    '+line+'\n' for line in extra.splitlines())+source[position:]
exec(compile(source,str(reference),'exec'))
