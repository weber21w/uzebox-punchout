#pragma once
#include "NativeIndependent.h"
/* Resolve the eight fine-Y results of one unchanged class/origin/foreground
 * key. key[4] must be0..7; it does not restrict the requested result mask.
 * The caller owns immutable image/key/foreground and disjoint scratch.
 * Returns1 for a completed query, including an all-unknown result mask0.
 * On0, *valid is unchanged; program scratch may be partial. On1 only slots
 * selected by *valid are meaningful. No front, gameplay or SPI write occurs.
 * This portable grouped specification precedes the final ASM hot path.
 */
u8 PO_NativeIndependent_Group(PO_NativeRowStorage*,const u8 *key,
    const u8 *foreground,u16 bytes,PO_NativeRowProgram programs[8],u8 *valid);
