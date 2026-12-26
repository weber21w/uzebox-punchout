"""Derive the private full/dirty PN54 field backend; retain the v112 oracle."""
from pathlib import Path
from generate_native_grouped_renderer import generate as grouped
ROOT=Path(__file__).resolve().parents[1]
def generate(out,sources,bind):
    sources=grouped(out,sources,bind)
    def write(name,text):
        path=out/name;path.write_text(text);bind(path);return path
    def change(text,old,new):
        assert text.count(old)==1,(old,text.count(old));return text.replace(old,new)
    header=(out/'NativeImmutableFight.h').read_text()
    header=change(header,'#pragma once','#pragma once\n#include "NativeImmutableReuse.h"')
    header=change(header,'u8 *group_cache;','u8 *group_cache;\n    PO_NativeImmutableReuse *reuse;\n    u8 processed;')
    header+='\nu8 PO_NativeImmutableReusedFight_Run(const PO_NativeImmutableFightJob*,PO_NativeImmutableReuse*,PO_NativeDirectField*);\n'
    write('NativeReusedFight.h',header)
    runner=(out/'NativeImmutableFight.c').read_text()
    runner=change(runner,'#include "NativeImmutableFight.h"','#include "NativeReusedFight.h"')
    runner=change(runner,'static __attribute__((noinline)) u8 valid(', '__attribute__((noinline)) u8 PO_NativeImmutableFight_Validate(')
    runner=change(runner,'if(!valid(j,to))','if(!PO_NativeImmutableFight_Validate(j,to))')
    runner=change(runner,'commands->phase=0;commands->error=0;','commands->phase=0;commands->error=0;\n    s->reuse=0;s->processed=0;')
    runner=change(runner,'sizeof(PO_NativeImmutableStream)==28','sizeof(PO_NativeImmutableStream)==31')
    full=write('NativeReusedFullFight.c',runner)
    body=(out/'NativeFightRowsGroupedBase.inc').read_text()
    body=change(body,' std Y+48,r24\n.Lfield_next:', ''' std Y+48,r24
 ldi r24,255
 std Y+35,r24
.Lfield_next:
 field_admitted
 ldd r30,Y+54
 ldd r31,Y+55
 ldd r26,Z+28
 ldd r27,Z+29
 mov r24,r26
 or r24,r27
 breq .Ldirty_selected
 ldd r24,Y+48
 subi r24,80
 mov r25,r24
 lsr r24
 lsr r24
 lsr r24
 subi r26,lo8(-16)
 sbci r27,hi8(-16)
 add r26,r24
 adc r27,r1
 ld r18,X
 andi r25,7
 ldi r24,1
.Ldirty_bit:
 tst r25
 breq .Ldirty_test
 lsl r24
 dec r25
 rjmp .Ldirty_bit
.Ldirty_test:
 and r18,r24
 brne .Ldirty_selected
 /* A gap invalidates the previous row's classes even within a band. */
 ldi r24,255
 std Y+35,r24
 ldd r24,Y+48
 inc r24
 std Y+48,r24
 cpi r24,224
 brlo 1f
 jmp .Lfield_good
1:
 rjmp .Lfield_next
.Ldirty_selected:''')
    body=change(body,''' clr r19
 ldd r24,Y+48
 cpi r24,80
 breq 1f
 ldi r19,1
1:
 jmp .Lfield_shared_enter''',''' clr r19
 ldd r30,Y+54
 ldd r31,Y+55
 ldd r24,Z+28
 ldd r25,Z+29
 or r24,r25
 breq .Ldirty_full_continue
 ldd r24,Z+30
 tst r24
 breq .Ldirty_continue_done
 rjmp .Ldirty_continue_yes
.Ldirty_full_continue:
 ldd r24,Y+48
 cpi r24,80
 breq .Ldirty_continue_done
.Ldirty_continue_yes:
 ldi r19,1
.Ldirty_continue_done:
 jmp .Lfield_shared_enter''')
    # This component has one checked private Visit caller. Remove unreachable
    # public row entry/alias epilogues rather than cloning the entire body.
    start=body.index('.section .text.PO_NativeFightRows_TraversalBuild')
    end=body.index('.Lfield_shared_enter:',start)
    body=body[:start]+'.section .text.PO_NativeImmutableRows_Body,"ax",@progbits\n.global PO_NativeImmutableRows_Body\n.hidden PO_NativeImmutableRows_Body\n.type PO_NativeImmutableRows_Body,@function\nPO_NativeImmutableRows_Body:\n'+body[end:]
    start=body.index(' /* The caller may legally place output in scratch.')
    end=body.index('.Lprogram_ready:',start)
    body=body[:start]+' movw r10,r6\n'+body[end:]
    body=change(body,''' tst r13
 breq .Lgroup_original_fg
 call PO_NativeGroupForeground_Memo
 rjmp .Lgroup_foreground_done
.Lgroup_original_fg:
 call PO_NativeFieldForeground_Memo
.Lgroup_foreground_done:''',' call PO_NativeGroupForeground_Memo')
    body=change(body,''' tst r13
 breq 1f
 movw r14,r6
 call PO_NativeActor_FindField
 rjmp 2f
1:
 call PO_NativeReferee_Find
2:''',' movw r14,r6\n call PO_NativeActor_FindField')
    body=change(body,''' tst r13
 breq .Lgroup_original_decode
 push r12
 push r13
 movw r12,r6
 call PO_NativeActor_GroupDecode
 pop r13
 pop r12
 rjmp .Lgroup_decode_done
.Lgroup_original_decode:
 call PO_NativeReferee_Decode
.Lgroup_decode_done:''',''' push r12
 push r13
 movw r12,r6
 call PO_NativeActor_GroupDecode
 pop r13
 pop r12''')
    start=body.index('.Lcommit:\n')
    body=body[:start]+'''.Lcommit:
 admitted
 ldi r24,1
 jmp .Lfield_row_return
.Lrow_bad:
 clr r24
 jmp .Lfield_row_return
.size PO_NativeImmutableRows_Body,.-PO_NativeImmutableRows_Body
'''
    write('NativeFightRowsReusedBase.inc',body)
    wrapper=(out/'NativeFightRowsGrouped.s').read_text().replace('NativeFightRowsGroupedBase.inc','NativeFightRowsReusedBase.inc')
    rows=write('NativeFightRowsReused.s',wrapper)
    replace={'NativeImmutableFight.c':full,'NativeFightRowsGrouped.s':rows}
    result=[replace.get(p.name,p) for p in sources]
    result += [ROOT/'src'/n for n in ('NativeImmutableReuse.c','NativeImmutableReusedFight.c','NativeImmutablePatch.c','NativeForegroundRowsPatch.c','NativeRowMemoDirty.s','NativeIndependentCachedDecode.s')]
    for path in (Path(__file__),ROOT/'src/NativeImmutableReuse.h',ROOT/'src/NativeRowMemo.h'):bind(path)
    return result
