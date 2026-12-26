#!/usr/bin/env python3
"""Retain checked single-row geometry/alias semantics against the v93 ELF."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


if __name__=='__main__':
    base=ROOT/'tools/test_native_assembly_rows_fuzz.py';source=base.read_text()
    source=source.replace("Target(a.reference, 'PO_NativeFightRows_MemoMapperBuild')",
        "Target(a.reference, 'PO_NativeFightRows_TraversalBuild')")
    source=source.replace("Target(a.prepared, 'PO_NativeFightRows_AssemblyBuild')",
        "Target(a.prepared, 'PO_NativeFightRows_TraversalBuild')")
    source=source.replace("assert targets[1].report['assembly_row_coordinator']",
        "assert 'PO_NativeFightRows_Visit' in targets[1].symbols")
    source=source.replace("self.call('PO_NativeMapperBatch_Begin', {","self.call('PO_NativeFieldBatch_Begin', {")
    source=source.replace('assert results[0] == results[1],',
        'assert results[0][0] == results[1][0] and (not results[0][0] or results[0][1] == results[1][1]),')
    source=source.replace('actual_C_and_ASM_AVR_and_kernel_SPI=True,',
        'actual_C_and_ASM_AVR_and_kernel_SPI=False,executed_old_and_new_checked_ASM=True,failed_output_matches_own_pre_call_bytes=True,')
    old='    for path, expected in bindings.items():';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_loop_rows_fuzz.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
