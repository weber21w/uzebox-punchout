#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include "NativeStreamingForeground.h"
#include "NativeFieldBatch.h"
#include "PunchOutNativeSourcePair.h"
extern u8 PO_NativeFieldEvents_Copy(const PO_NativeRowSource*,u8*);

static u8 active(const PO_NativeStreamingForeground *a){
    __asm__ __volatile__("":::"memory");
    return PO_NativeSourceCache_IsOpen() && a->epoch==PO_NativeSourceCache_Epoch() && a->owner==PO_NativeSourcePair_Front();
}
static u8 fail(PO_NativeStreamingForeground *a,u8 error){
    a->ready=0;a->job->foreground->valid=0;a->job->index->error=error;return 0;
}
__attribute__((section(".native_fg_fill"),noinline)) u8 PO_NativeStreamingForeground_Init(const PO_NativeImmutableFightJob *j){
    if(!j || !j->foreground)return 0;
    PO_NativeForegroundSRAM *f=j->foreground;f->valid=0;
    PO_NativeForegroundIndex *s=j->index;
    const PO_NativeRowSource *source=j->source;
    const PO_NativeImmutableSources *catalog=j->commands?j->commands->sources:0;
    if(!s || !source || !source->oam || !j->work || !f->rows || !catalog || catalog->ready!=1 ||
       j->capacity<432 || !s->rows || !s->groups || source->match!=s->match || s->match!=catalog->match ||
       s->rows!=catalog->rows || s->zero!=catalog->zero_id || (source->height!=8 && source->height!=16) ||
       source->low_fe>31 || source->high_fe>31 || (s->error && s->error!=PO_FOREGROUND_INDEX_INTERRUPTED))return 0;
    PO_NativeStreamingForeground *a=(void*)f->rows;
    a->ready=0;a->job=j;a->epoch=PO_NativeSourceCache_Epoch();a->owner=PO_NativeSourcePair_Front();
    a->start=a->end=80;a->vector_valid=0;a->source=*source;f->epoch=a->epoch;s->error=0;
    if(!active(a))return fail(a,PO_FOREGROUND_INDEX_INTERRUPTED);
    if(!PO_NativeFieldEvents_Copy(source,j->work))return 0;
    j->work[390]=0;
    if(!active(a))return fail(a,PO_FOREGROUND_INDEX_INTERRUPTED);
    f->valid=PO_STREAM_FG_ABI;return 1;
}
/* Prototype slow group path; the per-row fast path will be selected in ASM
 * after semantic/timing proof. No snapshot or prior-buffer foreground reuse.
 */
__attribute__((noinline)) u8 PO_NativeStreamingForeground_RowSlow(PO_NativeImmutableStream *v,u8 y,PO_NativeDirectRow *row){
    if(!v || !row || !v->foreground || v->foreground->valid!=PO_STREAM_FG_ABI || y<80 || y>=224)return 0;
    PO_NativeStreamingForeground *a=(void*)v->foreground->rows;
    if(!a || !a->job || a->job->stream!=v || a->epoch!=v->epoch || !active(a))return 0;
    const PO_NativeImmutableFightJob *j=a->job;
    if(a->ready!=PO_STREAM_FG_ABI || y<a->start || y>=a->end){
        a->ready=0;j->work[390]=0;
        a->source.y=y;a->start=y;a->end=y+1;
        while(a->end<224 && !(v->events[(a->end-80)>>3]&(1<<((a->end-80)&7))))++a->end;
        a->length=PO_NativeFieldForeground(&a->source,a->key,307,j->work);
        if(a->length==PO_NATIVE_ROW_BAD)return 0;
        u16 n=PO_NativeStreamingForeground_Normalize(a->key,a->length,j->work+34);
        if(n==PO_NATIVE_ROW_BAD)return fail(a,PO_FOREGROUND_INDEX_FORMAT);
        if(n){
            if(a->end-y>8)return fail(a,PO_FOREGROUND_INDEX_FORMAT);
            a->vector_valid=PO_NativeForegroundVector_Find(j->index,j->work+34,n,a->vector);
            if(!active(a))return fail(a,PO_FOREGROUND_INDEX_INTERRUPTED);
            if(!a->vector_valid)return 0;
        }else{
            a->vector_valid=255;
            for(u8 i=0;i<8;++i){a->vector[i].record=j->index->zero;a->vector[i].x=88;}
        }
        if(!active(a))return fail(a,PO_FOREGROUND_INDEX_INTERRUPTED);
        a->ready=PO_STREAM_FG_ABI;
    }
    u8 fine=y&7;
    if(!(a->vector_valid&(1<<fine)))return 0;
    u16 id=a->vector[fine].record;u8 x=a->vector[fine].x;
    if(id>=j->index->rows || x<16 || x>143)return fail(a,PO_FOREGROUND_INDEX_FORMAT);
    row->id=id;row->x=x;return active(a);
}
/* Paired only with the checked canonical memo miss. The full ordered key
 * remains distinct from the compact foreground-only lookup key. Viewport
 * header is resolved by the original row body and patched here exactly.
 */
u16 PO_NativeStreamingForeground_FullKey(const PO_NativeRowSource *s,u8 *to,u16 capacity,u8 *work){
    if(!s || !to || !work || capacity<307)return PO_NATIVE_ROW_BAD;
    PO_NativeStreamingForeground *a=(void*)(uintptr_t)(work[18]|((u16)work[19]<<8));
    if(!a || a->ready!=PO_STREAM_FG_ABI || !active(a) || a->job->work!=work ||
       s->y<a->start || s->y>=a->end || s->oam!=a->source.oam || s->height!=a->source.height ||
       s->low_fe!=a->source.low_fe || s->high_fe!=a->source.high_fe || s->match!=a->source.match ||
       a->length<2 || a->length>307)return PO_NATIVE_ROW_BAD;
    memcpy(to,a->key,a->length);to[0]=s->match;to[1]=s->scroll;
    return active(a)?a->length:PO_NATIVE_ROW_BAD;
}
#ifdef __AVR__
_Static_assert(sizeof(PO_NativeStreamingForeground)==349 && offsetof(PO_NativeStreamingForeground,source)==341 &&
    offsetof(PO_NativeStreamingForeground,job)==333 && offsetof(PO_NativeStreamingForeground,ready)==339,"streaming FG arena ABI");
#endif
