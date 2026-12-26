#!/usr/bin/env python3
"""Select exact leaf ASM window guards and bounded row-mask popcount."""
from pathlib import Path
import json,sys
import generate_native_reused_renderer as generator
import build_native_delta_renderer as previous
from pose_avr_test_cpu import load
ROOT=Path(__file__).resolve().parents[1]

def generate(out,sources,bind):
    result=previous.generate(out,sources,bind)
    selected=out/'guard';selected.mkdir(exist_ok=True)
    commands=(out/'NativeImmutableCommands.c').read_text()
    old='u8 PO_NativeImmutableCommands_Admitted(';assert commands.count(old)==1
    commands=commands.replace(old,'u8 PO_NativeImmutableCommands_AdmittedReferenceUnused(')
    commands='#include "NativeImmutableCommands.h"\nextern u8 PO_NativeImmutableCommands_Admitted(PO_NativeImmutableCommands*);\n'+commands
    cmd=selected/'NativeImmutableCommands.c';cmd.write_text(commands);bind(cmd)
    support=bind(ROOT/'src/NativeImmutableBatchPatch.c').decode()
    for name in ('Fail','Window'):
        old='u8 PO_NativeImmutableBatchPatch_'+name+'(';assert support.count(old)==1
        support=support.replace(old,'u8 PO_NativeImmutableBatchPatch_'+name+'ReferenceUnused(')
    support='#define PO_NativeImmutableBatchPatch_Row PO_NativeImmutableBatchPatch_RowReferenceUnused\n'+support
    patch=selected/'NativeBatchPatchSupport.c';patch.write_text(support);bind(patch)
    for p in (Path(__file__),ROOT/'src/NativeImmutableAdmission.s',ROOT/'src/NativeImmutableCount.s'):bind(p)
    return [cmd if p.name=='NativeImmutableCommands.c' else patch if p.name=='NativeBatchPatchSupport.c' else p for p in result]+[ROOT/'src/NativeImmutableAdmission.s',ROOT/'src/NativeImmutableCount.s']

def protocol(text):
    text=previous.protocol(text)
    old='u8 PO_NativeImmutableReuse_Count(';assert text.count(old)==1
    return text.replace(old,'u8 PO_NativeImmutableReuse_CountReferenceUnused(')

if __name__=='__main__':
    generator.generate=generate
    path=ROOT/'tools/build_native_reused_renderer.py';source=path.read_text()
    old="bind(ROOT/'src/NativeImmutableReuse.c').decode()";assert source.count(old)==1
    source=source.replace(old,"__import__('build_native_guard_renderer').protocol("+old+")")
    exec(compile(source,str(path),'exec'),dict(__name__='__main__',__file__=str(path)))
    out=Path(sys.argv[sys.argv.index('--output')+1]).resolve()
    _,symbols=load(out/'renderer.elf');table=symbols['po_native_immutable_popcounts']
    assert table&255==0
    assert (out/'renderer.bin').read_bytes()[table:table+256]==bytes(i.bit_count() for i in range(256))
    result=json.loads((out/'validation.json').read_text());result['popcount_table_address']=table;result['popcount_table_bytes']=256;result['popcount_table_alignment_and_contents_verified']=True
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
