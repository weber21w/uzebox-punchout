#include "PunchOutNativeForegroundIndex.h"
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
    if(word(raw)!=0x4746 || word(raw+2)!=0x3236 || raw[4]!=match || raw[5]!=1)
        return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    s->address=word(raw+6)|((u32)raw[8]<<16);s->size=word(raw+9);
    if(s->size<40 || s->address>=131072UL || s->address+s->size>131072UL ||
       (u32)(u16)s->address+s->size>65536UL)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(!read(s,0,raw,24))return 0;
    s->groups=word(raw+6);s->buckets=word(raw+8);s->entries=word(raw+12);
    s->vectors=word(raw+14);s->rows=word(raw+18);s->bits=raw[5];s->match=match;
    if(word(raw)!=0x4746 || word(raw+2)!=0x3236 || raw[4]!=match || raw[22]!=1 || raw[23] ||
       !s->groups || !s->buckets || s->buckets>256 || (s->buckets&(s->buckets-1)) ||
       word(raw+10)!=24 || s->entries!=24+s->buckets*2 || s->entries>=s->vectors ||
       s->vectors>=s->size || word(raw+16)!=s->size || !s->rows || s->bits<1 || s->bits>16 ||
       (s->bits<16 && (u32)s->rows>((u32)1<<s->bits)) || raw[20]<7 || raw[20]>247 || !raw[21])
        return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(!physical(s,PO_T3_EXTRA+26UL,raw,2))return 0;
    if(word(raw)!=s->rows)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(!physical(s,PO_T3_HEADER+24UL,raw,4))return 0;
    s->zero=word(raw);
    if(raw[2] || raw[3] || s->zero>=s->rows)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    return 1;
}
u8 PO_NativeForegroundIndex_Init(PO_NativeForegroundIndex *to,u8 match){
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
static u8 valid_key(const u8 *p,u16 n){
    if(n<9 || n>249 || !p || p[0]<9 || p[0]>=240 || p[1]>7 || !p[2] || p[2]>61 ||
       n!=5+(u16)p[2]*4 || p[3]>7 || p[4]>7 || (p[7]&28))return 0;
    u8 minimum=255,maximum=0;
    for(u16 at=5;at<n;at+=4){
        if(p[at]>31 || (p[at+2]&32) || (u16)p[0]+p[at+3]>=240)return 0;
        if(p[at+3]<minimum)minimum=p[at+3];
        if(p[at+3]>maximum)maximum=p[at+3];
    }
    return minimum==0 && p[3]==(p[0]<16?16-p[0]:0) &&
        p[4]==((u16)p[0]+maximum>232?(u16)p[0]+maximum-232:0);
}
typedef struct {const u8 *p;u8 bytes,at;} Reader;
static u8 bits(Reader *r,u8 width,u16 *to){
    if((u16)r->at+width>(u16)r->bytes*8)return 0;
    u16 value=0;
    for(u8 i=0;i<width;++i,++r->at)
        if(r->p[r->at>>3]&(1<<(r->at&7)))value|=(u16)1<<i;
    *to=value;return 1;
}
static u8 vector(PO_NativeForegroundIndex *s,u16 at,u8 fine,u8 anchor,
                 PO_NativeForegroundSelection *to){
    u8 raw[28];
    if(at<s->vectors || !read(s,at,raw,1))return fail(s,s->error?s->error:PO_FOREGROUND_INDEX_FORMAT);
    u8 size=raw[0];
    if(size<4 || size>27 || !read(s,at+1,raw,size))return fail(s,s->error?s->error:PO_FOREGROUND_INDEX_FORMAT);
    u8 mask=raw[0],control=raw[1],width=control&15;
    if(!mask || control&224 || width>8)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    Reader r={raw+3,size-3,0};u16 id=0,delta;
    if(control&16)if(!bits(&r,s->bits,&id))return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    PO_NativeForegroundSelection value={0,0};
    for(u8 y=0;y<8;++y){
        if(!(mask&(1<<y)))continue;
        if(!(control&16))if(!bits(&r,s->bits,&id))return fail(s,PO_FOREGROUND_INDEX_FORMAT);
        if(!bits(&r,width,&delta) || id>=s->rows)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
        s16 origin=(s8)raw[2]+(s16)delta;
        if(origin<-128 || origin>127)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
        if(y==fine){
            s16 x=id==s->zero?88:(s16)anchor+8+origin;
            if(x<16 || x>143)return 0;
            value.record=id;value.x=x;
        }
    }
    if((u16)r.bytes*8-r.at>7)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    while(r.at<r.bytes*8){if(!bits(&r,1,&delta) || delta)return fail(s,PO_FOREGROUND_INDEX_FORMAT);}
    if(!(mask&(1<<fine)))return 0;
    if(s->source_epoch!=epoch())return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    *to=value;return 1;
}
u8 PO_NativeForegroundIndex_Find(PO_NativeForegroundIndex *s,const u8 *key,
    u16 n,u8 fine,PO_NativeForegroundSelection *to){
    if(!s || !to || fine>7 || !valid_key(key,n) || !s->rows || !s->groups)return 0;
    if(s->error && s->error!=PO_FOREGROUND_INDEX_INTERRUPTED)return 0;
    s->error=0;s->source_epoch=epoch();
    u8 hash=0xa7,raw[16];
    for(u16 i=2;i<n;++i)hash=(u8)((hash<<1)|(hash>>7))^key[i];
    if(!read(s,24+(u16)(hash&(s->buckets-1))*2,raw,2))return 0;
    u16 at=word(raw),remaining=s->groups;
    while(at){
        if(!remaining-- || at<s->entries || at>=s->vectors || s->vectors-at<5)
            return fail(s,PO_FOREGROUND_INDEX_FORMAT);
        if(!read(s,at,raw,5))return 0;
        u16 next=word(raw),vp=word(raw+2);u8 size=raw[4],equal=size==n-2;
        if(size<7 || size>247 || size>s->vectors-at-5)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
        if(equal){
            for(u8 offset=0;offset<size;){
                u8 take=size-offset;if(take>16)take=16;
                if(!read(s,at+5+offset,raw,take))return 0;
                for(u8 i=0;i<take;++i)if(raw[i]!=key[2+offset+i])equal=0;
                if(!equal)break;
                offset+=take;
            }
            if(equal)return vector(s,vp,(fine+key[1])&7,key[0],to);
        }
        at=next;
    }
    return 0;
}
