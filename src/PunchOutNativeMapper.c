#include "PunchOutNativeMapper.h"

u8 PO_NativeMapper_Sprites(const u8 *oam,u8 y,u8 height,u8 latches){
    if(!oam || !y || y>240 || (height!=8 && height!=16) || latches>3)return 255;
    u8 count=0;
    for(u8 index=0;index<64;++index,oam+=4){
        u16 top=(u16)oam[0]+1;
        if(y<top || y-top>=height)continue;
        u8 row=y-top,tile=oam[1],high=0;
        if(oam[2]&128)row=height-1-row;
        if(height==16){high=tile&1;tile=(tile&254)+(row>>3);}
        if(high){
            if(tile==253)latches&=1;
            if(tile==254)latches|=2;
        }else if(!(row&7)){
            if(tile==253)latches&=2;
            if(tile==254)latches|=1;
        }
        if(++count==8)break;
    }
    if(height==16 && count<8)latches|=2;
    return latches;
}
