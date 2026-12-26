#include "PunchOutNativeDirectRecords.h"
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
static u8 format(PO_NativeDirectRecords *s){s->error=PO_DIRECT_RECORD_FORMAT;return 0;}
static u8 physical(PO_NativeDirectRecords *s,u32 at,u8 *to,u8 n){
    if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)return format(s);
    if(s->source_epoch!=epoch()){s->error=PO_DIRECT_RECORD_INTERRUPTED;return 0;}
    u8 ok=PO_NativeRowStorage_ReadPhysical(at,to,n);
    if(s->source_epoch!=epoch()){s->error=PO_DIRECT_RECORD_INTERRUPTED;return 0;}
    if(!ok){s->error=PO_DIRECT_RECORD_IO;return 0;}
    return 1;
}
static u8 part(PO_NativeDirectRecords *s,u8 index,u8 *raw){
    if(index>=s->segments)return format(s);
    return physical(s,DIRECTORY+8+(u16)index*7,raw,7);
}
static u8 span(PO_NativeDirectRecords *s,u16 at,u8 *to,u8 count){
    if(at>=s->size || count>s->size-at)return format(s);
    while(count){
        if(at<s->segment_begin || at>=s->segment_end){
            u8 raw[7],found=0;
            for(u8 i=0;i<s->segments;++i){
                if(!part(s,i,raw))return 0;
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
static u8 read(void *context,u16 at,u8 *to,u8 count){
    PO_NativeDirectRecords *s=context;
    for(u8 attempt=0;attempt<3;++attempt){
        s->error=0;s->source_epoch=epoch();
        if(span(s,at,to,count))return 1;
        if(s->error!=PO_DIRECT_RECORD_INTERRUPTED)return 0;
    }
    return 0;
}
static u8 initialize(PO_NativeDirectRecords *s,u8 match){
    u8 raw[20];
    if(!physical(s,PO_T3_HEADER,raw,4))return 0;
    if(word(raw)!=0x4E50 || word(raw+2)!=0x3235)return format(s);
    if(!physical(s,DIRECTORY,raw,8))return 0;
    if(word(raw)!=0x5450 || word(raw+2)!=0x3235 || raw[7]!=match)return format(s);
    s->size=word(raw+4);s->segments=raw[6];s->match=match;
    if(s->size<15 || !s->segments || s->segments>5)return format(s);
    u16 end=0;
    for(u8 i=0;i<s->segments;++i){
        if(!part(s,i,raw))return 0;
        u16 begin=word(raw),n=word(raw+5);u32 at=triple(raw+2);
        if((i?end<21 || begin!=end-21:begin!=0) || !n || (s->segments>1 && n<22) ||
           begin>=s->size || n>s->size-begin || at>=131072UL || at+n>131072UL ||
           (u32)(u16)at+n>65536UL)return format(s);
        if((at<PO_T3_EXTRA+512UL && at+n>PO_T3_EXTRA) ||
           (at<PO_T3_HEADER+512UL && at+n>PO_T3_HEADER) ||
           (at<PO_T3_CROWD_CACHE+5632UL && at+n>PO_T3_CROWD_CACHE))return format(s);
        for(u8 prior=0;prior<i;++prior){
            if(!part(s,prior,raw+7))return 0;
            u32 other=triple(raw+9);u16 bytes=word(raw+12);
            if(at<other+bytes && other<at+n)return format(s);
        }
        end=begin+n;
    }
    if(end!=s->size)return format(s);
    if(!span(s,0,raw,12))return 0;
    s->rows=word(raw+4);
    if(word(raw)!=0x5254 || word(raw+2)!=0x3734 || !s->rows ||
       s->rows>(65535U-12)/3 || word(raw+6)!=12 || word(raw+8)!=12+s->rows*3 ||
       word(raw+8)>s->size || word(raw+10)!=s->size)return format(s);
    return 1;
}
u8 PO_NativeDirectRecords_Init(PO_NativeDirectRecords *to,u8 match){
    if(!to || match>13)return 0;
    for(u8 attempt=0;attempt<3;++attempt){
        PO_NativeDirectRecords s={0};s.source_epoch=epoch();
        u8 ok=initialize(&s,match);
        if(s.source_epoch!=epoch())continue;
        if(!ok)return 0;
        *to=s;return 1;
    }
    return 0;
}
static u8 ready(PO_NativeDirectRecords *s,u32 id){
    if(!s || !s->rows || id>=s->rows)return 0;
    if(s->error && s->error!=PO_DIRECT_RECORD_INTERRUPTED)return 0;
    s->error=0;s->source_epoch=epoch();return 1;
}
u8 PO_NativeDirectRecords_Decode(PO_NativeDirectRecords *s,u32 id,u8 *to){
    if(!to || !ready(s,id))return 0;
    PO_NativePacket packet={s,read,s->rows,12+s->rows*3,s->size};
    u8 ok=PO_NativePacket_Decode(&packet,id,to);
    if(!ok && !s->error)s->error=PO_DIRECT_RECORD_FORMAT;
    return ok;
}
static u8 describe(PO_NativeDirectRecords *s,u16 id,PO_NativeDirectSpan *to){
    u8 raw[7];
    if(!read(s,12+id*3,raw,3))return 0;
    u16 offset=word(raw);u8 code=raw[2],prefix=22,length=0;
    if(code>253)return format(s);
    if(code!=253){
        u8 n=22;prefix=0;
        while(code>=n){code-=n;--n;++prefix;}
        length=code+1;
    }else if(offset)return format(s);
    u16 pool=12+s->rows*3;
    if(offset>s->size-pool || length>s->size-pool-offset)return format(s);
    PO_NativeDirectSpan value={0,prefix,length};
    if(length){
        u16 at=pool+offset;
        if(at>=s->segment_begin && at<s->segment_end && length<=s->segment_end-at)
            value.address=s->segment_address+(at-s->segment_begin);
        else{
            u8 found=0;
            for(u8 i=0;i<s->segments;++i){
                if(!part(s,i,raw))return 0;
                u16 begin=word(raw),size=word(raw+5);
                if(at>=begin && at-begin<size && length<=size-(at-begin)){
                    value.address=triple(raw+2)+(at-begin);found=1;break;
                }
            }
            if(!found)return format(s);
        }
    }
    *to=value;return 1;
}
u8 PO_NativeDirectRecords_Describe(PO_NativeDirectRecords *s,u32 id,PO_NativeDirectSpan *to){
    if(!to)return 0;
    for(u8 attempt=0;attempt<3;++attempt){
        if(!ready(s,id))return 0;
        u8 ok=describe(s,id,to);
        if(s->error!=PO_DIRECT_RECORD_INTERRUPTED)return ok;
    }
    return 0;
}
