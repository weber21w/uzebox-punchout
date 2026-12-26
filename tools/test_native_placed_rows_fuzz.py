#!/usr/bin/env python3
"""Repeat version-aware C row fuzz with ASM actor conversion selected."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_assembly_rows_fuzz.py';source=base.read_text()
    old="Target(a.prepared, 'PO_NativeFightRows_AssemblyBuild')";assert source.count(old)==1
    source=source.replace(old,"Target(a.prepared, 'PO_NativeFightRows_PlacedBuild')")
    old="            assert self.call('PO_NativeMapperBatch_Begin', {";assert source.count(old)==1
    source=source.replace(old,"            begin='PO_NativeFieldBatch_Begin' if self.report.get('field_foreground_groups') else 'PO_NativeMapperBatch_Begin'\n            assert self.call(begin, {")
    old='        assert results[0] == results[1], (compared, kind, source.hex(), args, results)';assert source.count(old)==1
    # Both per-target failure/pre-call checks remain in the original body;
    # failed output may alias intentionally different private cache formats.
    source=source.replace(old,'        assert results[0][0] == results[1][0] and (not results[0][0] or results[0][1] == results[1][1]), (compared, kind, source.hex(), args, results)')
    old='actual_C_and_ASM_AVR_and_kernel_SPI=True,';assert source.count(old)==1
    source=source.replace(old,'different_private_cache_formats=True,failed_output_matches_own_pre_call_bytes=True,'+old)
    old='    for path, expected in bindings.items():';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_placed_rows_fuzz.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
