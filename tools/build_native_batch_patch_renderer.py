#!/usr/bin/env python3
"""Derive adjacent-row partial emission, retaining a selectable C reference."""
import json,sys
from pathlib import Path
import generate_native_reused_renderer as generator
import build_native_foreground_patch_renderer as foreground
import build_native_reused_renderer as base
ROOT=Path(__file__).resolve().parents[1]
ROW_ASM=True
def generate(out,sources,bind):
    result=foreground.generate(out,sources,bind)
    text=(out/'NativeForegroundPatchedFight.c').read_text()
    def change(old,new):
        nonlocal text
        assert text.count(old)==1,(old,text.count(old));text=text.replace(old,new)
    change('#include "NativeReusedFight.h"','#include "NativeReusedFight.h"\n#include "NativeImmutableBatchPatch.h"')
    change('!PO_NativeImmutablePatch_Row(s,y,row)','!PO_NativeImmutableBatchPatch_Row(s,v->commands,y,row)')
    change('j->commands->phase=0;j->commands->error=0;', '''if(!PO_NativeImmutableCommands_Begin(j->commands,j->buffer,j->erase_start,j->wide))goto done;
            j->commands->reserved[0]=j->commands->reserved[1]=0;''')
    change('v->processed!=PO_NativeImmutableReuse_Count(s) || j->reader->error || !active(s)',
           'v->processed!=PO_NativeImmutableReuse_Count(s) || j->reader->error || j->commands->error || j->commands->used || j->commands->reserved[0] || !active(s)')
    runner=out/'NativeBatchedFight.c';runner.write_text(text);bind(runner)
    result=[runner if p.name=='NativeForegroundPatchedFight.c' else p for p in result if p.name!='NativeImmutablePatch.c']
    support=out/'NativeBatchPatchSupport.c';support.write_text(('#define PO_NativeImmutableBatchPatch_Row PO_NativeImmutableBatchPatch_RowReferenceUnused\n' if ROW_ASM else '')+'#include "NativeImmutableBatchPatch.c"\n');bind(support);result.append(support)
    if ROW_ASM:result.append(ROOT/'src/NativeImmutableBatchPatchRow.s')
    selection=out/'batch-selection.json';selection.write_text(json.dumps(dict(row_assembly=ROW_ASM,adjacent_records_batched=True,capacity=90),indent=2)+'\n');bind(selection)
    for p in (Path(__file__),ROOT/'src/NativeImmutableBatchPatch.h',ROOT/'src/NativeImmutableBatchPatch.c'):bind(p)
    return result
if __name__=='__main__':
    if '--c-row' in sys.argv:ROW_ASM=False;sys.argv.remove('--c-row')
    generator.generate=generate
    base.main()
