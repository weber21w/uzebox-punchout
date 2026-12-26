/* Select instead of NativeSourcePairGetSupport.c/Original Pair.c, together
 * with NativeSourcePairGet.s. Only match-time Init accepts the existing
 * PT52 one..five overlapping21-byte segment format. Get/fill/ownership stay
 * unchanged. Original Init is retained as an optional one-segment oracle.
 */
#include "PunchOutNativeSourcePair.h"
#define PO_NativeSourcePair_Init PO_NativeSourcePair_InitReference
#define PO_NativeSourcePair_Get PO_NativeSourcePair_GetReference
#include "PunchOutNativeSourcePair.c"
#undef PO_NativeSourcePair_Get
#undef PO_NativeSourcePair_Init

u8 __attribute__((noinline)) PO_NativeSourcePair_FillSlot(PO_NativeSourcePair *s,u16 id){return fill(s,id);}

static u8 packet_regions(PO_NativeSourcePair *s,const u32 *at){
    u8 raw[14];
    if(!io(s,DIRECTORY+437,raw,8,0) || word(raw)!=0x5450 || word(raw+2)!=0x3235 ||
       !raw[6] || raw[6]>5 || raw[7]!=s->cache.records->match)return 0;
    u16 size=word(raw+4),end=0;u8 segments=raw[6];
    if(size!=s->cache.records->size || segments!=s->cache.records->segments)return 0;
    for(u8 part=0;part<segments;++part){
        if(!io(s,DIRECTORY+445+(u16)part*7,raw,7,0))return 0;
        u16 begin=word(raw),bytes=word(raw+5);u32 index=triple(raw+2);
        if((part?(end<21 || begin!=end-21):begin!=0) || begin>=size ||
           !range(index,bytes) || bytes>size-begin || (segments>1 && bytes<22) ||
           overlap(index,bytes,PO_T3_EXTRA,512) || overlap(index,bytes,PO_T3_HEADER,512) ||
           overlap(index,bytes,PO_T3_CROWD_CACHE,5632))return 0;
        for(u8 i=0;i<7;++i){u16 n=i<4?(i&1?288:3168):i<6?1520:448;
            if(overlap(at[i],n,index,bytes))return 0;}
        for(u8 prior=0;prior<part;++prior){
            if(!io(s,DIRECTORY+445+(u16)prior*7,raw+7,7,0))return 0;
            if(overlap(index,bytes,triple(raw+9),word(raw+12)))return 0;
        }
        end=begin+bytes;
    }
    return end==size;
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
    if(!packet_regions(&s,at))return 0;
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
