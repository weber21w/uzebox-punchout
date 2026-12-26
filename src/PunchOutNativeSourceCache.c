#include "PunchOutNativeSourceCache.h"
#include "TripletAssets.h"

#define DIRECTORY PO_T3_EXTRA
#define EMPTY 255
#define PIN 32768U
static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u8 fail(PO_NativeSourceCache *s,u8 error){s->error=error;s->phase=0;return 0;}
static u8 admitted(PO_NativeSourceCache *s){
    __asm__ __volatile__("":::"memory");
    if(!PO_NativeSourceCache_IsOpen() || s->epoch!=PO_NativeSourceCache_Epoch())
        return fail(s,PO_SOURCE_CACHE_WINDOW);
    __asm__ __volatile__("":::"memory");return 1;
}
static u8 range(u32 a,u16 n){return a<131072UL && n && a+n<=131072UL && (u32)(u16)a+n<=65536UL;}
static u8 io(PO_NativeSourceCache *s,u32 a,u8 *data,u8 n,u8 write){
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
INLINE u8 bucket(u16 id){u8 lo=id,hi=id>>8;return (lo^(lo>>4)^hi^(hi>>4))&15;}
INLINE u16 tag(PO_NativeSourceCache *s,u8 slot){return word(s->work+(u16)slot*2);}
INLINE void settag(PO_NativeSourceCache *s,u8 slot,u16 id){s->work[(u16)slot*2]=id;s->work[(u16)slot*2+1]=id>>8;}
INLINE u8 *heads(PO_NativeSourceCache *s){return s->work+288;}
INLINE u8 *links(PO_NativeSourceCache *s){return s->work+304;}
INLINE u8 find(PO_NativeSourceCache *s,u16 id){
    u8 slot=heads(s)[bucket(id)],steps=0;
    while(slot!=EMPTY){
        if(slot>=144 || ++steps>144){fail(s,PO_SOURCE_CACHE_FORMAT);return EMPTY;}
        u8 *p=s->work+(u16)slot*2;
        if(p[0]==(u8)id && (p[1]&127)==(u8)(id>>8))return slot;
        slot=links(s)[slot];
    }
    return EMPTY;
}
static u8 remove_slot(PO_NativeSourceCache *s,u8 slot){
    u16 old=tag(s,slot);
    if(old==65535)return 1;
    u8 *at=heads(s)+bucket(old&32767),steps=0;
    while(*at!=slot){
        if(*at==EMPTY || *at>=144 || ++steps>144)return fail(s,PO_SOURCE_CACHE_FORMAT);
        at=links(s)+*at;
    }
    *at=links(s)[slot];return 1;
}
static u8 build_hash(u8 *work,u16 rows){
    u8 *head=work+288,*next=work+304,*p=work;
    for(u8 i=0;i<16;++i)head[i]=EMPTY;
    for(u8 i=0;i<144;++i,p+=2){
        u16 id=word(p);next[i]=EMPTY;
        if(id&PIN){p[0]=255;p[1]=255;continue;}
        if(id>=rows)return 0;
        u8 h=bucket(id);next[i]=head[h];head[h]=i;
    }
    return 1;
}

u8 PO_NativeSourceCache_Init(PO_NativeSourceCache *to,u8 *work,PO_NativeDirectRecords *records){
    if(!to || !work || !records || !records->rows || records->rows>=32768 || records->match>13)return 0;
    PO_NativeSourceCache s={records,work,0,0,0,PO_NativeSourceCache_Epoch(),0,0,0};u8 raw[30];
    if(!io(&s,PO_T3_HEADER,raw,4,0) || word(raw)!=0x4e50 || word(raw+2)!=0x3235 ||
       !io(&s,DIRECTORY,raw,30,0))return 0;
    if(word(raw)!=0x4353 || word(raw+2)!=0x3735 || raw[4]!=records->match || raw[5]!=144 ||
       raw[6]!=10 || raw[7] || word(raw+26)!=records->rows || raw[28]>1 || raw[29])return 0;
    s.pixels=triple(raw+8);s.tags=triple(raw+11);s.zero=triple(raw+14);
    u32 front=triple(raw+17),back=triple(raw+20),pose=triple(raw+23);
    u32 addresses[5]={s.pixels,s.tags,front,back,pose};
    if(s.zero!=DIRECTORY+288 || front<65536UL || back<65536UL)return 0;
    for(u8 i=0;i<5;++i){
        u16 n=region_size(i);
        if(!range(addresses[i],n) || overlap(addresses[i],n,PO_T3_EXTRA,512) ||
           overlap(addresses[i],n,PO_T3_HEADER,512) || overlap(addresses[i],n,PO_T3_CROWD_CACHE,5632))return 0;
        for(u8 j=0;j<i;++j)if(overlap(addresses[i],n,addresses[j],region_size(j)))return 0;
    }
    if(!admitted(&s))return 0;
    *to=s;return 1;
}

u8 PO_NativeSourceCache_Begin(PO_NativeSourceCache *s){
    if(!s || !s->work || !s->records)return 0;
    s->phase=0;s->error=0;s->epoch=PO_NativeSourceCache_Epoch();s->hand=0;
    u8 dirty;
    if(!io(s,DIRECTORY+28,&dirty,1,0))return 0;
    if(dirty>1)return fail(s,PO_SOURCE_CACHE_FORMAT);
    if(dirty){for(u16 at=0;at<288;++at)s->work[at]=255;}
    else{
        for(u16 at=0;at<288;){
            u8 n=288-at>128?128:288-at;
            if(!io(s,s->tags+at,s->work+at,n,0))return 0;
            at+=n;
        }
    }
    if(!build_hash(s->work,s->records->rows))return fail(s,PO_SOURCE_CACHE_FORMAT);
    if(!admitted(s))return 0;
    s->phase=dirty?5:1;return 1;
}
u8 PO_NativeSourceCache_Probe(PO_NativeSourceCache *s,u32 id,u32 *address){
    if(!s || s->error)return 0;
    if(s->phase!=1 && s->phase!=5)return fail(s,PO_SOURCE_CACHE_PHASE);
    if(id>=s->records->rows)return fail(s,PO_SOURCE_CACHE_FORMAT);
    if(!admitted(s))return 0;
    u8 slot=find(s,id);if(s->error)return 0;
    if(slot!=EMPTY)settag(s,slot,(u16)id|PIN);
    if(!admitted(s))return 0;
    if(slot==EMPTY)return PO_SOURCE_CACHE_MISS;
    if(address)*address=s->pixels+(u16)slot*22;
    return PO_SOURCE_CACHE_HIT;
}
u8 PO_NativeSourceCache_Protect(PO_NativeSourceCache *s,u32 id){return PO_NativeSourceCache_Probe(s,id,0)!=0;}
u8 PO_NativeSourceCache_Seal(PO_NativeSourceCache *s){
    if(!s || s->error)return 0;
    if(s->phase!=1 && s->phase!=5)return fail(s,PO_SOURCE_CACHE_PHASE);
    if(!admitted(s))return 0;s->phase=s->phase==5?3:2;return 1;
}
static __attribute__((noinline)) u8 fill(PO_NativeSourceCache *s,u16 id){
        u8 tried=0,slot=s->hand;
        while((tag(s,slot)&PIN) && tag(s,slot)!=65535){
            if(++tried==144)return fail(s,PO_SOURCE_CACHE_FULL);
            if(++slot==144)slot=0;
        }
        u8 data[22];PO_NativeDirectSpan source;
        if(!PO_NativeDirectRecords_Describe(s->records,id,&source)){
            return fail(s,admitted(s)?PO_SOURCE_CACHE_IO:PO_SOURCE_CACHE_WINDOW);
        }
        if(!admitted(s))return 0;
        for(u8 i=0;i<22;++i)data[i]=0;
        if(source.length && !io(s,source.address,data+source.prefix,source.length,0))return 0;
        // One dirty byte invalidates the persisted directory before the
        // first pixel mutation. Ready commits all tags before clearing it.
        if(s->phase==2){u8 dirty=1;if(!io(s,DIRECTORY+28,&dirty,1,1))return 0;s->phase=3;}
        if(!io(s,s->pixels+(u16)slot*22,data,22,1))return 0;
        if(!remove_slot(s,slot))return 0;
        u8 h=bucket(id);links(s)[slot]=heads(s)[h];heads(s)[h]=slot;
        s->hand=slot+1;if(s->hand==144)s->hand=0;
        settag(s,slot,id);
        return slot+1;
}
u8 PO_NativeSourceCache_Get(PO_NativeSourceCache *s,u32 id,u32 *address){
    if(!s || !address || s->error)return 0;
    if(s->phase!=2 && s->phase!=3)return fail(s,PO_SOURCE_CACHE_PHASE);
    if(id>=s->records->rows)return fail(s,PO_SOURCE_CACHE_FORMAT);
    if(!admitted(s))return 0;
    u8 slot=find(s,id);if(s->error)return 0;
    if(slot==EMPTY){u8 result=fill(s,id);if(!result)return 0;slot=result-1;}
    settag(s,slot,(u16)id|PIN);
    if(!admitted(s))return 0;
    *address=s->pixels+(u16)slot*22;return 1;
}
u8 PO_NativeSourceCache_Ready(PO_NativeSourceCache *s){
    if(!s || s->error)return 0;
    if(s->phase!=2 && s->phase!=3 && s->phase!=4)return fail(s,PO_SOURCE_CACHE_PHASE);
    if(!admitted(s))return 0;
    if(s->phase==3){
        for(u8 slot=0;slot<144;++slot){u16 id=tag(s,slot);if(id!=65535)settag(s,slot,id&32767);}
        for(u16 at=0;at<288;){
            u8 n=288-at>128?128:288-at;
            if(!io(s,s->tags+at,s->work+at,n,1))return 0;
            at+=n;
        }
        u8 dirty=0;if(!io(s,DIRECTORY+28,&dirty,1,1))return 0;
    }
    s->phase=4;return 1;
}
