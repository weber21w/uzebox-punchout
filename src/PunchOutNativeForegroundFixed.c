#include "PunchOutNativeForegroundFixed.h"
#include "PunchOutNativeRowStorage.h"
#include "TripletAssets.h"

static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u8 epoch(void){
    __asm__ __volatile__("":::"memory");
    u8 value=PO_NativeRowStorage_Epoch();
    __asm__ __volatile__("":::"memory");
    return value;
}
static u8 fail(PO_NativeForegroundIndex *s,u8 error){s->error=error;return 0;}
static u8 physical(PO_NativeForegroundIndex *s,u32 at,u8 *to,u8 n){
    if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)
        return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(s->source_epoch!=epoch())return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    u8 ok=PO_NativeRowStorage_ReadPhysical(at,to,n);
    if(s->source_epoch!=epoch())return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    return ok?1:fail(s,PO_FOREGROUND_INDEX_IO);
}
static u8 read(PO_NativeForegroundIndex *s,u16 at,u8 *to,u8 n){
    if(at>=s->size || n>s->size-at)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    return physical(s,s->address+at,to,n);
}
static u8 initialize(PO_NativeForegroundIndex *s,u8 match){
    u8 raw[24];
    if(!physical(s,PO_T3_HEADER,raw,4))return 0;
    if(word(raw)!=0x4e50 || word(raw+2)!=0x3235)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(!physical(s,PO_T3_EXTRA+32UL,raw,11))return 0;
    if(word(raw)!=0x4746 || word(raw+2)!=0x3436 || raw[4]!=match || raw[5]!=1)
        return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    s->address=word(raw+6)|((u32)raw[8]<<16);s->size=word(raw+9);
    if(s->size<40 || s->address>=131072UL || s->address+s->size>131072UL ||
       (u32)(u16)s->address+s->size>65536UL)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(!read(s,0,raw,24))return 0;
    s->groups=word(raw+6);s->buckets=word(raw+8);s->entries=word(raw+12);
    s->vectors=word(raw+14);s->rows=word(raw+18);s->bits=raw[5];s->match=match;
    if(word(raw)!=0x4746 || word(raw+2)!=0x3436 || raw[4]!=match || raw[22]!=2 || raw[23] ||
       !s->groups || !s->buckets || s->buckets>256 || (s->buckets&(s->buckets-1)) ||
       word(raw+10)!=24 || s->entries!=24+s->buckets*2 || s->entries>=s->vectors ||
       s->vectors>=s->size || (s->size-s->vectors)%25 || word(raw+16)!=s->size || !s->rows || s->bits<1 || s->bits>16 ||
       (s->bits<16 && (u32)s->rows>((u32)1<<s->bits)) || raw[20]<7 || raw[20]>247 || !raw[21])
        return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(!physical(s,PO_T3_EXTRA+26UL,raw,2))return 0;
    if(word(raw)!=s->rows)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(!physical(s,PO_T3_HEADER+24UL,raw,4))return 0;
    s->zero=word(raw);
    if(raw[2] || raw[3] || s->zero>=s->rows)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    return 1;
}
u8 PO_NativeForegroundFixed_Init(PO_NativeForegroundIndex *to,u8 match){
    if(!to || match>13)return 0;
    for(u8 attempt=0;attempt<3;++attempt){
        PO_NativeForegroundIndex s={0};s.source_epoch=epoch();
        u8 ok=initialize(&s,match);
        if(s.error==PO_FOREGROUND_INDEX_INTERRUPTED || s.source_epoch!=epoch())continue;
        if(!ok)return 0;
        *to=s;return 1;
    }
    return 0;
}

extern u8 PO_NativeForegroundVector_ReadChecked(PO_NativeForegroundIndex*,u16,u8*,u8);
u8 PO_NativeForegroundFixed_Finish(PO_NativeForegroundIndex *s,const u8 *key,
    u16 at,PO_NativeForegroundSelection *to){
    u8 raw[25];
    if(at<s->vectors || (at-s->vectors)%25)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(!PO_NativeForegroundVector_ReadChecked(s,at,raw,25))return 0;
    PO_NativeForegroundSelection value[8];
    u8 valid=PO_NativeForegroundFixed_Decode(s,key,raw,25,value);
    if(s->source_epoch!=epoch())return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    if(!valid)return 0;
    for(u8 i=0;i<8;++i)to[i]=value[i];
    return valid;
}
