#include <stddef.h>
#include "NativeImmutableSources.h"
#include "PunchOutNativeSourceCache.h"
#include "TripletAssets.h"

static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u8 range(u32 a,u16 n){return n && a<131072UL && a+n<=131072UL && (u32)(u16)a+n<=65536UL;}
static u8 overlap(u32 a,u16 n,u32 b,u16 m){return a<b+m && b<a+n;}
static u16 crc(const u8 *p,u8 n){
    u16 c=65535;
    while(n--){c^=(u16)*p++<<8;for(u8 i=0;i<8;++i)c=(c&32768)?(c<<1)^0x1021:c<<1;}
    return c;
}
static u8 admitted(u8 epoch){
    __asm__ __volatile__("":::"memory");
    u8 ok=PO_NativeSourceCache_IsOpen() && epoch==PO_NativeSourceCache_Epoch();
    __asm__ __volatile__("":::"memory");return ok;
}
static u8 read(u8 epoch,u32 at,u8 *to,u8 n){
    if(!range(at,n) || !admitted(epoch))return 0;
    u8 ok=PO_NativeSourceCache_Read(at,to,n);
    return admitted(epoch) && ok;
}
/* Fixed regions plus every directory-owned extent are disjoint. This also
 * prevents malformed command addresses from overwriting immutable pixels. */
static u8 add(u32 *at,u16 *size,u8 *count,u32 a,u16 n){
    if(!range(a,n) || overlap(a,n,PO_T3_EXTRA,512) ||
       overlap(a,n,PO_T3_HEADER,512) || overlap(a,n,PO_T3_CROWD_CACHE,5632))return 0;
    for(u8 i=0;i<*count;++i)if(overlap(a,n,at[i],size[i]))return 0;
    at[*count]=a;size[(*count)++]=n;return 1;
}
u8 PO_NativeImmutableSources_Init(PO_NativeImmutableSources *to){
    if(!to)return 0;
    PO_NativeImmutableSources s={0};s.epoch=PO_NativeSourceCache_Epoch();
    u8 raw[64],pointer[15];u32 at[9];u16 size[9];u8 regions=0;
    if(!read(s.epoch,PO_T3_HEADER,raw,28) || word(raw)!=0x4e50 || word(raw+2)!=0x3435)return 0;
    u32 zero=triple(raw+24)|((u32)raw[27]<<24);
    if(!read(s.epoch,PO_T3_EXTRA+437,pointer,15) || word(pointer)!=0x5249 || word(pointer+2)!=0x3435 ||
       pointer[11]!=64 || pointer[14]!=1 || crc(pointer,12)!=word(pointer+12))return 0;
    s.rows=word(pointer+4);s.segments=pointer[6];s.match=pointer[7];
    if(!s.rows || s.rows>=32768 || !s.segments || s.segments>3 || s.match>13 || zero>=s.rows)return 0;
    s.zero_id=zero;
    u32 directory=triple(pointer+8);
    if(!add(at,size,&regions,directory,64) || !read(s.epoch,directory,raw,64) ||
       word(raw)!=0x5249 || word(raw+2)!=0x3435 || raw[4]!=s.match || raw[5]!=1 || raw[6]!=s.segments || raw[7] ||
       word(raw+8)!=s.rows || word(raw+15)!=s.zero_id || crc(raw,62)!=word(raw+62))return 0;
    s.metadata=triple(raw+10);s.metadata_bytes=word(raw+13);
    if(s.metadata_bytes<23 || s.metadata_bytes>=32768 || !add(at,size,&regions,s.metadata,s.metadata_bytes))return 0;
    u16 first=0;
    for(u8 i=0;i<s.segments;++i){
        const u8 *p=raw+25+i*7;PO_NativeImmutableSpan *v=s.span+i;
        v->first=word(p);v->count=word(p+2);v->address=triple(p+4);
        u32 bytes=(u32)v->count*22;
        if(v->first!=first || !v->count || v->count>s.rows-first || bytes>65535 || !add(at,size,&regions,v->address,bytes))return 0;
        if(s.zero_id>=first && s.zero_id-first<v->count)s.zero=v->address+(u16)(s.zero_id-first)*22;
        first+=v->count;
    }
    if(first!=s.rows)return 0;
    for(u8 i=25+s.segments*7;i<62;++i)if(raw[i])return 0;
    if(!read(s.epoch,PO_T3_EXTRA+398,raw,14) || word(raw)!=0x524e || word(raw+2)!=0x3435 || word(raw+4)!=704 ||
       raw[6]!=1 || word(raw+7)!=s.metadata_bytes || triple(raw+9)!=s.metadata || word(raw+12)!=s.metadata_bytes)return 0;
    if(!read(s.epoch,s.metadata,raw,20) || word(raw)!=0x524e || word(raw+2)!=0x3435 || raw[4]!=s.match || raw[5] ||
       word(raw+8)!=s.metadata_bytes-20 || word(raw+10) || word(raw+12)!=20 || raw[19]!=1)return 0;
    if(!read(s.epoch,PO_T3_EXTRA,raw,30) || word(raw)!=0x4353 || word(raw+2)!=0x3435 || raw[4]!=s.match ||
       raw[5]!=144 || raw[6]!=10 || raw[7] || triple(raw+8) || triple(raw+11) || triple(raw+14)!=s.zero ||
       word(raw+26)!=s.rows || raw[28]>1 || raw[29])return 0;
    for(u8 i=0;i<2;++i){
        u32 a=triple(raw+17+i*3);if(a<65536UL || !add(at,size,&regions,a,1520))return 0;s.command[i]=a;
    }
    u32 pose=triple(raw+23);if(!add(at,size,&regions,pose,448))return 0;s.pose=pose;
    if(!read(s.epoch,PO_T3_EXTRA+32,raw,11) || word(raw)!=0x4746 || word(raw+2)!=0x3436 || raw[4]!=s.match || raw[5]!=1 ||
       !add(at,size,&regions,triple(raw+6),word(raw+9)))return 0;
    if(!read(s.epoch,s.zero,raw,22))return 0;
    for(u8 i=0;i<22;++i)if(raw[i])return 0;
    if(!admitted(s.epoch))return 0;s.ready=1;*to=s;return 1;
}
u8 PO_NativeImmutableSources_Address(const PO_NativeImmutableSources *s,u32 id,u32 *to){
    if(!s || !to || s->ready!=1 || !s->segments || s->segments>3 || id>=s->rows)return 0;
    for(u8 i=0;i<s->segments;++i){
        const PO_NativeImmutableSpan *v=s->span+i;
        if(id<v->first || id-v->first>=v->count)continue;
        if(v->address>=131072UL)return 0;
        u32 address=v->address+(id-v->first)*22;
        if(!range(address,22))return 0;
        *to=address;return 1;
    }
    return 0;
}
#ifdef __AVR__
_Static_assert(sizeof(PO_NativeImmutableSources)==50 && sizeof(PO_NativeImmutableSpan)==8,"IR54 state ABI");
_Static_assert(offsetof(PO_NativeImmutableSources,span)==26 && offsetof(PO_NativeImmutableSources,ready)==25,"IR54 assembly offsets");
#endif
