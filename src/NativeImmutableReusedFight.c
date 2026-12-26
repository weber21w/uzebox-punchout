#include <stdint.h>
#include <string.h>
#include "NativeReusedFight.h"
#include "NativeIndependentGroupCache.h"
#include "PlayableStorage.h"
#include "PunchOutNativeSourcePair.h"
extern u8 PO_NativeImmutableFight_Validate(const PO_NativeImmutableFightJob*,PO_NativeDirectField*);
extern u8 PO_NativeForegroundSRAM_Patch(PO_NativeForegroundIndex*,const PO_NativeRowSource*,u8*,u16,PO_NativeForegroundSRAM*,const PO_NativeImmutableSources*,const u8*);
extern u8 PO_NativeImmutablePatch_Row(PO_NativeImmutableReuse*,u8,const PO_NativeDirectRow*);
static u8 active(const PO_NativeImmutableReuse *s){return PO_NativeSourceCache_IsOpen() && s->epoch==PO_NativeSourceCache_Epoch() && s->owner==PO_NativeSourcePair_Front();}
static u8 overlap(const void *a,u16 n,const void *b,u16 m){uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;return x<=y?y-x<n:x-y<m;}
static u8 separate(const PO_NativeImmutableFightJob *j,PO_NativeImmutableReuse *s,PO_NativeDirectField *to){
    if(!s || s->catalog!=j->commands->sources || s->match!=j->source->match)return 0;
    const void *p[]={j,to,j->stream,j->commands,j->commands->sources,j->index,j->foreground,j->foreground->rows,j->reader,j->reader->cache,j->source,j->source->oam,j->commands->batch,j->work};
    const u16 n[]={sizeof(*j),sizeof(*to),sizeof(*j->stream),sizeof(*j->commands),sizeof(*s->catalog),sizeof(*j->index),sizeof(*j->foreground),432,sizeof(*j->reader),16,sizeof(*j->source),256,250,448};
    for(u8 i=0;i<14;++i)if(overlap(s,sizeof(*s),p[i],n[i]))return 0;return 1;
}
static void cfg(const PO_NativeImmutableFightJob *j,PO_NativeImmutableReuse *s,u8 *c){
    const PO_NativeImmutableSources *a=s->catalog;
    c[0]=a->match;c[1]=j->source->height;c[2]=j->source->low_fe;c[3]=j->source->high_fe;c[4]=j->top;c[5]=j->source->scroll;c[6]=j->tired;
    c[7]=s->generation;c[8]=s->generation>>8;c[9]=j->buffer;c[10]=j->erase_start;c[11]=j->wide;
    c[12]=a->command[j->buffer];c[13]=a->command[j->buffer]>>8;c[14]=a->rows;c[15]=a->rows>>8;c[16]=a->zero_id;c[17]=a->zero_id>>8;
    c[18]=j->reader->blank;c[19]=j->reader->blank>>8;
    for(u8 i=0;i<3;++i){c[20+i]=a->metadata>>(i*8);c[25+i]=a->zero>>(i*8);}
    c[23]=a->metadata_bytes;c[24]=a->metadata_bytes>>8;c[28]=1;c[29]=c[30]=c[31]=0;
}
static void prepared(const PO_NativeImmutableFightJob *j,PO_NativeImmutableReuse *s){
    PO_NativeImmutableCommands *c=j->commands;PO_NativeImmutableStream *v=j->stream;
    c->epoch=s->epoch;c->owner=s->owner;c->buffer=j->buffer;c->command=c->sources->command[j->buffer];c->rows=144;c->used=0;c->initial_trim=21;c->erase_start=j->erase_start;c->wide=j->wide;c->error=0;c->phase=2;
    v->commands=c;v->foreground=j->foreground;v->epoch=s->epoch;v->rows=144;v->error=0;v->phase=2;
    j->foreground->valid=0;
}
u8 PO_NativeImmutableReusedFight_Visit(void *context,u8 y,u8 phase,PO_NativeDirectRow *row){
    PO_NativeImmutableStream *v=context;PO_NativeImmutableReuse *s=v?v->reuse:0;
    if(!v || !s || !row || v->phase!=1 || v->error || s->phase!=2 || s->mode!=PO_IMMUTABLE_REUSE_PARTIAL || y<80 || y>=224 || phase>1)return 0;
    u8 i=y-80;if(!(s->mask[i>>3]&(1<<((i)&7))))return 0;
    if(!phase){
        if(i<v->rows || v->foreground->epoch!=s->epoch)return 0;
        v->rows=i;const u8 *p=v->foreground->rows+(u16)i*3;row->id=p[0]|((u16)p[1]<<8);row->x=p[2];return 1;
    }
    if(i!=v->rows || !PO_NativeImmutablePatch_Row(s,y,row)){v->error=3;v->phase=0;return 0;}
    v->rows=i+1;++v->processed;return 1;
}
u8 PO_NativeImmutableReusedFight_Run(const PO_NativeImmutableFightJob *j,PO_NativeImmutableReuse *s,PO_NativeDirectField *to){
    if(!PO_NativeImmutableFight_Validate(j,to) || !separate(j,s,to))return 0;
    if(PO_NativeSourcePair_Front()>1 || j->buffer!=(PO_NativeSourcePair_Front()^1) || !PO_NativeSourceCache_IsOpen())return 0;
    u8 configuration[32];cfg(j,s,configuration);PO_NativeDirectField result;
    u8 status=PO_NativeImmutableReuse_Probe(s,configuration,j->source->oam,j->work,&result),ok=0;
    if(!status)goto done;
    if(status==PO_IMMUTABLE_REUSE_HIT){
        prepared(j,s);if(!active(s))goto done;*to=result;ok=1;goto done;
    }
    if(!PO_NativeImmutableReuse_Invalidate(s))goto done;
    /* The SPI RAM shadow changes between game updates; discard the sparse
     * table reader's old RAM-block cache before classifying this update. */
    PO_TableReset();
    if(!active(s))goto done;
    if(status==PO_IMMUTABLE_REUSE_COLD){
        if(!PO_NativeImmutableFight_Run(j,&result) || !active(s))goto done;
    }else{
        /* Latch() reads the previous input snapshot but never mutates it.
         * Invalidation already succeeded; keep the transaction phase2. */
        s->phase=1;
        if(!PO_NativeFieldBatch_Begin(j->work,j->capacity,j->source->oam,j->source->height,j->top,j->source->scroll) ||
           !active(s) || !PO_NativeImmutableReuse_Latch(s,j->work+398,j->work))goto done;
        s->phase=2;
        if(PO_NativeImmutableReuse_Count(s)>64){
            if(!PO_NativeImmutableFight_Run(j,&result) || !active(s))goto done;
        }else{
            PO_NativeImmutableStream *v=j->stream;
            v->commands=j->commands;v->foreground=j->foreground;v->epoch=s->epoch;v->rows=0;v->processed=0;v->error=0;v->phase=0;
            v->reuse=s;v->group_cache=j->commands->batch+90;((PO_NativeIndependentGroupCache*)v->group_cache)->ready=0;
            j->commands->phase=0;j->commands->error=0;
            if(!PO_NativeForegroundSRAM_Patch(j->index,j->source,j->work,j->capacity,j->foreground,s->catalog,s->mask) || !active(s))goto done;
            for(u8 i=0;i<18;++i)v->events[i]=j->work[i];
            uintptr_t events=(uintptr_t)v->events;j->work[388]=events;j->work[389]=events>>8;j->work[390]=0;
            v->phase=1;
            if(!PO_NativeFightRows_Visit(j->reader,j->source,j->top,j->tired,j->work,j->capacity,PO_NativeImmutableReusedFight_Visit,v) ||
               v->processed!=PO_NativeImmutableReuse_Count(s) || j->reader->error || !active(s))goto done;
            result=(PO_NativeDirectField){s->catalog->command[j->buffer],21,j->wide?176-j->erase_start:0};
        }
    }
    if(!PO_NativeImmutableReuse_Commit(s,configuration,j->source->oam,j->work+398,&result,j->work) || !active(s))goto done;
    prepared(j,s);*to=result;ok=1;
done:
    if(!ok){s->error=s->error?s->error:3;s->phase=0;j->commands->phase=0;j->stream->phase=0;}
    j->reader->cache_valid=0;return ok;
}
