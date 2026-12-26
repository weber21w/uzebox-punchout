#include "PunchOutNativeForegroundVector.h"

typedef struct {const u8 *p;u8 bytes,at;} Reader;
static u8 bits(Reader *r,u8 width,u16 *to){
    if((u16)r->at+width>(u16)r->bytes*8)return 0;
    u16 value=0;
    for(u8 i=0;i<width;++i,++r->at)
        if(r->p[r->at>>3]&(1<<(r->at&7)))value|=(u16)1<<i;
    *to=value;return 1;
}
static u8 format(PO_NativeForegroundIndex *s){s->error=PO_FOREGROUND_INDEX_FORMAT;return 0;}

u8 PO_NativeForegroundVector_Decode(PO_NativeForegroundIndex *s,const u8 *key,
    const u8 *raw,u8 size,PO_NativeForegroundSelection *to){
    if(!s || !key || !raw || !to || s->error || !s->rows || s->zero>=s->rows ||
       s->bits<1 || s->bits>16 || key[0]<9 || key[0]>=240 || key[1]>7 || size<4 || size>27)return 0;
    u8 mask=raw[0],control=raw[1],width=control&15;
    if(!mask || control&224 || width>8)return format(s);
    Reader r={raw+3,size-3,0};u16 id=0,delta;u8 valid=0;
    PO_NativeForegroundSelection value[8];
    for(u8 i=0;i<8;++i){value[i].record=65535;value[i].x=0;}
    if(control&16)if(!bits(&r,s->bits,&id))return format(s);
    for(u8 y=0;y<8;++y){
        if(!(mask&(1<<y)))continue;
        if(!(control&16))if(!bits(&r,s->bits,&id))return format(s);
        if(!bits(&r,width,&delta) || id>=s->rows)return format(s);
        s16 origin=(s8)raw[2]+(s16)delta;
        if(origin<-128 || origin>127)return format(s);
        s16 x=id==s->zero?88:(s16)key[0]+8+origin;
        if(x<16 || x>143)continue;
        u8 fine=(y-key[1])&7;valid|=1<<fine;value[fine].record=id;value[fine].x=x;
    }
    if((u16)r.bytes*8-r.at>7)return format(s);
    while(r.at<r.bytes*8){if(!bits(&r,1,&delta) || delta)return format(s);}
    if(!valid)return 0;
    for(u8 i=0;i<8;++i)to[i]=value[i];
    return valid;
}
