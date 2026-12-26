"""Derive a field-private grouped selector without altering public row APIs."""
import re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def generate(out,sources,bind):
    def write(name,text):
        path=out/name;path.write_text(text);bind(path);return path
    def change(text,old,new):
        assert text.count(old)==1,(old,text.count(old));return text.replace(old,new)
    header=bind(ROOT/'src/NativeImmutableFight.h').decode()
    header=change(header,'u8 epoch,rows,error,phase,events[18];','u8 epoch,rows,error,phase,events[18];\n    u8 *group_cache;')
    write('NativeImmutableFight.h',header)
    runner=bind(ROOT/'src/NativeImmutableFight.c').decode()
    runner=change(runner,'#include "NativeImmutableFight.h"','#include "NativeImmutableFight.h"\n#include "NativeIndependentGroupCache.h"')
    runner=change(runner,'cap>250','cap>90')
    runner=change(runner,'sizeof(*j->source),256,cap,432','sizeof(*j->source),256,250,432')
    runner=change(runner,'commands->phase=0;commands->error=0;','commands->phase=0;commands->error=0;\n    s->group_cache=commands->batch+90;\n    ((PO_NativeIndependentGroupCache*)s->group_cache)->ready=0;')
    runner=change(runner,'sizeof(PO_NativeImmutableStream)==26','sizeof(PO_NativeImmutableStream)==28')
    runner_path=write('NativeImmutableFight.c',runner)
    body=bind(ROOT/'src/NativeFightRowsClassReuseBase.inc').decode()
    before=' .Lclasses_reused:\n'
    after=''' .Lclasses_reused:
 /* Field-only cache ownership is established by the checked runner.
  * Glyph scratch16..17/33 is dead now; program0..15 never overwrites it. */
 tst r13
 breq .Lgroup_cache_installed
 ldd r30,Y+54
 ldd r31,Y+55
 ldd r26,Z+26
 ldd r27,Z+27
 movw r30,r6
 std Z+16,r26
 std Z+17,r27
 std Z+33,r1
 ldd r18,Y+38
 andi r18,7
 brne .Lgroup_cache_installed
 subi r26,lo8(-128)
 sbci r27,hi8(-128)
 st X,r1
.Lgroup_cache_installed:
'''
    body=change(body,before,after)
    body=change(body,' call PO_NativeFieldForeground_Memo',''' tst r13
 breq .Lgroup_original_fg
 call PO_NativeGroupForeground_Memo
 rjmp .Lgroup_foreground_done
.Lgroup_original_fg:
 call PO_NativeFieldForeground_Memo
.Lgroup_foreground_done:''')
    body=change(body,' call PO_NativeReferee_Decode',''' tst r13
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
.Lgroup_decode_done:''')
    write('NativeFightRowsGroupedBase.inc',body)
    wrapper=bind(ROOT/'src/NativeFightRowsClassReuse.s').decode().replace('NativeFightRowsClassReuseBase.inc','NativeFightRowsGroupedBase.inc')
    row_path=write('NativeFightRowsGrouped.s',wrapper)
    actor_find=write('NativeActorGroupFind.s','#define PO_NativeActor_Find PO_NativeActor_GroupFind\n#define PO_NativeRowExtended_Find PO_NativeIndependent_CachedFind\n#include "NativeActorFind.s"\n')
    admission=write('NativeActorGroupAdmission.s','#define PO_NativeActor_Find PO_NativeActor_GroupFind\n#define PO_NativeRowExtended_Find PO_NativeIndependent_CachedFind\n#include "NativeActorAdmission.s"\n')
    decode=write('NativeActorGroupDecode.s','#define PO_NativeActor_Decode PO_NativeActor_GroupDecode\n#define PO_NativeRowPredict_DecodeStorage PO_NativeIndependent_CachedDecode\n#include "NativeActorDecode.s"\n')
    foreground=bind(ROOT/'src/NativeFieldForegroundAdmission.s').decode()
    foreground=foreground.replace('PO_NativeFieldForeground_Memo','PO_NativeGroupForeground_Memo')
    foreground=change(foreground,' std Z+3,r20\n ldd r24,Z+5',''' std Z+3,r20
 movw r30,r18
 ldi r21,1
 std Z+33,r21
 subi r30,lo8(-388)
 sbci r31,hi8(-388)
 ldd r24,Z+5''')
    foreground=change(foreground,'.Lfgmemo_miss:\n','.Lfgmemo_miss:\n movw r30,r18\n ldd r26,Z+16\n ldd r27,Z+17\n subi r26,lo8(-128)\n sbci r27,hi8(-128)\n st X,r1\n')
    foreground_path=write('NativeGroupForegroundMemo.s',foreground)
    replace={'NativeImmutableFight.c':runner_path,'NativeFightRowsClassReuse.s':row_path,'NativeActorAdmission.s':admission}
    result=[replace.get(p.name,p) for p in sources]
    result += [actor_find,decode,foreground_path,ROOT/'src/NativeIndependentGroup.c',ROOT/'src/NativeIndependentGroupCache.c']
    for path in (Path(__file__),ROOT/'src/NativeIndependentGroup.h',ROOT/'src/NativeIndependentGroupCache.h',ROOT/'src/NativeActorAdmission.s',ROOT/'src/NativeActorFind.s',ROOT/'src/NativeActorDecode.s',ROOT/'src/NativeFieldForegroundAdmission.s'):bind(path)
    return result
