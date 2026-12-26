#pragma once
#define PO_PACKED_GLYPH_LEGACY_COUNT 1530
#define PO_PACKED_GLYPH_MAC_COUNT 1576
#define PO_PACKED_GLYPH_EDGE_COUNT 219
#define PO_PACKED_GLYPH_REFEREE_COUNT 346
#ifndef __ASSEMBLER__
#include <uzebox.h>
/* Same caller-owned row[224], limit, aligned role page and success/publication
 * contract as NativeTaggedGlyph_DrawCase. The immutable directory packs all
 * legacy/Mac/edge/referee entries at 22/19/14/20 bits. No omitted cases or
 * palette changes. This entry replaces the old three-byte case lookup.
 * C ABI; no static RAM. Saves r16/r17, Y and temporarily the clip limit.
 * Maximum stack8 bytes including the nested draw, before external caller/IRQ.
 */
u8 PO_NativePackedGlyph_DrawCase(u8 *row, u16 case_id, u8 limit, const u8 *role_page);
#endif
