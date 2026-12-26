/* Physical provider for native row metadata. Logical addressing and retry
 * policy belong to PunchOutNativeRowStorage; no extra static buffers here. */
#include <uzebox.h>
#include <spiram.h>
#include "PunchOutNativeRowStorage.h"

extern volatile u8 po_epoch;

u8 PO_NativeRowStorage_Epoch(void){return po_epoch;}

u8 PO_NativeRowStorage_ReadPhysical(u32 address,u8 *to,u8 bytes){
    if(!bytes || address>=131072UL || address+bytes>131072UL ||
       (u32)(u16)address+bytes>65536UL)return 0;
    SpiRamReadInto(address>>16,address,to,bytes);
    return 1;
}
