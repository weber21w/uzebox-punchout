#include "PunchOutNativePackedRecords.h"
#include "PunchOutNativePacket.h"
#include "PunchOutNativeRowStorage.h"
#include "TripletAssets.h"

#define DIRECTORY (PO_T3_EXTRA+437UL)
static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u8 epoch(void){
    __asm__ __volatile__("":::"memory");
    u8 value=PO_NativeRowStorage_Epoch();
    __asm__ __volatile__("":::"memory");
    return value;
}
static u8 format(PO_NativePackedRecords *s){s->error=PO_PACKED_RECORD_FORMAT;return 0;}
static u8 physical(PO_NativePackedRecords *s,u32 at,u8 *to,u8 n){
    if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)return format(s);
    if(s->cache_epoch!=epoch()){s->error=PO_PACKED_RECORD_INTERRUPTED;return 0;}
    u8 ok=PO_NativeRowStorage_ReadPhysical(at,to,n);
    if(s->cache_epoch!=epoch()){s->error=PO_PACKED_RECORD_INTERRUPTED;return 0;}
    if(!ok){s->error=PO_PACKED_RECORD_IO;return 0;}
    return 1;
}
static u8 part(PO_NativePackedRecords *s,u8 index,u8 *raw){
    if(index>=s->segments)return format(s);
    return physical(s,DIRECTORY+8+(u16)index*7,raw,7);
}
static u8 span(PO_NativePackedRecords *s,u16 at,u8 *to,u8 count){
    if(at>=s->size || count>s->size-at)return format(s);
    while(count){
        if(at<s->segment_begin || at>=s->segment_end){
            u8 raw[7],found=0;
            for(u8 index=0;index<s->segments;++index){
                if(!part(s,index,raw))return 0;
                u16 begin=word(raw),size=word(raw+5);
                if(at>=begin && at-begin<size){
                    s->segment_begin=begin;s->segment_end=begin+size;
                    s->segment_address=triple(raw+2);found=1;break;
                }
            }
            if(!found)return format(s);
        }
        u16 available=s->segment_end-at;
        u8 n=available<count?available:count;
        if(!physical(s,s->segment_address+(at-s->segment_begin),to,n))return 0;
        at+=n;to+=n;count-=n;
    }
    return 1;
}
static u8 byte(PO_NativePackedRecords *s,u16 at,u8 *to){
    if(at>=s->size)return format(s);
    for(u8 attempt=0;attempt<3;++attempt){
        u8 started=epoch();s->error=0;
        u16 base=at&0xfff0;
        if(!s->cache_valid || s->cache_epoch!=started || s->cache_base!=base){
            s->cache_valid=0;s->cache_epoch=started;
            u16 left=s->size-base;u8 n=left<16?left:16;
            u8 ok=span(s,base,s->cache,n);
            if(started!=epoch())continue;
            if(!ok)return 0;
            s->cache_base=base;s->cache_valid=1;
        }
        u8 value=s->cache[at&15];
        if(started!=epoch()){s->cache_valid=0;continue;}
        *to=value;return 1;
    }
    s->cache_valid=0;s->error=PO_PACKED_RECORD_INTERRUPTED;return 0;
}
static u8 bytes(PO_NativePackedRecords *s,u16 at,u8 *to,u8 n){
    if(at>=s->size || n>s->size-at)return format(s);
    while(n--){if(!byte(s,at++,to++))return 0;}
    return 1;
}
static u8 packet_read(void *context,u16 at,u8 *to,u8 n){
    PO_NativePackedRecords *s=context;
    if(at>=s->size-s->packet || n>s->size-s->packet-at)return format(s);
    return bytes(s,s->packet+at,to,n);
}
static u8 initialize(PO_NativePackedRecords *s,u8 match){
    u8 raw[20];
    if(!physical(s,PO_T3_HEADER,raw,4))return 0;
    if(word(raw)!=0x4E50 || word(raw+2)!=0x3235)return format(s);
    if(!physical(s,DIRECTORY,raw,8))return 0;
    if(word(raw)!=0x5350 || word(raw+2)!=0x3235 || raw[7]!=match)return format(s);
    s->size=word(raw+4);s->segments=raw[6];s->match=match;
    if(s->size<36 || !s->segments || s->segments>5)return format(s);
    u16 end=0;
    for(u8 index=0;index<s->segments;++index){
        if(!part(s,index,raw))return 0;
        u16 begin=word(raw),n=word(raw+5);u32 at=triple(raw+2);
        if((index?end<21 || begin!=end-21:begin!=0) || n<22 || begin>=s->size ||
           n>s->size-begin || at>=131072UL || at+n>131072UL ||
           (u32)(u16)at+n>65536UL)return format(s);
        if((at<PO_T3_EXTRA+512UL && at+n>PO_T3_EXTRA) ||
           (at<PO_T3_HEADER+512UL && at+n>PO_T3_HEADER) ||
           (at<PO_T3_CROWD_CACHE+5632UL && at+n>PO_T3_CROWD_CACHE))return format(s);
        for(u8 prior=0;prior<index;++prior){
            if(!part(s,prior,raw+7))return 0;
            u32 other=triple(raw+9);u16 size=word(raw+12);
            if(at<other+size && other<at+n)return format(s);
        }
        end=begin+n;
    }
    if(end!=s->size)return format(s);
    if(!span(s,0,raw,20))return 0;
    s->rows=word(raw+6);s->delta=word(raw+10);s->packet=word(raw+12);s->blocks=word(raw+16);
    if(word(raw)!=0x5052 || word(raw+2)!=0x3235 || raw[4]!=match || raw[5]!=5 ||
       !s->rows || s->rows>(65535U-12)/3 || word(raw+8)!=20 ||
       s->blocks!=(s->rows+31)/32 || s->delta!=20+s->blocks*5 ||
       s->packet<s->delta || s->packet>s->size-15 || word(raw+14)!=s->size || word(raw+18))return format(s);
    u32 previous=0;u16 offset=0;
    for(u16 index=0;index<s->blocks;++index){
        if(!span(s,20+index*5,raw,5))return 0;
        u32 key=triple(raw);u16 next=word(raw+3);
        if(key>=131072UL || (index && key<=previous) || next>s->packet-s->delta ||
           (index?next<offset:next!=0))return format(s);
        if(index && next-offset<31)return format(s);
        previous=key;offset=next;
    }
    if(s->packet-s->delta-offset<(s->rows-1)%32)return format(s);
    if(!span(s,s->packet,raw,12))return 0;
    if(word(raw)!=0x5254 || word(raw+2)!=0x3734 || word(raw+4)!=s->rows ||
       word(raw+6)!=12 || word(raw+8)!=12+s->rows*3 ||
       word(raw+8)>s->size-s->packet || word(raw+10)!=s->size-s->packet)return format(s);
    return 1;
}
u8 PO_NativePackedRecords_Init(PO_NativePackedRecords *to,u8 *cache,u8 match){
    if(!to || !cache || match>13)return 0;
    for(u8 attempt=0;attempt<3;++attempt){
        PO_NativePackedRecords s={0};s.cache=cache;s.cache_epoch=epoch();
        u8 ok=initialize(&s,match);
        if(s.cache_epoch!=epoch())continue;
        if(!ok)return 0;
        *to=s;return 1;
    }
    return 0;
}
static u8 ready(PO_NativePackedRecords *s){
    if(!s || !s->cache || !s->rows)return 0;
    if(s->error && s->error!=PO_PACKED_RECORD_INTERRUPTED)return 0;
    if(s->cache_epoch!=epoch() || s->error){s->cache_valid=0;s->cache_epoch=epoch();}
    s->error=0;return 1;
}
static u8 find(PO_NativePackedRecords *s,u32 key,u16 *to){
    if(key>=131072UL)return 0;
    u16 lo=0,hi=s->blocks;u8 raw[5];
    while(lo<hi){
        u16 mid=lo+(hi-lo)/2;
        if(!bytes(s,20+mid*5,raw,5))return 0;
        if(triple(raw)<=key)lo=mid+1;else hi=mid;
    }
    if(!lo)return 0;
    u16 block=lo-1,id=block*32;
    if(!bytes(s,20+block*5,raw,5))return 0;
    u32 value=triple(raw),limit=131072UL;
    u16 at=s->delta+word(raw+3),end=s->packet;
    if(lo<s->blocks){
        if(!bytes(s,20+lo*5,raw,5))return 0;
        limit=triple(raw);end=s->delta+word(raw+3);
    }
    if(at>end || end>s->packet || value>=limit)return format(s);
    if(value==key){*to=id;return 1;}
    u16 left=s->rows-id;u8 count=left<32?left:32;
    for(u8 index=1;index<count;++index){
        u32 delta=0;u8 complete=0;
        for(u8 n=0;n<3;++n){
            u8 part;
            if(at>=end || !byte(s,at++,&part))return s->error?0:format(s);
            if(n==2 && (part&248))return format(s);
            delta|=(u32)(part&127)<<(n*7);
            if(!(part&128)){
                if(n && !part)return format(s);
                complete=1;break;
            }
        }
        if(!complete || !delta || delta>=limit-value)return format(s);
        value+=delta;
        if(value==key){*to=id+index;return 1;}
        if(value>key)return 0;
    }
    return 0;
}
u8 PO_NativePackedRecords_Decode(PO_NativePackedRecords *s,u32 key,u8 *to){
    if(!to || !ready(s))return 0;
    u16 id;if(!find(s,key,&id))return 0;
    PO_NativePacket packet={s,packet_read,s->rows,12+s->rows*3,s->size-s->packet};
    u8 ok=PO_NativePacket_Decode(&packet,id,to);
    if(!ok && !s->error)s->error=PO_PACKED_RECORD_FORMAT;
    return ok;
}
static u8 describe(PO_NativePackedRecords *s,u32 key,PO_NativePackedSpan *to){
    u16 id;u8 raw[7];
    if(!find(s,key,&id) || !packet_read(s,12+id*3,raw,3))return 0;
    u16 offset=word(raw);u8 code=raw[2],prefix=22,length=0;
    if(code>253)return format(s);
    if(code!=253){
        u8 n=22;prefix=0;
        while(code>=n){code-=n;--n;++prefix;}
        length=code+1;
    }else if(offset)return format(s);
    u16 pool=s->packet+12+s->rows*3;
    if(offset>s->size-pool || length>s->size-pool-offset)return format(s);
    PO_NativePackedSpan value={0,prefix,length};
    if(length){
        u16 at=pool+offset;u8 found=0;
        for(u8 index=0;index<s->segments;++index){
            if(!part(s,index,raw))return 0;
            u16 begin=word(raw),size=word(raw+5);
            if(at>=begin && at-begin<size && length<=size-(at-begin)){
                value.address=triple(raw+2)+(at-begin);found=1;break;
            }
        }
        if(!found)return format(s);
    }
    *to=value;return 1;
}
u8 PO_NativePackedRecords_Describe(PO_NativePackedRecords *s,u32 key,PO_NativePackedSpan *to){
    if(!to)return 0;
    for(u8 attempt=0;attempt<3;++attempt){
        if(!ready(s))return 0;
        u8 ok=describe(s,key,to);
        if(s->error!=PO_PACKED_RECORD_INTERRUPTED)return ok;
    }
    return 0;
}
