#pragma once
#include <uzebox.h>

/* MMC2 normal sprite-prefetch transfer with rendering enabled. y=1..240 includes the nondisplayed
 * fetches after visible line239. First8 in-range OAM entries participate,
 * including clipped helpers. Input/output: bit0 lowFE, bit1 highFE. FF=bad.
 * 8x8 uses the original fight's LOW sprite table;8x16 selects per tile bit0.
 * Empty8x16 slots fetch patternFE and set highFE. No static SRAM or pixels.
 * Prerender/initialization and the live OAM provider remain caller work.
 */
u8 PO_NativeMapper_Sprites(const u8 *oam,u8 y,u8 height,u8 latches);
