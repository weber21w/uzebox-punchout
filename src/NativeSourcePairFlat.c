/* DP66 pair variant using a160-byte flat index. Select INSTEAD OF
 * PunchOutNativeSourcePair.c and link NativeSourceFlatProbe.s instead of the
 * chain probe. Persistent pixels/tags and public42-byte ABI are unchanged.
 * Only the private448-byte workspace index differs. Fill still C. */
#include "PunchOutNativeSourcePair.h"
#include <stddef.h>
#include "TripletAssets.h"

#define DIRECTORY PO_T3_EXTRA
#define EMPTY 255
#define PIN 32768U
static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u8 fail(PO_NativeSourcePair *s,u8 error){s->cache.error=error;s->cache.phase=0;return 0;}
static u8 admitted(PO_NativeSourcePair *s){
    __asm__ __volatile__("":::"memory");
    if(!PO_NativeSourceCache_IsOpen() || s->cache.epoch!=PO_NativeSourceCache_Epoch() || !PO_NativeSourcePair_IsCurrent(s))
        return fail(s,PO_SOURCE_CACHE_WINDOW);
    __asm__ __volatile__("":::"memory");return 1;
}
static u8 range(u32 a,u16 n){return a<131072UL && n && a+n<=131072UL && (u32)(u16)a+n<=65536UL;}
static u8 io(PO_NativeSourcePair *s,u32 a,u8 *data,u8 n,u8 write){
    if(!range(a,n))return fail(s,PO_SOURCE_CACHE_FORMAT);
    if(!admitted(s))return 0;
    u8 ok=write?PO_NativeSourceCache_Write(a,data,n):PO_NativeSourceCache_Read(a,data,n);
    if(!admitted(s))return 0;
    if(!ok)return fail(s,PO_SOURCE_CACHE_IO);
    return 1;
}
static u8 overlap(u32 a,u16 n,u32 b,u16 m){return a<b+m && b<a+n;}
static u16 region_size(u8 index){
    if(!index)return 3168;
    if(index==1)return 288;
    return index==4?448:1520;
}
#define INLINE static inline __attribute__((always_inline))
/*288 bytes of tags +160 open-addressed slot bytes use the same448 work.
 * 255 ends an unsuccessful search;254 is an evicted-slot tombstone.
 * Exact ID comparison always ignores only the pin bit, never key bytes. */
INLINE u8 bucket(u16 id){u8 h=((u8)id^(u8)(id>>8))*73U;return h>=160?h-160:h;}
INLINE u16 tag(PO_NativeSourcePair *s,u8 slot){return word(s->cache.work+(u16)slot*2);}
INLINE void settag(PO_NativeSourcePair *s,u8 slot,u16 id){s->cache.work[(u16)slot*2]=id;s->cache.work[(u16)slot*2+1]=id>>8;}
INLINE u8 *index_table(PO_NativeSourcePair *s){return s->cache.work+288;}
INLINE u8 advance(u8 pos){return pos==159?0:pos+1;}
INLINE u8 find(PO_NativeSourcePair *s,u16 id){
    u8 pos=bucket(id),steps=160;
    do{
        u8 slot=index_table(s)[pos];
        if(slot==EMPTY)return EMPTY;
        if(slot!=254){
            if(slot>=144){fail(s,PO_SOURCE_CACHE_FORMAT);return EMPTY;}
            if((tag(s,slot)&32767)==id)return slot;
        }
        pos=advance(pos);
    }while(--steps);
    /* A saturated/cyclic table has no matching source. The bounded search
     * still reports MISS: all160 entries may legitimately be tombstones. */
    return EMPTY;
}
static u8 remove_slot(PO_NativeSourcePair *s,u8 slot){
    u16 old=tag(s,slot);if(old==65535)return 1;
    u8 pos=bucket(old&32767),steps=160;
    do{
        u8 value=index_table(s)[pos];
        if(value==slot){index_table(s)[pos]=254;return 1;}
        if(value==EMPTY || (value>=144 && value!=254))break;
        pos=advance(pos);
    }while(--steps);
    return fail(s,PO_SOURCE_CACHE_FORMAT);
}
static u8 insert_slot(PO_NativeSourcePair *s,u16 id,u8 slot){
    u8 pos=bucket(id),steps=160;
    do{
        u8 value=index_table(s)[pos];
        if(value>=254){index_table(s)[pos]=slot;return 1;}
        if(value>=144)return fail(s,PO_SOURCE_CACHE_FORMAT);
        pos=advance(pos);
    }while(--steps);
    return fail(s,PO_SOURCE_CACHE_FORMAT);
}
static u8 build_hash(u8 *work,u16 rows){
    u8 *map=work+288,*p=work;
    for(u8 i=0;i<160;++i)map[i]=EMPTY;
    for(u8 i=0;i<144;++i,p+=2){
        u16 id=word(p);
        if(id&PIN){p[0]=255;p[1]=255;continue;}
        if(id>=rows)return 0;
        u8 pos=bucket(id);
        while(map[pos]!=EMPTY)pos=advance(pos);
        map[pos]=i;
    }
    return 1;
}

