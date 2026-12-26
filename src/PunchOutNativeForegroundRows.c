#include "PunchOutNativeForegroundRows.h"
#include "PunchOutNativeSourceCache.h"
#include "TripletAssets.h"

#define KEY_AT 18
#define VECTOR_AT 268
#define BATCH_AT 300
_Static_assert(VECTOR_AT+8*sizeof(PO_NativeForegroundSelection)<=BATCH_AT,"Foreground vector workspace");
static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static u32 triple(const u8 *p){return word(p)|((u32)p[2]<<16);}
static u8 fail(PO_NativeForegroundIndex *s,u8 e){s->error=e;return 0;}
static u8 admitted(u8 started){return PO_NativeSourceCache_IsOpen() && started==PO_NativeSourceCache_Epoch();}
static u8 io(PO_NativeForegroundIndex *s,u8 started,u32 at,u8 *p,u8 n,u8 write){
    if(!admitted(started))return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    u8 ok=write?PO_NativeSourceCache_Write(at,p,n):PO_NativeSourceCache_Read(at,p,n);
    if(!admitted(started))return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    return ok?1:fail(s,PO_FOREGROUND_INDEX_IO);
}
static u8 range(u32 at,u16 n){return at<131072UL && at+n<=131072UL && (u32)(u16)at+n<=65536UL;}
static u8 overlap(u32 a,u16 n,u32 b,u16 m){return a<b+m && b<a+n;}
static u16 region(u8 i){return i==0?3168:i==1?288:i==4?448:1520;}
static u32 address(const u8 *p,u8 i){return triple(p+8+i*3+(i>=2?3:0));}

static u8 staging(PO_NativeForegroundIndex *s,u8 *work,PO_NativeForegroundRows *f){
    u8 *dir=work+KEY_AT;
    if(!io(s,f->epoch,PO_T3_EXTRA,dir,30,0))return 0;
    if(word(dir)!=0x4353 || word(dir+2)!=0x3735 || dir[4]!=s->match || dir[5]!=144 ||
       dir[6]!=10 || dir[7] || word(dir+26)!=s->rows || dir[28]>1 || dir[29] ||
       triple(dir+14)!=PO_T3_EXTRA+288UL || address(dir,2)<65536UL || address(dir,3)<65536UL)
        return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    for(u8 i=0;i<5;++i){
        u32 a=address(dir,i);u16 n=region(i);
        if(!range(a,n) || overlap(a,n,PO_T3_EXTRA,512) || overlap(a,n,PO_T3_HEADER,512) ||
           overlap(a,n,PO_T3_CROWD_CACHE,5632) || overlap(a,n,s->address,s->size))return fail(s,PO_FOREGROUND_INDEX_FORMAT);
        for(u8 j=0;j<i;++j)if(overlap(a,n,address(dir,j),region(j)))return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    }
    f->address=address(dir,4);
    u8 *packet=work+64;
    if(!io(s,f->epoch,PO_T3_EXTRA+437UL,packet,15,0))return 0;
    u16 bytes=word(packet+4);u32 at=triple(packet+10);
    if(word(packet)!=0x5450 || word(packet+2)!=0x3235 || packet[6]!=1 || packet[7]!=s->match ||
       word(packet+8) || bytes<15 || word(packet+13)!=bytes || !range(at,bytes) ||
       overlap(f->address,448,at,bytes))return fail(s,PO_FOREGROUND_INDEX_FORMAT);
    return 1;
}

u8 PO_NativeForegroundRows_Ready(const PO_NativeForegroundRows *f){return f && f->valid && admitted(f->epoch);}
u8 PO_NativeForegroundRows_Fill(PO_NativeForegroundIndex *s,
    const PO_NativeRowSource *source,u8 *work,u16 capacity,PO_NativeForegroundRows *f){
    if(!f)return 0;
    f->valid=0;
    if(!s || !source || !source->oam || !work || capacity<PO_NATIVE_FOREGROUND_ROWS_WORK_BYTES ||
       !s->rows || !s->groups || source->match!=s->match ||
       (s->error && s->error!=PO_FOREGROUND_INDEX_INTERRUPTED))return 0;
    f->epoch=PO_NativeSourceCache_Epoch();
    if(!admitted(f->epoch))return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    s->error=0;
    if(!staging(s,work,f) || !PO_NativeForeground_Events(source,work))return 0;
    PO_NativeRowSource row=*source;
    PO_NativeForegroundSelection *vector=(PO_NativeForegroundSelection *)(work+VECTOR_AT);
    u8 y=80;
    while(y<224){
        u8 end=y+1;
        while(end<224 && !(work[(end-80)>>3]&(1<<((end-80)&7))))++end;
        if(!admitted(f->epoch))return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
        row.y=y;
        u16 n=PO_NativeForeground_Key(&row,work+KEY_AT,PO_NATIVE_FOREGROUND_MAX_BYTES);
        if(n==PO_NATIVE_ROW_BAD)return 0;
        u8 valid=255;
        if(n){
            if(end-y>8)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
            valid=PO_NativeForegroundVector_Find(s,work+KEY_AT,n,vector);
            if(!admitted(f->epoch))return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
            if(!valid)return 0;
        }else{
            for(u8 i=0;i<8;++i){vector[i].record=s->zero;vector[i].x=88;}
        }
        while(y<end){
            u8 count=end-y;if(count>8)count=8;
            u8 *to=work+BATCH_AT;
            for(u8 i=0;i<count;++i){
                u8 fine=(y+i)&7;
                if(!(valid&(1<<fine)))return 0;
                u16 id=vector[fine].record;
                *to++=id;*to++=id>>8;*to++=vector[fine].x;
            }
            if(!io(s,f->epoch,f->address+(u16)(y-80)*3,work+BATCH_AT,count*3,1))return 0;
            y+=count;
        }
    }
    if(!admitted(f->epoch))return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    f->valid=1;return 1;
}
