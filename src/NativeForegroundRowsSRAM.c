#include "NativeForegroundRowsSRAM.h"
#include "PunchOutNativeSourceCache.h"
#define KEY_AT 18
#define VECTOR_AT 268
static u8 fail(PO_NativeForegroundIndex *s,u8 error){s->error=error;return 0;}
static u8 admitted(u8 epoch){
    __asm__ __volatile__("":::"memory");
    u8 ok=PO_NativeSourceCache_IsOpen() && epoch==PO_NativeSourceCache_Epoch();
    __asm__ __volatile__("":::"memory");return ok;
}
u8 PO_NativeForegroundSRAM_Fill(PO_NativeForegroundIndex *s,const PO_NativeRowSource *source,
    u8 *work,u16 capacity,PO_NativeForegroundSRAM *f,const PO_NativeImmutableSources *catalog){
    if(!f)return 0;f->valid=0;
    if(!s || !source || !source->oam || !work || !f->rows || !catalog || catalog->ready!=1 ||
       capacity<PO_NATIVE_FOREGROUND_ROWS_WORK_BYTES || !s->rows || !s->groups ||
       source->match!=s->match || s->match!=catalog->match || s->rows!=catalog->rows || s->zero!=catalog->zero_id ||
       (source->height!=8 && source->height!=16) || source->low_fe>31 || source->high_fe>31 ||
       (s->error && s->error!=PO_FOREGROUND_INDEX_INTERRUPTED))return 0;
    f->epoch=PO_NativeSourceCache_Epoch();s->error=0;
    if(!admitted(f->epoch))return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    if(!PO_NativeForeground_Events(source,work))return 0;
    PO_NativeRowSource row=*source;
    PO_NativeForegroundSelection *vector=(PO_NativeForegroundSelection*)(work+VECTOR_AT);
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
        }else for(u8 i=0;i<8;++i){vector[i].record=s->zero;vector[i].x=88;}
        while(y<end){
            u8 fine=y&7;
            if(!(valid&(1<<fine)))return 0;
            u16 id=vector[fine].record;u8 x=vector[fine].x;
            if(id>=s->rows || x<16 || x>143)return fail(s,PO_FOREGROUND_INDEX_FORMAT);
            u8 *to=f->rows+(u16)(y-80)*3;to[0]=id;to[1]=id>>8;to[2]=x;++y;
        }
    }
    if(!admitted(f->epoch))return fail(s,PO_FOREGROUND_INDEX_INTERRUPTED);
    f->valid=1;return 1;
}
