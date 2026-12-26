#include "NativeMapperBackground.h"
#include "PunchOutNativeGlyph.h"
#include "PunchOutNativeTileStorage.h"

u8 PO_NativeMapper_BackgroundHigh(u8 band,u8 scroll){
    if(band>=30)return 255;
    /* NT1 is the original coarse-X high bit. The 34th fetch is column
     * (32 + coarse + 33) & 63. Walk back to the last FD/FE fetch instead
     * of replaying earlier overwritten latch values.
     */
    u8 column=((scroll>>3)+1)&63;
    for(u8 n=0;n<34;++n,column=(column-1)&63){
        u16 at=0x2000U+(u16)band*32+(column&31);
        if(column&32)at+=1024;
        u8 index=PO_NativeTiles_ShadowIndex(at);
        if(index!=255){
            u8 tile;PO_NativeGlyph_ShadowRead(index,&tile,1);
            if(tile==253)return 0;
            if(tile==254)return 1;
        }else if(band>=12)return 1;
        else if(column>=22 && column<54)return 0;
    }
    return 255;
}

u8 PO_NativeMapper_Viewport(const u8 *oam,u8 y,u8 top,u8 bottom){
    u16 split=(u16)oam[0]+2;
    if(y<split)return top;
    return y==split?(top&248)|(bottom&7):bottom;
}

u8 PO_NativeMapper_LineHigh(const u8 *oam,u8 y,u8 height,u8 top,u8 bottom){
    if(!oam || !y || y>240 || (height!=8 && height!=16))return 255;
    u8 high=PO_NativeMapper_BackgroundHigh((y-1)>>3,
        PO_NativeMapper_Viewport(oam,y-1,top,bottom));
    if(high>1)return 255;
    u8 state=PO_NativeMapper_Sprites(oam,y,height,high<<1);
    return state>3?255:state>>1;
}
