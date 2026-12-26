#!/usr/bin/env python3
"""Select the proved ASM grouped-cache decoder in the live prototype."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    base=ROOT/'tools/build_native_immutable_renderer.py';source=base.read_text()
    before='    version=subprocess.check_output';assert source.count(before)==1
    source=source.replace(before,"    from generate_native_grouped_renderer import generate as grouped_sources\n    sources=grouped_sources(out,sources,bind)\n    sources.append(ROOT/'src/NativeIndependentCachedDecode.s')\n    bind(ROOT/'tools/build_native_grouped_asm_renderer.py')\n"+before)
    before="        if source.name=='NativeIndependentReference.c':";assert source.count(before)==1
    source=source.replace(before,"        if source.name=='NativeIndependentGroupCache.c':extra += ['-DPO_NativeIndependent_CachedDecode=PO_NativeIndependent_CachedDecodeUnused']\n"+before)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
if __name__=='__main__':main()
