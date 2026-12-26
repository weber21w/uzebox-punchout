#pragma once
#include "NativeReferee.h"

/* Exact Referee_Row -> SoloMac_Row -> DirectCommands_Row conversion in ASM.
 * Calibrated physical IDs/word PCs, both coordinate conventions and all
 * malformed-program checks are retained. Atomic11-byte output, including
 * output aliasing program/view. No SPI/static SRAM or frontend publication.
 */
u8 PO_NativeActor_Row(const PO_NativeRowProgram*,const PO_NativeRowView*,
    u32 fallback_id,u8 fallback_x,PO_NativeDirectRow *to);

u8 PO_NativeFightRows_PlacedBuild(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u16 fallback_id,u8 fallback_x,u8 *work,u16 capacity,
    PO_NativeDirectRow *to);
