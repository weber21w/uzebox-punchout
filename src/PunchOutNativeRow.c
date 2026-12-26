#include "PunchOutNativeRow.h"

u8 PO_NativeRow_Key(u8 *to,u16 mac,u16 referee,u8 y,u8 mac_first,u8 referee_first){
    if(!to || mac>512 || referee>512 || y<80 || y>=224)return 0;
    u8 band=y>>3,mo=0,ro=0;
    if(mac){
        if(band<11 || mac_first>(band==27?7:4))return 0;
        mo=(band==27?9:11)+mac_first;
    }
    if(referee){
        if(band==24){if(referee_first>7)return 0;ro=referee_first;}
        else{
            if(band<17 || band>22 || referee_first>16)return 0;
            ro=16+referee_first;
        }
    }
    to[0]=mac;to[1]=mac>>8;to[2]=referee;to[3]=referee>>8;
    to[4]=y&7;to[5]=mo;to[6]=ro;
    return PO_NATIVE_ROW_KEY_BYTES;
}

u16 PO_NativeRow_Foreground(const PO_NativeRowSource *s,u8 *to,u16 capacity){
    if(!s || !s->oam || !to || s->y<80 || s->y>=224 ||
       (s->height!=8 && s->height!=16) || s->low_fe>31 || s->high_fe>31 || s->match>13)
        return PO_NATIVE_ROW_BAD;
    u16 count=0;
    const u8 *oam=s->oam+12;
    for(u8 i=3;i<64;++i,oam+=4){
        u16 top=(u16)oam[0]+1;
        if(s->y>=top && s->y-top<s->height && oam[3]>8 && oam[3]<240)count+=5;
    }
    if(!count)return 0;
    count+=2;
    if(count>capacity)return PO_NATIVE_ROW_BAD;
    *to++=s->match;*to++=s->scroll;oam=s->oam+12;
    for(u8 i=3;i<64;++i,oam+=4){
        u16 top=(u16)oam[0]+1;
        if(s->y<top || s->y-top>=s->height || oam[3]<=8 || oam[3]>=240)continue;
        u8 row=s->y-top,tile=oam[1],attr=oam[2],bank=s->low_fe;
        if(attr&128)row=s->height-1-row;
        if(s->height==16){if(tile&1)bank=s->high_fe;tile=(tile&254)+(row>>3);}
        *to++=bank;*to++=tile;
        *to++=(attr&128?row+(s->y&7):row-(s->y&7))&7;
        *to++=attr&0xE3;*to++=oam[3];
    }
    return count;
}
