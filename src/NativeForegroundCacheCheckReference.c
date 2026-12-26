/* Test-only portable oracle for the exact snapshot assembly comparison. */
#include "PunchOutNativeRow.h"
u8 PO_NativeForegroundCache_CheckReference(const PO_NativeRowSource *s,u16 offset,const u8 *data,u8 n){
    if(!s || !s->oam || !data || !n || offset>=249 || n>249-offset)return 0;
    for(u8 i=0;i<n;++i,++offset){
        u8 v=offset<244?s->oam[12+offset]:(&s->height)[offset-244];
        if(v!=data[i])return 0;
    }
    return 1;
}
