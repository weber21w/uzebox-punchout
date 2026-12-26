#!/usr/bin/env python3
"""Run the unchanged real-SPI CF01 suite with the assembly backend selected."""
from pathlib import Path
reference=Path(__file__).with_name('test_native_field_reuse_spi.py')
source=reference.read_text()
for before,after in [
    ("ROOT/'src/NativeFieldReuseReference.c',fixture", "ROOT/'src/NativeFieldReuse.s',fixture"),
    ("for n in ('Probe','Prepare','Commit'))", "for n in ('Probe','Prepare','Commit'))+',-u,__data_start,-u,__data_end,-u,__bss_end'"),
    ("protocol_is_C_reference=True", "protocol_is_C_reference=False,protocol_backend_in_assembly=True"),
    ("for path in (Path(__file__),ROOT/", "for path in (Path(__file__),reference,ROOT/"),
]:
    assert source.count(before)==1,before
    source=source.replace(before,after)
exec(compile(source,str(reference),'exec'))
