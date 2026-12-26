#include <stdint.h>
#include <avr/pgmspace.h>
#include "NativeFightStream.h"

static const u8 layouts[25] PROGMEM={
#include "NativeFightStreamLayouts.inc"
};
extern u8 PO_NativeFightStream_VisitAsm(void*,u8,u8,PO_NativeDirectRow*);

static u8 active(u8 epoch){
    __asm__ __volatile__("":::"memory");
    return PO_NativeSourceCache_IsOpen() && PO_NativeSourceCache_Epoch()==epoch;
}
static u8 overlap(const void *a,u16 n,const void *b,u16 m){
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return x<=y?y-x<n:x-y<m;
}
static u8 fail(PO_NativeFightStream *s,u8 error){s->error=error;s->phase=0;return 0;}

/* Release the descriptor/size arrays before entering the deep row/cache
 * call graph. These checks are sequential, not concurrent arena storage. */
static __attribute__((noinline)) u8 valid(const PO_NativeFightStreamJob *job,PO_NativeDirectField *to){
    if(!job || !to || !job->stream || !job->commands || !job->index ||
       !job->foreground || !job->reader || !job->source || !job->source->oam ||
       !job->work || job->capacity<448 || !job->commands->cache ||
       !job->commands->cache->work || !job->commands->cache->records ||
       !job->commands->batch || job->buffer>1 || job->tired>1 || job->wide>1 ||
       job->erase_start>(job->wide?64:48) ||
       job->source->match!=job->index->match)return 0;
    PO_NativeDirectCommands *commands=job->commands;
    u8 capacity=commands->capacity;
    if(capacity<10 || capacity>250 || capacity%10)return 0;
    /* Reject every writable-arena overlap before either arena is touched.
     * Also reject output/descriptor aliasing: failure is atomic for *to. */
    const void *objects[]={job,to,job->stream,commands,commands->cache,
        commands->cache->records,job->index,job->foreground,job->reader,
        job->source,job->source->oam,commands->batch};
    const u16 sizes[]={sizeof(*job),sizeof(*to),sizeof(*job->stream),sizeof(*commands),
        sizeof(*commands->cache),sizeof(*commands->cache->records),sizeof(*job->index),
        sizeof(*job->foreground),sizeof(*job->reader),sizeof(*job->source),256,capacity};
    if(overlap(job->work,448,commands->cache->work,448))return 0;
    for(u8 i=0;i<12;++i){
        if(overlap(objects[i],sizes[i],job->work,448) ||
           overlap(objects[i],sizes[i],commands->cache->work,448))return 0;
        for(u8 j=0;j<i;++j)if(overlap(objects[i],sizes[i],objects[j],sizes[j]))return 0;
    }
    /* Reader cache may live at rowwork432..447, never in the hash/batch. */
    if(!job->reader->cache || overlap(job->reader->cache,16,commands->cache->work,448) ||
       overlap(job->reader->cache,16,job->work,432))return 0;
    for(u8 i=0;i<12;++i)if(overlap(objects[i],sizes[i],job->reader->cache,16))return 0;
    return 1;
}

u8 PO_NativeFightStream_Run(const PO_NativeFightStreamJob *job,PO_NativeDirectField *to){
    if(!valid(job,to))return 0;
    PO_NativeDirectCommands *commands=job->commands;
    u8 capacity=commands->capacity,epoch=PO_NativeSourceCache_Epoch();
    if(!active(epoch))return 0;
    PO_NativeFightStream *s=job->stream;
    s->phase=0;s->error=0;commands->phase=0;commands->error=0;
    if(!PO_NativeForegroundRows_Fill(job->index,job->source,job->work,job->capacity,job->foreground) ||
       !active(epoch) || !PO_NativeForegroundRows_Ready(job->foreground) ||
       !PO_NativeFieldBatch_Begin(job->work,job->capacity,job->source->oam,
           job->source->height,job->top,job->source->scroll) || !active(epoch))return 0;
    PO_NativeFightPlan checked;
    if(!PO_NativeFightPlan_Init(&checked,commands,job->foreground,job->buffer))return 0;
    u8 packed=pgm_read_byte(layouts+capacity/10-1),emit_capacity=(packed>>3)*10;
    *s=(PO_NativeFightStream){commands,job->foreground,checked.command,
        epoch,0,0,0,capacity,packed&7,job->buffer};
    commands->capacity=emit_capacity;
    u8 ok=0;
    if(!PO_NativeDirectCommands_Begin(commands,job->buffer,job->erase_start,job->wide) ||
       commands->command!=s->command || !active(epoch)){fail(s,PO_FIGHT_PLAN_COMMAND);goto done;}
    s->phase=3;
    if(!PO_NativeFightRows_Visit(job->reader,job->source,job->top,job->tired,
        job->work,job->capacity,PO_NativeFightStream_VisitAsm,s) || s->rows!=144 || !active(epoch)){
        fail(s,s->error?s->error:active(epoch)?PO_FIGHT_PLAN_ROW:PO_FIGHT_PLAN_WINDOW);goto done;
    }
    s->phase=0;
    PO_NativeDirectField field;
    if(!PO_NativeDirectCommands_Finish(commands,&field) || !active(epoch)){
        fail(s,PO_FIGHT_PLAN_COMMAND);goto done;
    }
    *to=field;s->phase=2;ok=1;
done:
    commands->capacity=capacity;
    job->reader->cache_valid=0;
    return ok;
}
