#!/usr/bin/env python3
"""Retain checked admission while matching the faster second-buffer C branch."""
from pathlib import Path
import json,sys
import generate_native_reused_renderer as generator
import build_native_guard_placed_renderer as previous
from pose_avr_test_cpu import load
ROOT=Path(__file__).resolve().parents[1]

def generate(out,sources,bind):
    result=previous.generate(out,sources,bind)
    text=bind(ROOT/'src/NativeImmutableAdmission.s').decode()
    old=' mov r20,r18\n ldi r21,1\n eor r20,r21\n cp r19,r20\n brne \\bad'
    new=' eor r19,r18\n dec r19\n brne \\bad'
    assert text.count(old)==1;text=text.replace(old,new)
    old=' tst r19\n breq .Ladmission_front_';assert text.count(old)==1
    # owner is already known0/1 and buffer XOR owner was exactly1. Select
    # the opposite of owner without retaining the destroyed buffer register.
    text=text.replace(old,' tst r18\n brne .Ladmission_front_')
    path=out/'NativeImmutableAdmission.s';path.write_text(text);bind(path);bind(Path(__file__))
    return [path if p.name=='NativeImmutableAdmission.s' else p for p in result]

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
