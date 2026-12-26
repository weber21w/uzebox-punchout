#include "NativeForegroundRowsSRAM.h"
#include "PunchOutNativeSourceCache.h"
/* This private operation fills only masked rows. It never marks the entire
 * SRAM table valid. Mapper state348..447 survives its work0..291 scratch. */
u8 PO_NativeForegroundSRAM_Patch(PO_NativeForegroundIndex *s,const PO_NativeRowSource *source,u8 *work,
    u16 capacity,PO_NativeForegroundSRAM *f,const PO_NativeImmutableSources *catalog,const u8 *mask){
    if(!f)return 0;f->valid=0;
    if(!s || !source || !source->oam || !work || !f->rows || !catalog || !mask || catalog->ready!=1 || capacity<432 ||
       !s->rows || !s->groups || source->match!=s->match || s->match!=catalog->match || s->rows!=catalog->rows || s->zero!=catalog->zero_id ||
       (source->height!=8 && source->height!=16) || source->low_fe>31 || source->high_fe>3 ||
       (s->error && s->error!=PO_FOREGROUND_INDEX_INTERRUPTED))return 0;
    f->epoch=PO_NativeSourceCache_Epoch();s->error=0;
    if(!PO_NativeSourceCache_IsOpen())return 0;
    if(!PO_NativeForeground_Events(source,work))return 0;
    PO_NativeRowSource row=*source;PO_NativeForegroundSelection *vector=(PO_NativeForegroundSelection*)(work+268);
    u8 y=80;
    while(y<224){
        if(!(mask[(y-80)>>3]&(1<<((y-80)&7)))){++y;continue;}
        u8 end=y+1;while(end<224 && (mask[(end-80)>>3]&(1<<((end-80)&7))) && !(work[(end-80)>>3]&(1<<((end-80)&7))))++end;
        if(!PO_NativeSourceCache_IsOpen() || f->epoch!=PO_NativeSourceCache_Epoch()){s->error=PO_FOREGROUND_INDEX_INTERRUPTED;return 0;}
        row.y=y;u16 n=PO_NativeForeground_Key(&row,work+18,PO_NATIVE_FOREGROUND_MAX_BYTES);if(n==PO_NATIVE_ROW_BAD)return 0;
        u8 valid=255;
        if(n){if(end-y>8){s->error=PO_FOREGROUND_INDEX_FORMAT;return 0;}valid=PO_NativeForegroundVector_Find(s,work+18,n,vector);if(!valid)return 0;}
        else for(u8 i=0;i<8;++i){vector[i].record=s->zero;vector[i].x=88;}
        while(y<end){
            u8 fine=y&7;if(!(valid&(1<<fine)))return 0;u16 id=vector[fine].record;u8 x=vector[fine].x;
            if(id>=s->rows || x<16 || x>143){s->error=PO_FOREGROUND_INDEX_FORMAT;return 0;}
            u8 *p=f->rows+(u16)(y-80)*3;p[0]=id;p[1]=id>>8;p[2]=x;++y;
        }
    }
    if(!PO_NativeSourceCache_IsOpen() || f->epoch!=PO_NativeSourceCache_Epoch()){s->error=PO_FOREGROUND_INDEX_INTERRUPTED;return 0;}
    return 1;
}
