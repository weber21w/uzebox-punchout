#pragma once
#define PO_OAM_SCHEDULE_BYTES 152
#define PO_OAM_SCHEDULE_OUTPUT_BYTES 8
#define PO_OAM_SCHEDULE_INDICES_OFFSET 14
#ifndef __ASSEMBLER__
#include <uzebox.h>
/* Experimental caller-owned selection component. Build sorts all visible
 * sprite Y/index pairs once, preserving OAM order at ties. Uniform hardware
 * height makes start and end events use that same sorted order. State:
 * active[8], count, start_cursor, end_cursor, height, last_y, ready,
 * cached_indices[8], cached_count, next_event_y, pairs[128].
 * Source OAM has256 bytes; state152 and source must be disjoint. Caller owns
 * state exclusively and uses an immutable matching OAM snapshot for fetching
 * tile/attribute/X after selection. No retained pointer, static RAM or SPI.
 * Build returns1, or0 for null pointers/height other than8/16 before writes.
 * Line requires successful Build, y0..240 in nondecreasing order; repeat/jump
 * queries are allowed. It caches8 original indices at state+14, lowest first,
 * padded255, and returns selected count0..8. Caller consumes this owned view
 * before the next Line/Build and never writes it. Unchanged intervals reuse it
 * without copying. Invalid pointer/header/order returns255 without state writes.
 * Unused pair storage is neither read nor reset.
 * State/header/pairs are trusted exclusive data produced by Build. Line checks
 * ready, count/cursor bounds, height and monotonic y, not arbitrary corruption
 * of the sorted pairs or cached selection. Cache is reused before next_event_y.
 * This selects sprites only: pattern fetches, MMC2, clipping and pixel priority
 * remain later stages. Maximum stack Build2 / Line2 before externalcaller/IRQ.
 */
u8 PO_NativeOamSchedule_Build(u8 *state, const u8 *oam, u8 height);
u8 PO_NativeOamSchedule_Line(u8 *state, u8 y);
#endif
