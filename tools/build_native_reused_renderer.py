#!/usr/bin/env python3
"""Build the IF01 private exact-input and dirty-command field component."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    base=ROOT/'tools/build_native_immutable_renderer.py';source=base.read_text()
    before='    version=subprocess.check_output';assert source.count(before)==1
    source=source.replace(before,"""    from generate_native_reused_renderer import generate as reused_sources
    sources=reused_sources(out,sources,bind)
    allocation=ROOT/'build/native-immutable-reuse-allocated-v113'
    allocated=json.loads(bind(allocation/'validation.json'));assert allocated['passed'] and allocated['reuse_format']=='IF01'
    for path,h in allocated['source_bindings'].items():bind(path,h)
    sources.append(allocation/'NativeImmutableReuseBases.c')
    reuse=placed_c('NativeReusePlaced.c',bind(ROOT/'src/NativeImmutableReuse.c').decode(),'.native_reuse')
    sources=[reuse if p.name=='NativeImmutableReuse.c' else p for p in sources]
    bind(ROOT/'tools/build_native_reused_renderer.py')
"""+before)
    before="        if source.name=='NativeIndependentReference.c':";assert source.count(before)==1
    source=source.replace(before,"        if source.name=='NativeIndependentGroupCache.c':extra += ['-DPO_NativeIndependent_CachedDecode=PO_NativeIndependent_CachedDecodeUnused']\n"+before)
    before="    sections=dict(";assert source.count(before)==1
    source=source.replace(before,"    roots += ['PO_NativeImmutableReuse_Init','PO_NativeImmutableReusedFight_Run']\n"+before)
    before="    command=[tool('avr-gcc')";assert source.count(before)==1
    source=source.replace(before,"    sections['native_reuse']=0xf100\n"+before)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
if __name__=='__main__':main()
