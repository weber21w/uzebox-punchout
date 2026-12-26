/* Test-only independent portable oracle for NativeSourceFlatProbe.s.
 * This is not a production link requirement. */
#include "PunchOutNativeSourceCache.h"
extern volatile u8 po_epoch,po_native_prepare_open;
static u8 fail(PO_NativeSourceCache *s,u8 error){s->error=error;s->phase=0;return 0;}
static u8 admitted(PO_NativeSourceCache *s){return po_native_prepare_open && s->epoch==po_epoch;}
u8 PO_NativeSourceCache_FlatProbeReference(PO_NativeSourceCache *s,u32 id,u32 *address){
    if(!s || s->error)return 0;
    if(s->phase!=1 && s->phase!=5)return fail(s,PO_SOURCE_CACHE_PHASE);
    if(id>=s->records->rows)return fail(s,PO_SOURCE_CACHE_FORMAT);
    if(!admitted(s))return fail(s,PO_SOURCE_CACHE_WINDOW);
    u8 hash=((u8)id^(u8)(id>>8))*73U;if(hash>=160)hash-=160;
    u8 found=255;
    for(u16 step=0;step<160;++step){
        u8 slot=s->work[288+hash];
        if(slot==255)break;
        if(slot!=254){
            if(slot>=144)return fail(s,PO_SOURCE_CACHE_FORMAT);
            u8 *p=s->work+(u16)slot*2;
            if((p[0]|((u16)(p[1]&127)<<8))==id){found=slot;break;}
        }
        if(++hash==160)hash=0;
    }
    if(found!=255)s->work[(u16)found*2+1]|=128;
    __asm__ __volatile__("":::"memory");
    if(!admitted(s))return fail(s,PO_SOURCE_CACHE_WINDOW);
    if(found==255)return PO_SOURCE_CACHE_MISS;
    if(address)*address=s->pixels+(u16)found*22;
    return PO_SOURCE_CACHE_HIT;
}
