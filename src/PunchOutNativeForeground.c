#include "PunchOutNativeForeground.h"

u16 PO_NativeForeground_Key(const PO_NativeRowSource *s,u8 *to,u16 capacity){
    if(!s || !s->oam || !to || s->y<80 || s->y>=224 ||
       (s->height!=8 && s->height!=16) || s->low_fe>31 || s->high_fe>31 || s->match>13)
        return PO_NATIVE_ROW_BAD;
    const u8 *oam=s->oam+12;
    u8 count=0,left=239,right=9,shift=0;
    for(u8 i=3;i<64;++i,oam+=4){
        u16 top=(u16)oam[0]+1;
        if(s->y<top || s->y-top>=s->height || oam[3]<=8 || oam[3]>=240)continue;
        if(!count){
            u8 row=s->y-top;
            if(oam[2]&128)row=s->height-1-row;
            u8 phase=(oam[2]&128?row+(s->y&7):row-(s->y&7))&7;
            shift=(oam[2]&128?-phase:phase)&7;
        }
        ++count;
        if(oam[3]<left)left=oam[3];
        if(oam[3]>right)right=oam[3];
    }
    if(!count)return 0;
    u16 n=5+(u16)count*4;
    if(n>capacity)return PO_NATIVE_ROW_BAD;
    *to++=left;*to++=shift;*to++=count;
    *to++=left<16?16-left:0;
    *to++=right>232?right-232:0;
    oam=s->oam+12;
    for(u8 i=3;i<64;++i,oam+=4){
        u16 top=(u16)oam[0]+1;
        if(s->y<top || s->y-top>=s->height || oam[3]<=8 || oam[3]>=240)continue;
        u8 row=s->y-top,tile=oam[1],attr=oam[2],bank=s->low_fe;
        if(attr&128)row=s->height-1-row;
        if(s->height==16){if(tile&1)bank=s->high_fe;tile=(tile&254)+(row>>3);}
        u8 phase=(attr&128?row+(s->y&7):row-(s->y&7))&7;
        phase=(attr&128?phase+shift:phase-shift)&7;
        *to++=bank;*to++=tile;*to++=(phase<<2)|(attr&0xc3);*to++=oam[3]-left;
    }
    return n;
}