u8 PO_NativeSourcePair_Front(void){extern volatile u8 po_native_source_front;return po_native_source_front;}
#ifdef __AVR__
u8 PO_NativeSourcePair_IsCurrentReference(const PO_NativeSourcePair *s){
#else
u8 PO_NativeSourcePair_IsCurrent(const PO_NativeSourcePair *s){
#endif
    return s && s->front<2 && s->back==(s->front^1) && s->front==PO_NativeSourcePair_Front();
}
static void select_back(PO_NativeSourcePair *s){
    s->front=PO_NativeSourcePair_Front();s->back=s->front^1;
    if(s->front<2){s->cache.pixels=s->pixels[s->back];s->cache.tags=s->tags[s->back];
        s->dirty=s->back?DIRECTORY+48+26:DIRECTORY+28;}
}
u8 PO_NativeSourcePair_Init(PO_NativeSourcePair *to,u8 *work,PO_NativeDirectRecords *records){
    if(!to || !work || !records || !records->rows || records->rows>=32768 || records->match>13)return 0;
    PO_NativeSourcePair s={0};s.cache.records=records;s.cache.work=work;
    s.cache.epoch=PO_NativeSourceCache_Epoch();s.front=PO_NativeSourcePair_Front();s.back=s.front^1;
    u8 raw[30],pair[28];
    if(!io(&s,PO_T3_HEADER,raw,4,0) || word(raw)!=0x4e50 || word(raw+2)!=0x3235 ||
       !io(&s,DIRECTORY,raw,30,0))return 0;
    if(word(raw)!=0x4353 || word(raw+2)!=0x3735 || raw[4]!=records->match || raw[5]!=144 ||
       raw[6]!=10 || raw[7] || word(raw+26)!=records->rows || raw[28]>1 || raw[29])return 0;
    if(!io(&s,DIRECTORY+48,pair,28,0))return 0;
    if(word(pair)!=0x5044 || word(pair+2)!=0x3636 || pair[4]!=records->match || pair[5]!=144 ||
       pair[6]!=22 || pair[7]!=1 || pair[26]>1 || pair[27] ||
       triple(pair+8)!=triple(raw+8) || triple(pair+11)!=triple(raw+11) ||
       triple(pair+20)!=DIRECTORY+28 || triple(pair+23)!=DIRECTORY+48+26)return 0;
    s.pixels[0]=triple(pair+8);s.tags[0]=triple(pair+11);
    s.pixels[1]=triple(pair+14);s.tags[1]=triple(pair+17);s.cache.zero=triple(raw+14);
    u32 at[7]={s.pixels[0],s.tags[0],s.pixels[1],s.tags[1],triple(raw+17),triple(raw+20),triple(raw+23)};
    if(s.cache.zero!=DIRECTORY+288 || at[4]<65536UL || at[5]<65536UL)return 0;
    for(u8 i=0;i<7;++i){
        u16 n=i<4?(i&1?288:3168):i<6?1520:448;
        if(!range(at[i],n) || overlap(at[i],n,PO_T3_EXTRA,512) || overlap(at[i],n,PO_T3_HEADER,512) ||
           overlap(at[i],n,PO_T3_CROWD_CACHE,5632))return 0;
        for(u8 j=0;j<i;++j){u16 m=j<4?(j&1?288:3168):j<6?1520:448;
            if(overlap(at[i],n,at[j],m))return 0;}
    }
    if(!io(&s,DIRECTORY+32,raw,11,0) || word(raw)!=0x4746 || word(raw+2)!=0x3436 || raw[4]!=records->match || raw[5]!=1)return 0;
    u32 index=triple(raw+6);u16 bytes=word(raw+9);if(!range(index,bytes))return 0;
    for(u8 i=0;i<7;++i){u16 n=i<4?(i&1?288:3168):i<6?1520:448;if(overlap(at[i],n,index,bytes))return 0;}
    if(!io(&s,DIRECTORY+437,raw,15,0) || word(raw)!=0x5450 || word(raw+2)!=0x3235 ||
       raw[6]!=1 || raw[7]!=records->match || word(raw+8) || word(raw+4)!=word(raw+13))return 0;
    index=triple(raw+10);bytes=word(raw+4);if(!range(index,bytes))return 0;
    for(u8 i=0;i<7;++i){u16 n=i<4?(i&1?288:3168):i<6?1520:448;if(overlap(at[i],n,index,bytes))return 0;}
    if(!io(&s,DIRECTORY+398,raw,9,0) || word(raw)!=0x524e || word(raw+2)!=0x3235 ||
       word(raw+4)!=704 || !raw[6] || raw[6]>6)return 0;
    u8 segments=raw[6];u16 remaining=word(raw+7);
    for(u8 part=0;part<segments;++part){
        if(!io(&s,DIRECTORY+407+(u16)part*5,raw,5,0))return 0;
        index=triple(raw);bytes=word(raw+3);
        if(!range(index,bytes) || bytes>remaining)return 0;remaining-=bytes;
        for(u8 i=0;i<7;++i){u16 n=i<4?(i&1?288:3168):i<6?1520:448;if(overlap(at[i],n,index,bytes))return 0;}
    }
    if(remaining)return 0;
    select_back(&s);if(!admitted(&s))return 0;*to=s;return 1;
}
#ifdef __AVR__
_Static_assert(sizeof(PO_NativeSourcePair)==42,"pair state ABI");
_Static_assert(offsetof(PO_NativeSourcePair,cache)==0 && sizeof(PO_NativeSourceCache)==20,"pair probe prefix ABI");
_Static_assert(offsetof(PO_NativeSourcePair,front)==40 && offsetof(PO_NativeSourcePair,back)==41,"pair owner ABI");
#endif

u8 PO_NativeSourcePair_Begin(PO_NativeSourcePair *s){
    if(!s || !s->cache.work || !s->cache.records)return 0;
    s->cache.phase=0;s->cache.error=0;s->cache.epoch=PO_NativeSourceCache_Epoch();s->cache.hand=0;select_back(s);
    u8 dirty;
    if(!io(s,s->dirty,&dirty,1,0))return 0;
    if(dirty>1)return fail(s,PO_SOURCE_CACHE_FORMAT);
    if(dirty){for(u16 at=0;at<288;++at)s->cache.work[at]=255;}
    else{
        for(u16 at=0;at<288;){
            u8 n=288-at>128?128:288-at;
            if(!io(s,s->cache.tags+at,s->cache.work+at,n,0))return 0;
            at+=n;
        }
    }
    if(!build_hash(s->cache.work,s->cache.records->rows))return fail(s,PO_SOURCE_CACHE_FORMAT);
    if(!admitted(s))return 0;
    s->cache.phase=dirty?5:1;return 1;
}
#ifdef __AVR__
extern u8 PO_NativeSourceCache_ProbeAsm(PO_NativeSourceCache*,u32,u32*);
u8 PO_NativeSourcePair_Probe(PO_NativeSourcePair *s,u32 id,u32 *address){
    if(!s || s->cache.error)return 0;
    if(!admitted(s))return 0;
    u32 value;u8 result=PO_NativeSourceCache_ProbeAsm(&s->cache,id,address?&value:0);
    if(!admitted(s))return 0;
    if(address && result==PO_SOURCE_CACHE_HIT)*address=value;
    return result;
}
#else
u8 PO_NativeSourcePair_Probe(PO_NativeSourcePair *s,u32 id,u32 *address){
    if(!s || s->cache.error)return 0;
    if(s->cache.phase!=1 && s->cache.phase!=5)return fail(s,PO_SOURCE_CACHE_PHASE);
    if(id>=s->cache.records->rows)return fail(s,PO_SOURCE_CACHE_FORMAT);
    if(!admitted(s))return 0;
    u8 slot=find(s,id);if(s->cache.error)return 0;
    if(slot!=EMPTY)settag(s,slot,(u16)id|PIN);
    if(!admitted(s))return 0;
    if(slot==EMPTY)return PO_SOURCE_CACHE_MISS;
    if(address)*address=s->cache.pixels+(u16)slot*22;
    return PO_SOURCE_CACHE_HIT;
}
#endif
u8 PO_NativeSourcePair_Protect(PO_NativeSourcePair *s,u32 id){return PO_NativeSourcePair_Probe(s,id,0)!=0;}
u8 PO_NativeSourcePair_Seal(PO_NativeSourcePair *s){
    if(!s || s->cache.error)return 0;
    if(s->cache.phase!=1 && s->cache.phase!=5)return fail(s,PO_SOURCE_CACHE_PHASE);
    if(!admitted(s))return 0;s->cache.phase=s->cache.phase==5?3:2;return 1;
}
static __attribute__((noinline)) u8 fill(PO_NativeSourcePair *s,u16 id){
        u8 tried=0,slot=s->cache.hand;
        while((tag(s,slot)&PIN) && tag(s,slot)!=65535){
            if(++tried==144)return fail(s,PO_SOURCE_CACHE_FULL);
            if(++slot==144)slot=0;
        }
        u8 data[22];PO_NativeDirectSpan source;
        if(!PO_NativeDirectRecords_Describe(s->cache.records,id,&source)){
            return fail(s,admitted(s)?PO_SOURCE_CACHE_IO:PO_SOURCE_CACHE_WINDOW);
        }
        if(!admitted(s))return 0;
        for(u8 i=0;i<22;++i)data[i]=0;
        if(source.length && !io(s,source.address,data+source.prefix,source.length,0))return 0;
        // One dirty byte invalidates the persisted directory before the
        // first pixel mutation. Ready commits all tags before clearing it.
        if(s->cache.phase==2){u8 dirty=1;if(!io(s,s->dirty,&dirty,1,1))return 0;s->cache.phase=3;}
        if(!io(s,s->cache.pixels+(u16)slot*22,data,22,1))return 0;
        if(!remove_slot(s,slot))return 0;
        if(!insert_slot(s,id,slot))return 0;
        s->cache.hand=slot+1;if(s->cache.hand==144)s->cache.hand=0;
        settag(s,slot,id);
        return slot+1;
}
u8 PO_NativeSourcePair_Get(PO_NativeSourcePair *s,u32 id,u32 *address){
    if(!s || !address || s->cache.error)return 0;
    if(s->cache.phase!=2 && s->cache.phase!=3)return fail(s,PO_SOURCE_CACHE_PHASE);
    if(id>=s->cache.records->rows)return fail(s,PO_SOURCE_CACHE_FORMAT);
    if(!admitted(s))return 0;
    u8 slot=find(s,id);if(s->cache.error)return 0;
    if(slot==EMPTY){u8 result=fill(s,id);if(!result)return 0;slot=result-1;}
    settag(s,slot,(u16)id|PIN);
    if(!admitted(s))return 0;
    *address=s->cache.pixels+(u16)slot*22;return 1;
}
u8 PO_NativeSourcePair_Ready(PO_NativeSourcePair *s){
    if(!s || s->cache.error)return 0;
    if(s->cache.phase!=2 && s->cache.phase!=3 && s->cache.phase!=4)return fail(s,PO_SOURCE_CACHE_PHASE);
    if(!admitted(s))return 0;
    if(s->cache.phase==3){
        for(u8 slot=0;slot<144;++slot){u16 id=tag(s,slot);if(id!=65535)settag(s,slot,id&32767);}
        for(u16 at=0;at<288;){
            u8 n=288-at>128?128:288-at;
            if(!io(s,s->cache.tags+at,s->cache.work+at,n,1))return 0;
            at+=n;
        }
        u8 dirty=0;if(!io(s,s->dirty,&dirty,1,1))return 0;
    }
    s->cache.phase=4;return 1;
}
