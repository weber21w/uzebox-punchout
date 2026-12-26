/* Real kernel SPI provider; the frontend owns admission and its deadline. */
#include <uzebox.h>
#include <spiram.h>
#include "PunchOutNativeSourceCache.h"
extern volatile u8 po_epoch,po_native_prepare_open;
extern void PO_NativeSourceWrite(u8 bank,u16 address,const u8 *from,u8 bytes);
u8 PO_NativeSourceCache_IsOpen(void){return po_native_prepare_open;}
u8 PO_NativeSourceCache_Epoch(void){return po_epoch;}
u8 PO_NativeSourceCache_Read(u32 at,u8 *to,u8 n){
    if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)return 0;
    SpiRamReadInto(at>>16,at,to,n);return 1;
}
u8 PO_NativeSourceCache_Write(u32 at,const u8 *from,u8 n){
    if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)return 0;
    PO_NativeSourceWrite(at>>16,at,from,n);
    return 1;
}
