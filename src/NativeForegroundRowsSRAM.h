#pragma once
#include "PunchOutNativeForegroundRows.h"
#include "NativeImmutableSources.h"
typedef struct {u8 *rows;u8 epoch,valid;} PO_NativeForegroundSRAM;
/* Explicit PN54 factory, derived from the unchanged FG64 initializer. */
u8 PO_NativeForegroundImmutable_Init(PO_NativeForegroundIndex*,u8 match);
/* Produce exact144 packed {ID16,X8} rows from live OAM into disjoint432B
 * caller SRAM. Work324B and the event vector work0..17 survive until the
 * caller reuses work. No SPI writes or persistent input-cache shortcut.
 * Failure invalidates the frame and may leave partial private rows.
 */
u8 PO_NativeForegroundSRAM_Fill(PO_NativeForegroundIndex*,const PO_NativeRowSource*,
    u8 *work,u16 capacity,PO_NativeForegroundSRAM*,const PO_NativeImmutableSources*);
