#include "PunchOutNativePacket.h"

static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}

u8 PO_NativePacket_Init(PO_NativePacket *to,void *context,
                      PO_NativePacketRead read,u16 bytes){
    if(!to || !read || bytes<15)return 0;
    u8 raw[12];
    if(!read(context,0,raw,12) || word(raw)!=0x5254 || word(raw+2)!=0x3734)return 0;
    u16 rows=word(raw+4),pool=word(raw+8);
    if(!rows || rows>(65535U-12)/3 || word(raw+6)!=12 ||
       pool!=12+rows*3 || pool>bytes || word(raw+10)!=bytes)return 0;
    PO_NativePacket value={context,read,rows,pool,bytes};*to=value;return 1;
}

u8 PO_NativePacket_Decode(const PO_NativePacket *s,u16 row,u8 *to){
    if(!s || !s->read || !to || row>=s->rows || s->pool>s->end)return 0;
    u8 entry[3];
    if(!s->read(s->context,12+row*3,entry,3) || entry[2]>253)return 0;
    u16 offset=word(entry);
    u8 prefix=22,length=0;
    if(entry[2]!=253){
        u8 n=22,code=entry[2];prefix=0;
        while(code>=n){code-=n;--n;++prefix;}
        length=code+1;
    }else if(offset)return 0;
    if(offset>s->end-s->pool || length>s->end-s->pool-offset)return 0;
    u8 value[22];for(u8 i=0;i<22;++i)value[i]=0;
    if(length && !s->read(s->context,s->pool+offset,value+prefix,length))return 0;
    for(u8 i=0;i<22;++i)to[i]=value[i];
    return 1;
}
