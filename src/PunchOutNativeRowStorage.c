#include "PunchOutNativeRowStorage.h"
#include "TripletCrowdCache.h"

#define DIRECTORY (PO_T3_EXTRA+398UL)
#define RETRIES 3

static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
/* Immediate comparisons avoid AVR string literals occupying static SRAM. */
static u8 magic(const u8 *p,u16 prefix,u8 direct){return word(p)==prefix && word(p+2)==(direct?0x3235:0x3534);}
static u8 epoch(void){
    /* LTO can see that the provider only reads a volatile byte. Explicit
     * memory barriers also order accesses to IRQ-owned, nonvolatile scratch. */
    __asm__ __volatile__("":::"memory");
    u8 value=PO_NativeRowStorage_Epoch();
    __asm__ __volatile__("":::"memory");
    return value;
}
static u8 format(PO_NativeRowStorage *s){s->error=PO_ROW_STORAGE_FORMAT;return 0;}

static u8 physical(PO_NativeRowStorage *s,u32 at,u8 *to,u8 bytes){
    if(!bytes || at>=131072UL || at+bytes>131072UL ||
       (u32)(u16)at+bytes>65536UL)return format(s);
    if(s->cache_epoch!=epoch()){
        s->error=PO_ROW_STORAGE_INTERRUPTED;return 0;
    }
    u8 ok=PO_NativeRowStorage_ReadPhysical(at,to,bytes);
    if(s->cache_epoch!=epoch()){
        s->error=PO_ROW_STORAGE_INTERRUPTED;return 0;
    }
    if(!ok){s->error=PO_ROW_STORAGE_IO;return 0;}
    return 1;
}

static u8 segment(PO_NativeRowStorage *s,u8 index,u8 *raw){
    if(index>=s->segments)return format(s);
    return physical(s,DIRECTORY+9+(u16)index*5,raw,5);
}

static u8 stream(PO_NativeRowStorage *s,u16 offset,u8 *to,u8 bytes){
    if(offset>=s->physical_size || bytes>s->physical_size-offset)return format(s);
    while(bytes){
        if(offset<s->segment_begin || offset>=s->segment_end){
            u16 begin=0;u8 found=0,raw[5];
            for(u8 index=0;index<s->segments;++index){
                if(!segment(s,index,raw))return 0;
                u16 n=word(raw+3);
                if(!n || n>s->physical_size-begin)return format(s);
                if(offset-begin<n){
                    s->segment_begin=begin;s->segment_end=begin+n;
                    s->segment_address=triple(raw);found=1;break;
                }
                begin+=n;
            }
            if(!found)return format(s);
        }
        u16 available=s->segment_end-offset;
        u8 n=available<bytes?available:bytes;
        if(!physical(s,s->segment_address+(offset-s->segment_begin),to,n))return 0;
        offset+=n;to+=n;bytes-=n;
    }
    return 1;
}

static u8 initialize(PO_NativeRowStorage *s,u8 direct){
    u8 raw[20];
    if(!physical(s,PO_T3_HEADER,raw,4))return 0;
    if(!magic(raw,0x4e50,direct))return format(s);
    if(!physical(s,DIRECTORY,raw,9))return 0;
    if(!magic(raw,0x524e,direct) || word(raw+4)!=704 || PO_T3_CROWD_SLOT_BYTES!=704)return format(s);
    s->segments=raw[6];s->physical_size=word(raw+7);
    if(!s->segments || s->segments>(direct?6:21) || s->physical_size<23 || s->physical_size>=32768)return format(s);
    u16 begin=0;
    for(u8 index=0;index<s->segments;++index){
        if(!segment(s,index,raw))return 0;
        u32 address=triple(raw);u16 size=word(raw+3);
        if(!size || size>s->physical_size-begin || address>=131072UL ||
           address+size>131072UL || (u32)(u16)address+size>65536UL)return format(s);
        if(address<DIRECTORY+9+(u16)s->segments*5 && address+size>DIRECTORY)return format(s);
        if(direct && ((address<PO_T3_EXTRA+512UL && address+size>PO_T3_EXTRA) ||
           (address<PO_T3_HEADER+512UL && address+size>PO_T3_HEADER)))return format(s);
        if(address<PO_T3_CROWD_CACHE+5632UL && address+size>PO_T3_CROWD_CACHE)return format(s);
        for(u8 prior=0;prior<index;++prior){
            if(!segment(s,prior,raw+5))return 0;
            u32 other=triple(raw+5);u16 n=word(raw+8);
            if(address<other+n && other<address+size)return format(s);
        }
        begin+=size;
    }
    if(begin!=s->physical_size)return format(s);
    if(!stream(s,0,raw,20))return 0;
    if(!magic(raw,0x524e,direct) || raw[4]>13 || raw[5] || word(raw+10) || word(raw+12)!=20 || raw[19]!=1)return format(s);
    s->match=raw[4];s->classes=word(raw+6);s->logical_size=word(raw+8);
    s->dictionary=word(raw+14);s->blank=word(raw+16);s->keys=raw[18];
    if(!s->classes || s->classes>512 || s->dictionary!=3*(s->classes+1) ||
       s->logical_size<s->dictionary+2*((u16)s->keys+1) || s->logical_size>=32768 ||
       s->physical_size!=s->logical_size+20 || !s->blank || s->blank>=32768)return format(s);
    return 1;
}

static u8 init(PO_NativeRowStorage *to,u8 *cache,u8 direct){
    if(!to || !cache)return 0;
    for(u8 attempt=0;attempt<RETRIES;++attempt){
        PO_NativeRowStorage s={0};s.cache=cache;s.cache_epoch=epoch();
        u8 ok=initialize(&s,direct);
        if(s.cache_epoch!=epoch())continue;
        if(!ok)return 0;
        *to=s;return 1;
    }
    return 0;
}
u8 PO_NativeRowStorage_Init(PO_NativeRowStorage *to,u8 *cache){return init(to,cache,0);}
u8 PO_NativeDirectMetadata_Init(PO_NativeRowStorage *to,u8 *cache){return init(to,cache,1);}

u8 PO_NativeRowStorage_Read(PO_NativeRowStorage *s,u16 at,u8 *to){
    if(!s || !to || !s->cache)return 0;
    if(s->error && s->error!=PO_ROW_STORAGE_INTERRUPTED)return 0;
    if(at>=s->logical_size)return format(s);
    u16 base=at&0xfff0;
    for(u8 attempt=0;attempt<RETRIES;++attempt){
        u8 started=epoch();s->error=0;
        if(!s->cache_valid || s->cache_epoch!=started || s->cache_base!=base){
            s->cache_valid=0;s->cache_epoch=started;
            u16 remaining=s->logical_size-base;u8 count=remaining<16?remaining:16;
            u8 ok=stream(s,20+base,s->cache,count);
            if(started!=epoch())continue;
            if(!ok)return 0;
            s->cache_valid=1;s->cache_base=base;
        }
        u8 value=s->cache[at&15];
        if(started!=epoch()){s->cache_valid=0;continue;}
        *to=value;return 1;
    }
    s->cache_valid=0;s->error=PO_ROW_STORAGE_INTERRUPTED;return 0;
}
