#pragma once
#define PO_PAIR_ROW_BYTES 120
#define PO_PAIR_ROW_MASK_BYTES 15
#define PO_PAIR_ROW_MAX_PACKET 120
#ifndef __ASSEMBLER__
#include <uzebox.h>
/* Experimental SRAM packet decoder; not selected by the video engine.
 * length120: raw120-byte row. length15..119: fifteen LSB-first presence
 * bitmap bytes, then exactly popcount(bitmap) literal bytes. Missing bytes
 * become zero (the caller's blue/blue semantic pair). Zero-valued explicit
 * literals are legal. Other lengths or a wrong popcount reject without writes.
 * Both complete regions must lie within ATmega644 SRAM and may not overlap;
 * both exclusive ends must be <= entry SP-1, below two saved-Y bytes and all
 * live caller stack. Caller disables interrupts and owns the stable buffers.
 * Packet must remain immutable during this call. Output is a fully expanded
 * v139 pair row; timing/ownership of a live row is the caller's responsibility.
 */
u8 PO_NativePairRow_Expand(u8 *row, const u8 *packet, u8 length);
#endif
