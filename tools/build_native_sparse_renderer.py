#!/usr/bin/env python3
"""Advance across empty dirty-mask bytes without executing unselected rows."""
from pathlib import Path
import json,sys
import generate_native_reused_renderer as generator
import build_native_guard_fast_renderer as previous
from pose_avr_test_cpu import load
ROOT=Path(__file__).resolve().parents[1]

def generate(out,sources,bind):
    result=previous.generate(out,sources,bind)
    text=(out/'NativeFightRowsReusedBase.inc').read_text()
    old=''' ld r18,X
 andi r25,7
 ldi r24,1
.Ldirty_bit:
 tst r25
 breq .Ldirty_test
 lsl r24
 dec r25
 rjmp .Ldirty_bit
.Ldirty_test:
 and r18,r24'''
    new=''' ld r18,X
 tst r18
 brne .Lsparse_nonempty
 rjmp PO_NativeSparseLoop_Empty
.Lsparse_nonempty:
 andi r25,7
 ldi r30,lo8(.Lnative_sparse_bits)
 ldi r31,hi8(.Lnative_sparse_bits)
 add r30,r25
 adc r31,r1
 lpm r24,Z
 and r18,r24'''
    assert text.count(old)==1;text=text.replace(old,new)
    old='.size PO_NativeFightRows_Visit,.-PO_NativeFightRows_Visit'
    extra='''/* Only a byte containing no selected rows can reach this path.
 * Skip to its next boundary, invalidating the same private class memo as
 * each original gap. Selected callbacks and command writes are untouched. */
.global PO_NativeSparseLoop_Empty
.hidden PO_NativeSparseLoop_Empty
PO_NativeSparseLoop_Empty:
 ldi r24,255
 std Y+35,r24
 ldd r24,Y+48
 andi r24,248
 subi r24,-8
.global PO_NativeSparseLoop_Advance
.hidden PO_NativeSparseLoop_Advance
PO_NativeSparseLoop_Advance:
 std Y+48,r24
 cpi r24,224
 brsh PO_NativeSparseLoop_Tail
 rjmp .Lfield_next
.global PO_NativeSparseLoop_Tail
.hidden PO_NativeSparseLoop_Tail
PO_NativeSparseLoop_Tail:
 /* No next iteration exists at the tail: reject a closing/changed epoch
  * here as well as the caller's final admission before publication. */
 field_admitted
 rjmp .Lfield_good
'''
    assert text.count(old)==1;text=text.replace(old,extra+old)
    text+='''
.section .progmem.data.po_native_sparse_bits,"a",@progbits
.Lnative_sparse_bits:
 .byte 1,2,4,8,16,32,64,128
'''
    inc=out/'NativeFightRowsSparseBase.inc';inc.write_text(text);bind(inc)
    wrapper=(out/'NativeFightRowsReused.s').read_text();assert wrapper.count('NativeFightRowsReusedBase.inc')==1
    path=out/'NativeFightRowsSparse.s';path.write_text(wrapper.replace('NativeFightRowsReusedBase.inc','NativeFightRowsSparseBase.inc'));bind(path);bind(Path(__file__))
    return [path if p.name=='NativeFightRowsReused.s' else p for p in result]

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
    result=json.loads((out/'validation.json').read_text());result.update(popcount_table_address=table,popcount_table_bytes=256,popcount_table_alignment_and_contents_verified=True,sparse_empty_byte_advances=True)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
