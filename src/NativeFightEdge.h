#pragma once
#include "NativeFightRows.h"

/* Exact fixed NT1 row10 pixels at physical buffer0..7. Returns a calibrated
 * low-flash A entry taking77 clocks, or0 for invalid arguments. bank is the
 * incoming high-table bank (0 when FD is selected), not a pose/frame ID.
 * All256 viewport values are supported; FD/FF regions select a blank entry.
 * These PCs still require final whole-target relocation.
 */
u16 PO_NativeFightEdge_Select(u8 match,u8 y,u8 scroll,u8 bank);

u8 PO_NativeFightRows_EdgeBuild(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u16 fallback_id,u8 fallback_x,u8 *work,u16 capacity,
    PO_NativeDirectRow *to);
u8 PO_NativeFightRows_MemoEdgeBuild(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u16 fallback_id,u8 fallback_x,u8 *work,u16 capacity,
    PO_NativeDirectRow *to);
