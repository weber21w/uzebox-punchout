#!/usr/bin/env python3
"""Place the256-byte popcount table in a verified gap between fixed assets."""
from pathlib import Path
import json,sys
import generate_native_reused_renderer as generator
import build_native_guard_renderer as previous
from pose_avr_test_cpu import load
ROOT=Path(__file__).resolve().parents[1]

def generate(out,sources,bind):
    result=previous.generate(out,sources,bind)
    old='.section .progmem.data.po_native_immutable_popcounts'
    text=bind(ROOT/'src/NativeImmutableCount.s').decode();assert text.count(old)==1
    path=out/'NativeImmutableCount.s';path.write_text(text.replace(old,'.section .native_popcount'));bind(path)
    bind(Path(__file__))
    return [path if p.name=='NativeImmutableCount.s' else p for p in result]

if __name__=='__main__':
    generator.generate=generate
    path=ROOT/'tools/build_native_reused_renderer.py';source=path.read_text()
    old="bind(ROOT/'src/NativeImmutableReuse.c').decode()";assert source.count(old)==1
    source=source.replace(old,"__import__('build_native_guard_renderer').protocol("+old+")")
    old="sections['native_reuse']=0xf100";assert source.count(old)==1
    source=source.replace(old,old+r"\n    sections['native_popcount']=0xce00")
    exec(compile(source,str(path),'exec'),dict(__name__='__main__',__file__=str(path)))
    out=Path(sys.argv[sys.argv.index('--output')+1]).resolve();_,symbols=load(out/'renderer.elf')
    table=symbols['po_native_immutable_popcounts'];assert table==0xce00
    assert (out/'renderer.bin').read_bytes()[table:table+256]==bytes(i.bit_count() for i in range(256))
    result=json.loads((out/'validation.json').read_text());result.update(popcount_table_address=table,popcount_table_bytes=256,popcount_table_alignment_and_contents_verified=True)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
