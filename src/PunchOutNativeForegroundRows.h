#pragma once
#include "PunchOutNativeForegroundVector.h"
#include "PunchOutNativeForegroundEvents.h"

#define PO_NATIVE_FOREGROUND_ROWS_WORK_BYTES 324
typedef struct {u32 address;u8 epoch,valid;} PO_NativeForegroundRows;

/* Fill the existing SC57 pose scratch with 144 packed {ID16,X8} rows for
 * Y80..223. Work must be at least 324 bytes, stable/disjoint from OAM/state.
 * It may be reused by SourceCache_Begin only after this operation finishes.
 * Events and keys are assembly entry points; lookup/coordination remain C.
 * Source/state/work must survive IRQs or preparation must be aborted.
 *
 * Always invalidate *frame before work. Failure may leave PARTIAL PRIVATE
 * staging bytes, never raster commands/cache pixels. Only consume after a
 * successful Fill and Ready with the same admitted epoch. No static SRAM.
 */
u8 PO_NativeForegroundRows_Fill(PO_NativeForegroundIndex *state,
    const PO_NativeRowSource *source,u8 *work,u16 capacity,PO_NativeForegroundRows *frame);
u8 PO_NativeForegroundRows_Ready(const PO_NativeForegroundRows *frame);
