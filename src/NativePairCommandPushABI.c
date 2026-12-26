/* Compile whenever NativeDirectCommandPush.s is selected. The C reference
 * coordinator is compiled as PO_NativeDirectCommands_PushReference using a
 * per-file define; callers retain the ordinary public Push entry point. */
#include <stddef.h>
#include "PunchOutNativeDirectCommands.h"
#include "PunchOutNativeDirectRaster.h"
#include "PunchOutNativeSourcePair.h"
_Static_assert(sizeof(PO_NativeDirectCommands)==50 &&
    offsetof(PO_NativeDirectCommands,cache)==0 &&
    offsetof(PO_NativeDirectCommands,zero_id)==10 &&
    offsetof(PO_NativeDirectCommands,seed)==14 &&
    offsetof(PO_NativeDirectCommands,previous)==17 &&
    offsetof(PO_NativeDirectCommands,epoch)==41 &&
    offsetof(PO_NativeDirectCommands,error)==42 &&
    offsetof(PO_NativeDirectCommands,phase)==43 &&
    offsetof(PO_NativeDirectCommands,rows)==44 &&
    offsetof(PO_NativeDirectCommands,initial_trim)==47,"assembly row coordinator state");
_Static_assert(sizeof(PO_NativeDirectRow)==11 &&
    offsetof(PO_NativeDirectRow,id)==0 && offsetof(PO_NativeDirectRow,a)==4 &&
    offsetof(PO_NativeDirectRow,b)==6 && offsetof(PO_NativeDirectRow,x)==8 &&
    offsetof(PO_NativeDirectRow,ax)==9 && offsetof(PO_NativeDirectRow,bx)==10,
    "assembly semantic input row");
_Static_assert(sizeof(PO_NativeSourceCache)==20 &&
    offsetof(PO_NativeSourceCache,records)==0 && offsetof(PO_NativeSourceCache,zero)==12 &&
    offsetof(PO_NativeDirectRecords,rows)==10,"assembly source cache ABI");

/* Metadata-only adapter. Coordination stays in assembly on misses too; the
 * checked record reader/classifier remain separate conversion targets. */
u8 PO_NativeDirectCommands_PlanMiss(PO_NativeDirectCommands *s,
    const PO_NativeDirectRow *row,u32 *at,u8 *code){
    PO_NativeDirectSpan source;PO_NativeDirectRasterPlan plan;
    if(!PO_NativeDirectRecords_Describe(s->cache->records,row->id,&source) ||
       !PO_NativeSourceCache_IsOpen() || s->epoch!=PO_NativeSourceCache_Epoch() ||
       !PO_NativeSourcePair_IsCurrent((const PO_NativeSourcePair*)s->cache)){
        s->error=PO_DIRECT_COMMAND_CACHE;s->phase=0;return 0;
    }
    if(!PO_NativeDirectRaster_Plan(&source,row->x,s->erase_start,s->wide,&plan)){
        s->error=PO_DIRECT_COMMAND_FORMAT;s->phase=0;return 0;
    }
    if(plan.kind==PO_DIRECT_RASTER_EXPAND || (!s->rows && plan.kind==PO_DIRECT_RASTER_MASKED))return 2;
    if(plan.kind!=PO_DIRECT_RASTER_ZERO){*at=plan.address;*code=plan.code;}
    return 1;
}
