#include <stdint.h>
#include "NativeFightRows.h"
#include "NativeMapperBackground.h"
#include "PunchOutNativeGlyphExtend.h"

static u8 aliases(const void *a,u16 n,const void *b,u16 m){
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return x<=y?y-x<n:x-y<m;
}
static u8 admitted(u8 epoch){
    __asm__ __volatile__("":::"memory");
    u8 ok=PO_NativeSourceCache_IsOpen() && epoch==PO_NativeRowStorage_Epoch();
    __asm__ __volatile__("":::"memory");
    return ok;
}

u8 PO_NativeFightRows_Build(PO_NativeRowStorage *s,
    const PO_NativeRowSource *source,u8 top,u8 tired,u16 fallback_id,
    u8 fallback_x,u8 *work,u16 capacity,PO_NativeDirectRow *to){
    if(!s || !s->cache || !source || !source->oam || !work || !to ||
       capacity<PO_NATIVE_FIGHT_ROW_WORK_BYTES || source->y<80 || source->y>=224 ||
       (source->height!=8 && source->height!=16) || source->low_fe>31 ||
       source->high_fe>3 || source->match!=s->match || s->match>13 || tired>1 ||
       aliases(s,sizeof(*s),work,PO_NATIVE_FIGHT_ROW_WORK_BYTES) ||
       aliases(s->cache,PO_ROW_STORAGE_CACHE_BYTES,work,PO_NATIVE_FIGHT_ROW_WORK_BYTES) ||
       aliases(source,sizeof(*source),work,PO_NATIVE_FIGHT_ROW_WORK_BYTES) ||
       aliases(source->oam,256,work,PO_NATIVE_FIGHT_ROW_WORK_BYTES) ||
       aliases(to,sizeof(*to),s,sizeof(*s)) ||
       aliases(to,sizeof(*to),source,sizeof(*source)) ||
       aliases(to,sizeof(*to),source->oam,256) ||
       aliases(to,sizeof(*to),s->cache,PO_ROW_STORAGE_CACHE_BYTES))return 0;
    u8 epoch=PO_NativeRowStorage_Epoch();
    if(!admitted(epoch))return 0;
    u8 y=source->y,band=y>>3;
    u8 scroll=PO_NativeMapper_Viewport(source->oam,y,top,source->scroll);
    u8 high=PO_NativeMapper_LineHigh(source->oam,y,source->height,top,source->scroll);
    if(high>1)return 0;
    u16 ids[2]={0,0};u8 first[2]={0,0};
    for(u8 actor=0;actor<2;++actor){
        if(actor?(band!=24 && (band<17 || band>22)):(band<11 || band>27))continue;
        PO_NativeGlyph glyph={0,0,0,source->high_fe,high,actor,0};
        ids[actor]=PO_NativeGlyph_LineStateExtended(&glyph,band,scroll,work,high);
        if(ids[actor]==PO_NATIVE_GLYPH_UNKNOWN)return 0;
        first[actor]=glyph.first;
    }
    u8 *key=work+341;
    if(!PO_NativeRow_Key(key,ids[0],ids[1],y,first[0],first[1]))return 0;
    PO_NativeRowProgram program={0};
    if(ids[0] || ids[1]){
        PO_NativeRowSource view=*source;view.scroll=scroll;
        u16 n=PO_NativeRow_Foreground(&view,work+34,307);
        if(n==PO_NATIVE_ROW_BAD)return 0;
        PO_NativeRowSelection selection;
        if(!PO_NativeRowExtended_Find(s,key,work+34,n,&selection))return 0;
        if(!(selection.flags&PO_ROW_SELECTION_BLANK) &&
           !PO_NativeRowPredict_DecodeStorage(s,selection.address,selection.bytes,
               selection.count,selection.index,&program))return 0;
    }
    if(s->error || !admitted(epoch))return 0;
    PO_NativeRowView view={s->blank,ids[0]?key[5]:key[6],scroll,tired};
    PO_NativeDirectRow row;
    if(!PO_NativeDirectCommands_Row(&program,&view,fallback_id,fallback_x,&row) ||
       !admitted(epoch))return 0;
    *to=row;return 1;
}
