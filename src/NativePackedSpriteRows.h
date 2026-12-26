#pragma once
#define PO_PACKED_SPRITE_ROW_BYTES 263
#define PO_PACKED_SPRITE_RECORD_BYTES 5
#define PO_PACKED_SPRITE_MAX_RECORDS 32
#ifndef __ASSEMBLER__
#include <uzebox.h>

/* Experimental data-driven compositor. Caller owns nonaliasing SRAM regions:
 * row[263], records[count*5], and palette[16] at a 256-byte-aligned address.
 * Each record: original NES X, then four low-nibble-first pixel pairs.
 * Token 0 preserves the destination; 1..15 name opaque palette entries,
 * including an opaque DAC zero. No horizontal wrapping; output crop is 8..247.
 * Producer must resolve OAM selection, MMC2, palette provenance, flips and
 * sprite/background priority before supplying records. This leaf does none
 * of those tasks and is not the old 77-clock drawing-slot ABI.
 * Count 0..32; null row/palette, unaligned palette, null nonempty records or
 * larger count reject without touching caller memory. Returns 1 on success.
 */
u8 PO_NativePackedSpriteRows_Draw(u8 *row, const u8 *records, u8 count, const u8 *palette);
#endif
