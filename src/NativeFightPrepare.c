#include <stdint.h>
#include "NativeFightPrepare.h"

static u8 overlap(const void *a,u16 n,const void *b,u16 m){
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return x<=y?y-x<n:x-y<m;
}
static u8 active(u8 epoch){
    __asm__ __volatile__("":::"memory");
    return PO_NativeSourceCache_IsOpen() && PO_NativeSourceCache_Epoch()==epoch;
}
static __attribute__((noinline)) void invalidate(const PO_NativeFightPrepare *job){
    job->plan->phase=0;job->plan->error=0;
    job->commands->phase=0;job->commands->error=0;
}

u8 PO_NativeFightPrepare_Run(const PO_NativeFightPrepare *job,PO_NativeDirectField *to){
    if(!job || !to || !job->plan || !job->commands || !job->index ||
       !job->foreground || !job->reader || !job->source || !job->source->oam ||
       !job->work || job->capacity<448 || !job->commands->cache ||
       job->commands->cache->work!=job->work || job->buffer>1 || job->tired>1 ||
       job->wide>1 || job->erase_start>(job->wide?64:48) ||
       job->source->match!=job->index->match ||
       overlap(job,sizeof(*job),job->work,448) || overlap(to,sizeof(*to),job,sizeof(*job)) ||
       overlap(job->source,sizeof(*job->source),job->work,448) ||
       overlap(job->source->oam,256,job->work,448))return 0;
    u8 epoch=PO_NativeSourceCache_Epoch();
    if(!active(epoch))return 0;
    invalidate(job);
    PO_NativeDirectField field;
    if(!PO_NativeForegroundRows_Fill(job->index,job->source,job->work,job->capacity,job->foreground) ||
       !active(epoch) || !PO_NativeForegroundRows_Ready(job->foreground))return 0;
    if(!PO_NativeFieldBatch_Begin(job->work,job->capacity,job->source->oam,
           job->source->height,job->top,job->source->scroll) || !active(epoch))return 0;
    if(!PO_NativeFightPlan_Init(job->plan,job->commands,job->foreground,job->buffer) ||
       !PO_NativeFightPlan_Stage(job->plan,job->reader,job->source,job->top,job->tired,
           job->work,job->capacity) || !active(epoch))return 0;
    if(!PO_NativeFightPlan_Consume(job->plan,job->erase_start,job->wide,&field) || !active(epoch))return 0;
    *to=field;return 1;
}
