#include "PunchOutNativeForegroundVector.h"
#include "PunchOutNativeRowStorage.h"

static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u8 epoch(void){
    __asm__ __volatile__("":::"memory");
    u8 value=PO_NativeRowStorage_Epoch();
    __asm__ __volatile__("":::"memory");
    return value;
}
static u8 fail(PO_NativeForegroundIndex *s,u8 error){s->error=error;return 0;}
static u8 read(PO_NativeForegroundIndex *s,u16 at,u8 *to,u8 n){
    if(!n || at>=s->size || n>s->size-at)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    u32 physical=s->address+at;
    if(physical>=131072UL || physical+n>131072UL || (u32)(u16)physical+n>65536UL)
        return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    if(s->source_epoch!=epoch())return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    u8 ok=PO_NativeRowStorage_ReadPhysical(physical,to,n);
    if(s->source_epoch!=epoch())return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    return ok?1:fail(s,PO_FOREGROUND_INDEX_IO);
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
static u8 finish(PO_NativeForegroundIndex *s,const u8 *key,u16 at,PO_NativeForegroundSelection *to){
    u8 raw[28];
    if(at<s->vectors || !read(s,at,raw,1))return fail(s,s->error?s->error:PO_FOREGROUND_INDEX_FORMAT);
    u8 n=raw[0];
    if(n<4 || n>27 || !read(s,at+1,raw,n))return fail(s,s->error?s->error:PO_FOREGROUND_INDEX_FORMAT);
    PO_NativeForegroundSelection value[8];
    u8 valid=PO_NativeForegroundVector_Decode(s,key,raw,n,value);
    if(s->source_epoch!=epoch())return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    if(!valid)return 0;
    for(u8 i=0;i<8;++i)to[i]=value[i];
    return valid;
}
u8 PO_NativeForegroundVector_Find(PO_NativeForegroundIndex *s,const u8 *key,
    u16 n,PO_NativeForegroundSelection *to){
    if(!s || !to || !valid_key(key,n) || !s->rows || !s->groups)return 0;
    if(s->error && s->error!=PO_FOREGROUND_INDEX_INTERRUPTED)return 0;
    s->error=0;s->source_epoch=epoch();
    u8 hash=0xa7,raw[16];
    for(u16 i=2;i<n;++i)hash=(u8)((hash<<1)|(hash>>7))^key[i];
    if(!read(s,24+(u16)(hash&(s->buckets-1))*2,raw,2))return 0;
    u16 at=word(raw),remaining=s->groups;
    while(at){
        if(!remaining-- || at<s->entries || at>=s->vectors || s->vectors-at<5)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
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
            if(equal)return finish(s,key,vp,to);
        }
        at=next;
    }
    return 0;
}
