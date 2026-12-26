#!/usr/bin/env python3
"""Run the v63 vector suite with an assembly public exact-key matcher.

The unchanged C matcher remains in the same AVR image for differentials.
This wrapper preserves the original suite and its source-bound reports.
"""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    base=ROOT/'tools/test_native_foreground_vector.py'
    source=base.read_text()
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    replace("for path in [*files,ROOT/'src/NativeForegroundVectorDecode.s'", "for path in [*files,ROOT/'src/NativeForegroundVectorFind.s',ROOT/'src/NativeForegroundVectorFindSupport.c',ROOT/'src/NativeForegroundVectorDecode.s'")
    replace("else [])]", "else ['-DPO_NativeForegroundVector_Find=PO_NativeForegroundVector_FindReference'] if path.name=='PunchOutNativeForegroundVector.c' else [])]")
    replace("roots=['PO_NativeForegroundIndex_Init'", "roots=['PO_NativeForegroundVector_FindReference','PO_NativeForegroundIndex_Init'")
    replace("spi_clocks=0;last=None", "spi_clocks=0;reference_spi_clocks=0;last=None")
    old="""        got,c=call('PO_NativeForegroundVector_Find',{24:state_at&255,25:state_at>>8,22:key_at&255,23:key_at>>8,20:len(q),21:0,18:dest&255,19:dest>>8},bus)
        assert got==mask
        expected_output=bytes(v for rid,x in want for v in (rid&255,rid>>8,x)) if mask else bytes((165,))*24
        assert bytes(mem[dest:dest+24])==expected_output;spi_clocks+=c"""
    new="""        original=bytes(mem[state_at:state_at+22]);observed=[]
        expected_output=bytes(v for rid,x in want for v in (rid&255,rid>>8,x)) if mask else bytes((165,))*24
        args={24:state_at&255,25:state_at>>8,22:key_at&255,23:key_at>>8,20:len(q),21:0,18:dest&255,19:dest>>8}
        for name in ('PO_NativeForegroundVector_Find','PO_NativeForegroundVector_FindReference'):
            mem[state_at:state_at+22]=original;mem[dest:dest+24]=bytes((165,))*24
            bus=CacheSPI(bytearray(fixtures[match][0]),mem)
            got,c=call(name,args,bus)
            assert got==mask,(match,q.hex(),name,got,mask)
            assert bytes(mem[dest:dest+24])==expected_output,(match,q.hex(),name,'output')
            observed.append((got,bytes(mem[state_at:state_at+22]),bytes(mem[dest:dest+24])))
            if name.endswith('Reference'):reference_spi_clocks+=c
            else:spi_clocks+=c
        assert observed[0]==observed[1],(match,q.hex(),'state differential')"""
    replace(old,new)
    replace("matching_lookup_still_C=True", "matching_lookup_still_C=False,checked_IO_and_final_commit_still_C=True,assembly_matching=True,reference_vector_SPI_clocks=reference_spi_clocks")
    replace("for path,h in bindings.items():assert", "for path in (ROOT/'tools/test_native_foreground_matcher.py',ROOT/'tools/test_native_foreground_vector.py',ROOT/'src/NativeForegroundVectorFind.s',ROOT/'src/NativeForegroundVectorFindSupport.c'):bind(path)\n    for path,h in bindings.items():assert")
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))

if __name__=='__main__':main()
