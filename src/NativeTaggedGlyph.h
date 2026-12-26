#pragma once
#define PO_TAGGED_GLYPH_ROW_BYTES 224
#define PO_TAGGED_GLYPH_ROLE_COUNT 12
#ifndef __ASSEMBLER__
#include <uzebox.h>
/* Experimental C ABI producer leaf, no production selection or static RAM.
 * Flash record: span0..224 followed by hybrid commands. High nibble0..12
 * repeats that role for low-nibble+1 pixels; role0 skips. Command0x0f skips
 * 16+next-byte pixels. High nibble13 introduces low-nibble+1 literal pixels,
 * low-first4-bit pairs. High nibbles14/15 are invalid commands. Literal role0
 * is transparent;1..15 opaque. Global roles index immutable role_page[256],
 * aligned256. An opaque role writes even if resolved DAC/semantic value is0.
 * x is the requested left edge; limit clips the right span. Output is also
 * clipped to row[224]. x>=224 or limit0 succeeds without record/row access.
 * Flash address0 is valid. Caller owns nonaliasing row, role page and stack;
 * records/tokens are trusted immutable compiler data and no IRQ may mutate
 * row or palette during a call. Only Y is saved (2 stack bytes).
 * Null row/page, unaligned page or oversized span returns0 before row writes.
 * Bad commands/long skips return0 but may follow partial row writes. Caller
 * publishes only a successful result; immutable compiled records are trusted.
 */
u8 PO_NativeTaggedGlyph_Draw(u8 *row, const u8 *flash_record, u8 x, u8 limit, const u8 *role_page);
/* DrawCase reads a complete3-byte offset/anchor entry from the retained flash
 * case directory. Invalid case IDs reject before data/row access. Saves4 more
 * caller-stack bytes forr16/r17 and the nested call; those are not static RAM. */
u8 PO_NativeTaggedGlyph_DrawCase(u8 *row, u16 case_id, u8 limit, const u8 *role_page);
/* Resolve the current catalog's 12 typed flash roles into page[1..12]; page[0]
 * becomes zero. lut[256] supplies opponent colors; fixed[5] supplies the old
 * r16..r20 Mac colors (including tired-sensitive black). Inputs and output
 * must be disjoint and stable. Page must be nonnull and 256-byte aligned;
 * lut and fixed must be nonnull. Returns0 on invalid pointers or dictionary;
 * a malformed dictionary may follow partial page writes. Saves Y only. */
u8 PO_NativeTaggedGlyph_BuildPalette(u8 *role_page, const u8 *lut, const u8 *fixed);
#endif
