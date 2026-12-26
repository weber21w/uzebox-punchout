#pragma once
#include <uzebox.h>

#define PO_DIRECT_RECORD_FORMAT 1
#define PO_DIRECT_RECORD_IO 2
#define PO_DIRECT_RECORD_INTERRUPTED 3

/* PN52/PT52/TR47 direct record IDs. NR52 and pose programs must be rebound
 * to IDs; neither legacy physical addresses nor RP52 virtual keys are valid.
 * Caller-owned16-byte state, zero cache/static SRAM. State/output/stack must
 * survive IRQs. The resident image is immutable until a new Init. */
typedef struct {
    u32 segment_address;
    u16 segment_begin,segment_end,size,rows;
    u8 segments,match,source_epoch,error;
} PO_NativeDirectRecords;
typedef struct {u32 address;u8 prefix,length;} PO_NativeDirectSpan;

/* The shared NativeRowStorage physical/epoch provider supplies actual SPI.
 * Failure leaves *state unchanged. Old PN45 or PS52/RP52 images are rejected. */
u8 PO_NativeDirectRecords_Init(PO_NativeDirectRecords *state,u8 match);

/* A wide ID argument avoids accidentally truncating malformed17-bit metadata
 * into a different valid record. Failure leaves output unchanged. Provider
 * interruptions retry at most three times per span; IO/format is sticky until
 * Init. No full-record cache or SPI write is performed here. */
u8 PO_NativeDirectRecords_Decode(PO_NativeDirectRecords *state,u32 id,u8 *to);

/* Exact physically contiguous literal with implicit zero prefix/tail. Blank
 * records have address0,prefix22,length0. Describing alone does not implement
 * a raster or prove its pixel/sync/audio/field timing or buffer ownership. */
u8 PO_NativeDirectRecords_Describe(PO_NativeDirectRecords *state,u32 id,PO_NativeDirectSpan *to);
