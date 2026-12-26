/* Independent C reference for the FG64 assembly decoder. */
#include "PunchOutNativeForegroundFixed.h"
u8 PO_NativeForegroundFixed_Decode(PO_NativeForegroundIndex *s,const u8 *key,
    const u8 *raw,u8 size,PO_NativeForegroundSelection *to){
    if(!s || !key || !raw || !to || s->error || !s->rows || s->zero>=s->rows ||
       s->bits<1 || s->bits>16 || key[0]<9 || key[0]>=240 || key[1]>7 || size!=25)return 0;
    PO_NativeForegroundSelection value[8];u8 valid=0;
    for(u8 i=0;i<8;++i){value[i].record=65535;value[i].x=0;}
    for(u8 y=0;y<8;++y){
        if(!(raw[0]&(1<<y)))continue;
        const u8 *p=raw+1+y*3;u16 id=p[0]|((u16)p[1]<<8);
        if(id>=s->rows){s->error=PO_FOREGROUND_INDEX_FORMAT;return 0;}
        s16 x=id==s->zero?88:(s16)key[0]+8+(s8)p[2];
        if(x<16 || x>143)continue;
        u8 fine=(y-key[1])&7;valid|=1<<fine;value[fine].record=id;value[fine].x=x;
    }
    if(!valid)return 0;
    for(u8 i=0;i<8;++i)to[i]=value[i];
    return valid;
}
