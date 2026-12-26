#pragma once
#include <uzebox.h>

#define PO_PACKED_RECORD_FORMAT 1
#define PO_PACKED_RECORD_IO 2
#define PO_PACKED_RECORD_INTERRUPTED 3

/* PN52 keeps calibrated row operands as virtual17-bit keys, not physical SPI
 * addresses. RP52 binds those keys to exact TR47 records. Do not feed these
 * keys to a legacy direct-record raster. State/output must survive IRQs. The
 * caller's16-byte cache may be IRQ scratch only when each such IRQ advances
 * the shared epoch. Sharing it with another main-thread reader requires
 * explicit invalidation. No static SRAM is allocated here. */
typedef struct {
    u8 *cache;
    u32 segment_address;
    u16 segment_begin,segment_end;
    u16 size,rows,delta,packet,blocks,cache_base;
    u8 segments,match,cache_epoch,cache_valid,error;
} PO_NativePackedRecords;

typedef struct {u32 address;u8 prefix,length;} PO_NativePackedSpan;

/* Shared NativeRowStorage physical/epoch provider, immutable resident image.
 * Init validates PN52/PS52/RP52/TR47 and checkpoint/segment directories.
 * It does not predecode every record. Failure preserves state; Init itself
 * never writes the cache (an external IRQ may still destroy its contents).
 * A different image/match requires a fresh successful Init. */
u8 PO_NativePackedRecords_Init(PO_NativePackedRecords *state,u8 *cache,u8 match);

/* Atomic22-byte reconstruction. Unknown virtual keys return0 with error0;
 * malformed data/IO is sticky until Init. Interrupted reads are retryable.
 * No approximate pixels or old-address fallback is allowed. */
u8 PO_NativePackedRecords_Decode(PO_NativePackedRecords *state,u32 key,u8 *to);

/* Describe the physically contiguous literal span, with zero prefix/tail.
 * This enables a future streaming raster without a full record rewrite.
 * A zero-length record has address0/prefix22. Success does not establish
 * raster timing or authorize reuse of published source/command buffers.
 * Failure leaves *to unchanged; failed cache contents are never trusted. */
u8 PO_NativePackedRecords_Describe(PO_NativePackedRecords *state,u32 key,PO_NativePackedSpan *to);
