#pragma once
#include "PunchOutNativeRow.h"

#define PO_NATIVE_FOREGROUND_EVENT_BYTES 18

/* Mark Y80 and each live sprite's start, 8x16 half change, and end in Y80..223.
 * Between marked rows the complete normalized foreground key is constant;
 * only fineY advances. This permits one source-vector lookup per interval.
 * Only OAM and height are consumed. OAM/output must be stable and disjoint.
 * Returns 1, or 0 for null/invalid height without changing the destination.
 * No static SRAM, source pixels, SPI operations, or game RAM are involved.
 */
u8 PO_NativeForeground_Events(const PO_NativeRowSource *source,u8 *events);
