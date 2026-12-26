#include "PunchOutNativeRowExtended.h"

u8 PO_NativeRowExtended_Find(PO_NativeRowStorage *s,const u8 *key,
    const u8 *fg,u16 length,PO_NativeRowSelection *to){
    if(!s || !key || !to || (length && !fg))return 0;
    u16 mac=key[0]|((u16)key[1]<<8),ref=key[2]|((u16)key[3]<<8);
    if(ref>214)return 0;
    if(mac>214){
        if(mac>s->classes || ref || key[4]>7 || key[5]<9 || key[5]>16 || key[6])return 0;
        if(length){
            if(length<7 || length>307 || (length-2)%5 || fg[0]!=s->match)return 0;
            u8 width;
            if(!PO_NativeRowStorage_Read(s,2*(s->classes+1)+mac,&width))return 0;
            if(!(width&64) || !(width&63))return 0;
            s16 left=(u8)(key[5]*8)+(s16)176-fg[1],right=left+(u16)(width&63)*8;
            for(u16 at=2;at<length;at+=5){
                if(fg[at]>31 || fg[at+2]>7 || (fg[at+3]&28) || fg[at+4]<=8 || fg[at+4]>=240)return 0;
                s16 x=(s16)fg[at+4]-16;
                if(!(fg[at+3]&32) && x<right && x+8>left)return 0;
            }
        }
    }
    return PO_NativeRowLookup_Find(s,key,fg,length,to);
}
