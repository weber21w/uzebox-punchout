#include "PunchOutNativeRowMask.h"

static u8 visible(const PO_NativeRowSource *s,const u8 *oam,s16 left,u8 width){
    u16 top=(u16)oam[0]+1;s16 x=(s16)oam[3]-16;
    return s->y>=top && s->y-top<s->height && x<left+width && x+8>left;
}

u16 PO_NativeRowMask_Key(const PO_NativeRowSource *s,u8 origin,u8 width,u8 *to,u16 capacity){
    if(!s || !s->oam || !to || s->y<80 || s->y>=224 || (s->height!=8 && s->height!=16) ||
       s->low_fe>31 || s->high_fe>31 || s->match>13 || origin>32 || !width || width>136)
        return PO_ROW_MASK_BAD;
    s16 left=(u8)(origin*8)+(s16)176-s->scroll;
    if(left<0 || left+width>224)return PO_ROW_MASK_BAD;
    u16 count=0;const u8 *oam=s->oam+12;
    for(u8 i=3;i<64;++i,oam+=4)if(visible(s,oam,left,width))count+=5;
    if(count>capacity)return PO_ROW_MASK_BAD;
    oam=s->oam+12;
    for(u8 i=3;i<64;++i,oam+=4){
        if(!visible(s,oam,left,width))continue;
        u8 row=s->y-oam[0]-1,tile=oam[1],attr=oam[2],bank=s->low_fe;
        if(attr&128)row=s->height-1-row;
        if(s->height==16){if(tile&1)bank=s->high_fe;tile=(tile&254)+(row>>3);}
        *to++=bank;*to++=tile;
        *to++=(attr&128?row+(s->y&7):row-(s->y&7))&7;
        *to++=attr&224;
        *to++=(s16)oam[3]-16-left+7;
    }
    return count;
}
