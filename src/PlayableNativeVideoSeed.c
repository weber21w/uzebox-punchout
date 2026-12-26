/* Production handoff adapter; buffer ownership and activation remain the
 * native frontend's responsibility. This adds no static SRAM. */
#include "PunchOutNativeVideo.h"
#include "PunchOutNativeVideoSeed.h"

extern volatile u8 po_error;

u8 PO_NativeVideo_Handoff(u8 match,u8 *ram,u16 logical_size){
    u8 error=PO_NativeVideoSeed_Load(match,ram,logical_size,PO_NativeVideo_Working());
    if(error)po_error=33;
    return error;
}
