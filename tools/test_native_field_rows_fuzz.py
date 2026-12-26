#!/usr/bin/env python3
"""Run original deterministic C row fuzz with versioned field preparation."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_assembly_rows_fuzz.py';source=base.read_text()
    source=source.replace("Target(a.prepared, 'PO_NativeFightRows_AssemblyBuild')", "Target(a.prepared, 'PO_NativeFightRows_FieldBuild')")
    old="            assert self.call('PO_NativeMapperBatch_Begin', {"
    assert source.count(old)==1
    source=source.replace(old,"            begin='PO_NativeFieldBatch_Begin' if self.report.get('field_foreground_groups') else 'PO_NativeMapperBatch_Begin'\n            assert self.call(begin, {")
    old='        assert results[0] == results[1], (compared, kind, source.hex(), args, results)'
    assert source.count(old)==1
    # A rejected output aliasing private cache can begin with different bytes
    # in these deliberately different cache formats (90 vsD0 version flags).
    # Each target already checks its entire failed output against its OWN
    # pre-call bytes above. Successful status/semantic bytes must still match.
    source=source.replace(old,'''        assert results[0][0] == results[1][0] and (not results[0][0] or results[0][1] == results[1][1]), (compared, kind, source.hex(), args, results)''')
    old='actual_C_and_ASM_AVR_and_kernel_SPI=True,'
    assert source.count(old)==1
    source=source.replace(old,'different_private_cache_formats=True,failed_output_matches_own_pre_call_bytes=True,'+old)
    old="    for path, expected in bindings.items():"
    assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_field_rows_fuzz.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
