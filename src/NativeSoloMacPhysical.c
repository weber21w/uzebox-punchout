/* Select instead of NativeSoloMacGuard.c. Old NR52 A/B programs use the
 * crop16 origin; the physical body buffer starts at NES x8. Generic solo
 * entries have already been placed by their own decoder and stay unchanged.
 */
#define PO_NativeSoloMac_Decode PO_NativeSoloMac_DecodeUnplaced
#include "NativeSoloMacGuard.c"
#undef PO_NativeSoloMac_Decode

u8 PO_NativeSoloMac_Decode(PO_NativeRowStorage *s,u16 address,u8 bytes,
    u8 count,u8 index,PO_NativeRowProgram *to){
    if(!to)return 0;
    PO_NativeRowProgram program;
    if(!PO_NativeSoloMac_DecodeUnplaced(s,address,bytes,count,index,&program))return 0;
    if(!(address&32768U)){
        if(program.flags&PO_ROW_A)program.ax+=8;
        if(program.flags&PO_ROW_B)program.bx+=8;
    }
    *to=program;return 1;
}
