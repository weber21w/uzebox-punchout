#include <stddef.h>
#include <stdint.h>
#include "NativeIndependentGroupCache.h"
static PO_NativeIndependentGroupCache *cache(u8 *work){
    return (PO_NativeIndependentGroupCache*)(uintptr_t)(work[16]|((u16)work[17]<<8));
}
static u8 interrupted(PO_NativeRowStorage *s){s->cache_valid=0;s->error=PO_ROW_STORAGE_INTERRUPTED;return 0;}
u8 PO_NativeIndependent_CachedFind(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,u16 length,
    PO_NativeRowSelection *to,u8 *work){
    if(!s || !key || !to || !work || key!=work+341 || (length && fg!=work+34) || key[4]>7)return 0;
    if(s->error)return 0;
    PO_NativeIndependentGroupCache *c=cache(work);if(!c)return 0;
    u8 epoch=PO_NativeRowStorage_Epoch(),fine=key[4],same=c->ready==PO_GROUP_CACHE_READY &&
        c->epoch==epoch && c->reader==(u16)(uintptr_t)s && fine && work[33]==1;
    for(u8 i=0;i<6 && same;++i)if(c->key[i]!=key[i<4?i:i+1])same=0;
    if(!same){
        c->ready=0;
        if(!PO_NativeIndependent_Group(s,key,fg,length,c->programs,&c->accepted))return 0;
        if(epoch!=PO_NativeRowStorage_Epoch())return interrupted(s);
        for(u8 i=0;i<6;++i)c->key[i]=key[i<4?i:i+1];
        c->reader=(u16)(uintptr_t)s;c->epoch=epoch;
        __asm__ __volatile__("":::"memory");c->ready=PO_GROUP_CACHE_READY;
    }
    if(epoch!=PO_NativeRowStorage_Epoch())return interrupted(s);
    if(!(c->accepted&(1<<fine)))return 0;
    /* A versioned private descriptor, never a physical NR54 payload. The
     * original scalar decoder rejects its bytes0, so accidental public
     * dispatch fails closed. Only the paired cached decoder accepts it. */
    PO_NativeRowSelection selection={PO_GROUP_CACHE_TAG+fine,0,1,0,c->accepted,0};
    c->fine=fine;*to=selection;return 1;
}
u8 PO_NativeIndependent_CachedDecode(PO_NativeRowStorage *s,u16 address,u8 bytes,u8 count,u8 index,
    PO_NativeRowProgram *to,u8 *work){
    if(!s || !to || !work || s->error || bytes || count!=1 || index || address<PO_GROUP_CACHE_TAG || address>=PO_GROUP_CACHE_TAG+8)return 0;
    PO_NativeIndependentGroupCache *c=cache(work);u8 fine=address-PO_GROUP_CACHE_TAG;
    if(!c || c->ready!=PO_GROUP_CACHE_READY || c->reader!=(u16)(uintptr_t)s || c->fine!=fine || !(c->accepted&(1<<fine)))return 0;
    u8 epoch=PO_NativeRowStorage_Epoch();if(c->epoch!=epoch)return interrupted(s);
    PO_NativeRowProgram value=c->programs[fine];
    __asm__ __volatile__("":::"memory");
    if(epoch!=PO_NativeRowStorage_Epoch())return interrupted(s);
    *to=value;return 1;
}
#ifdef __AVR__
_Static_assert(sizeof(PO_NativeIndependentGroupCache)==140 && offsetof(PO_NativeIndependentGroupCache,ready)==128,"group cache ABI");
#endif
