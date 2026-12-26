#!/usr/bin/env python3
"""Measure FG64 staging with direct-kernel assembly checked reads."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    base=ROOT/'tools/test_native_foreground_rows.py';source=base.read_text()
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("('layouts','captures','output')", "('layouts','captures','output','legacy')")
    replace("names=['PunchOutNativeForegroundIndex.c'", "names=['NativeForegroundVectorReadSPI.s','NativeForegroundVectorReadABI.c','PunchOutNativeForegroundFixedReference.c','PunchOutNativeForegroundFixed.c','NativeForegroundFixedDecode.s','NativeForegroundVectorFind.s','NativeForegroundVectorFindSupport.c','PunchOutNativeForegroundIndex.c'")
    replace("renames={'PunchOutNativeForeground.c'", "renames={'NativeForegroundVectorFindSupport.c':'PO_NativeForegroundVector_ReadChecked','PunchOutNativeForegroundVector.c':'PO_NativeForegroundVector_Find','PunchOutNativeForeground.c'")
    replace("        if path.name in renames:", "        if path.name=='NativeForegroundVectorFind.s':extra=[*extra,'-DPO_NativeForegroundVector_FinishChecked=PO_NativeForegroundFixed_Finish']\n        if path.name in renames:")
    replace("roots=['PO_NativeForegroundIndex_Init'", "roots=['PO_NativeForegroundVector_ReadChecked','PO_NativeForegroundVector_ReadCheckedReference','PO_NativeForegroundFixed_FindReference','PO_NativeForegroundFixed_Init','PO_NativeForegroundIndex_Init'")
    replace("    def prepare(image,match,snapshot):", "    def prepare(image,match,snapshot,legacy=False):")
    replace("assert call('PO_NativeForegroundIndex_Init',{24:state&255,25:state>>8,22:match})[0]", "assert call('PO_NativeForegroundIndex_Init' if legacy else 'PO_NativeForegroundFixed_Init',{24:state&255,25:state>>8,22:match})[0]")
    replace("                prepare(image,match,snapshot);mem[frame:frame+6]", "                original=bind(a.legacy/f'fight-{match:02}.bin')\n                prepare(original,match,snapshot,legacy=True);mem[frame:frame+6]")
    replace("            if match in (0,11,12):", "            if True:")
    replace("'NativeForegroundKey.s'", "'NativeForegroundKeyFast.s'")
    replace("lookup_and_coordinator_still_C=True", "lookup_and_coordinator_still_C=False,assembly_matching=True,fixed_vector_decoder=True,single_pass_full_capacity_key=True,assembly_checked_read=True,direct_kernel_checked_read=True,checked_IO_and_coordinator_still_C=True")
    replace("for path,h in bindings.items():assert", "for path in (ROOT/'tools/test_native_foreground_read_spi_rows.py',ROOT/'tools/test_native_foreground_read_rows.py',ROOT/'tools/test_native_foreground_fixed_fast_rows.py',ROOT/'tools/test_native_foreground_fixed_rows.py',ROOT/'tools/test_native_foreground_rows.py',ROOT/'src/PunchOutNativeForegroundFixed.h',ROOT/'src/NativeForegroundKey.s'):bind(path)\n    for path,h in bindings.items():assert")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))

if __name__=='__main__':main()
