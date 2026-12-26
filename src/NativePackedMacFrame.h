#pragma once
#include "NativeMacPackedInput.h"
#include "PunchOutNativeFight.h"

/* Packed equivalent of PO_NativeFight_MacFrame. Link with packed versions
 * of PO_MacSequence_Frame and PO_NativeFight_MacPose, plus the packed input
 * ABI object. Logical size is still $800; physical RAM is816 bytes.
 * Input is polled separately once per logical update. No publication or IRQ
 * admission is provided here; the caller schedules the actual game stages.
 */
u8 PO_NativePackedMac_Frame(u8 *ram, u16 logical_size);
