#include "PunchOutNativeForegroundEvents.h"

u8 PO_NativeForeground_Events(const PO_NativeRowSource *s,u8 *events){
    if(!s || !s->oam || !events || (s->height!=8 && s->height!=16))return 0;
    for(u8 i=0;i<18;++i)events[i]=0;
    events[0]=1;
    const u8 *oam=s->oam+12;
    for(u8 i=3;i<64;++i,oam+=4){
        if(oam[3]<=8 || oam[3]>=240)continue;
        u16 top=(u16)oam[0]+1;
        for(u8 step=0;step<=s->height;step+=8){
            u16 y=top+step;
            if(y<80 || y>=224)continue;
            u8 row=y-80;events[row>>3]|=1<<(row&7);
        }
    }
    return 1;
}
