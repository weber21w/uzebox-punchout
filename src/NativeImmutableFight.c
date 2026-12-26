#include <stdint.h>
#include <stddef.h>
#include "NativeImmutableFight.h"
#include "PunchOutNativeSourcePair.h"
static u8 overlap(const void *a,u16 n,const void *b,u16 m){
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;return x<=y?y-x<n:x-y<m;
}
static u8 active(u8 epoch,u8 owner){
    __asm__ __volatile__("":::"memory");
    return PO_NativeSourceCache_IsOpen() && PO_NativeSourceCache_Epoch()==epoch && PO_NativeSourcePair_Front()==owner;
}
static __attribute__((noinline)) u8 valid(const PO_NativeImmutableFightJob *j,PO_NativeDirectField *to){
    if(!j || !to || !j->stream || !j->commands || !j->commands->sources || !j->commands->batch ||
       !j->index || !j->foreground || !j->foreground->rows || !j->reader || !j->reader->cache ||
       !j->source || !j->source->oam || !j->work || j->capacity<448 || j->buffer>1 || j->tired>1 ||
       j->wide>1 || j->erase_start>(j->wide?64:48))return 0;
    PO_NativeImmutableSources *s=j->commands->sources;
    if(s->ready!=1 || s->match!=j->source->match || s->match!=j->reader->match || s->match!=j->index->match ||
       s->rows!=j->index->rows || s->zero_id!=j->index->zero || j->commands->zero_id!=s->zero_id ||
       j->commands->front!=s->command[0] || j->commands->back!=s->command[1] ||
       j->commands->blank!=j->reader->blank || !j->reader->blank || j->reader->blank>=16384)return 0;
    u8 cap=j->commands->capacity;if(cap<10 || cap>250 || cap%10)return 0;
    const void *objects[]={j,to,j->stream,j->commands,s,j->index,j->foreground,j->reader,
        j->source,j->source->oam,j->commands->batch,j->foreground->rows};
    const u16 sizes[]={sizeof(*j),sizeof(*to),sizeof(*j->stream),sizeof(*j->commands),sizeof(*s),sizeof(*j->index),
        sizeof(*j->foreground),sizeof(*j->reader),sizeof(*j->source),256,cap,432};
    for(u8 i=0;i<12;++i){
        if(overlap(objects[i],sizes[i],j->work,448) || overlap(objects[i],sizes[i],j->reader->cache,16))return 0;
        for(u8 k=0;k<i;++k)if(overlap(objects[i],sizes[i],objects[k],sizes[k]))return 0;
    }
    if(overlap(j->reader->cache,16,j->work,432))return 0;
    return 1;
}
u8 PO_NativeImmutableFight_Visit(void *context,u8 y,u8 phase,PO_NativeDirectRow *row){
    PO_NativeImmutableStream *s=context;
    if(!s || !row)return 0;
    if(s->phase!=1 || s->error || s->rows>=144 || y!=(u8)(80+s->rows) || phase>1){s->error=1;s->phase=0;return 0;}
    if(!phase){
        if(!s->foreground->valid || s->foreground->epoch!=s->epoch){s->error=2;s->phase=0;return 0;}
        const u8 *p=s->foreground->rows+(u16)s->rows*3;row->id=p[0]|((u16)p[1]<<8);row->x=p[2];return 1;
    }
    if(!PO_NativeImmutableCommands_Push(s->commands,row)){s->error=3;s->phase=0;return 0;}
    ++s->rows;return 1;
}
u8 PO_NativeImmutableFight_Run(const PO_NativeImmutableFightJob *j,PO_NativeDirectField *to){
    if(!valid(j,to))return 0;
    u8 epoch=PO_NativeSourceCache_Epoch(),owner=PO_NativeSourcePair_Front();
    if(owner>1 || j->buffer!=(owner^1) || !active(epoch,owner))return 0;
    PO_NativeImmutableStream *s=j->stream;PO_NativeImmutableCommands *commands=j->commands;
    s->phase=0;s->error=0;s->rows=0;s->epoch=epoch;s->commands=commands;s->foreground=j->foreground;
    commands->phase=0;commands->error=0;
    u8 ok=0;
    if(!PO_NativeForegroundSRAM_Fill(j->index,j->source,j->work,j->capacity,j->foreground,commands->sources) ||
       !j->foreground->valid || j->foreground->epoch!=epoch || !active(epoch,owner)){s->error=2;goto done;}
    for(u8 i=0;i<18;++i)s->events[i]=j->work[i];
    if(!PO_NativeFieldBatch_Begin(j->work,j->capacity,j->source->oam,j->source->height,j->top,j->source->scroll) ||
       !active(epoch,owner)){s->error=4;goto done;}
    uintptr_t events=(uintptr_t)s->events;j->work[388]=events;j->work[389]=events>>8;j->work[390]=0;
    if(!PO_NativeImmutableCommands_Begin(commands,j->buffer,j->erase_start,j->wide) || !active(epoch,owner)){s->error=3;goto done;}
    s->phase=1;
    if(!PO_NativeFightRows_Visit(j->reader,j->source,j->top,j->tired,j->work,j->capacity,PO_NativeImmutableFight_Visit,s) ||
       s->rows!=144 || j->reader->error || !active(epoch,owner)){if(!s->error)s->error=5;goto done;}
    PO_NativeDirectField result;
    if(!PO_NativeImmutableCommands_Finish(commands,&result) || !active(epoch,owner)){s->error=3;goto done;}
    *to=result;s->phase=2;ok=1;
done:
    if(!ok){s->phase=0;commands->phase=0;}
    j->reader->cache_valid=0;return ok;
}
#ifdef __AVR__
_Static_assert(sizeof(PO_NativeImmutableFightJob)==21 && sizeof(PO_NativeImmutableStream)==26 && sizeof(PO_NativeForegroundSRAM)==4,"immutable field ABI");
#endif
