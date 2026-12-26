#pragma once
#include <uzebox.h>
/* PN54/IR54 only. Init reads and validates the directory, source placement,
 * metadata and mutable command/foreground regions. It does not write SPI.
 * The initialized image and caller-owned state must then remain immutable.
 * CRC32 fields identify the offline-verified assets; Init checks directory
 * CRC16s and the canonical zero row, not the entire asset CRC32s.
 */
typedef struct {u16 first,count;u32 address;} PO_NativeImmutableSpan;
typedef struct {
    u16 rows,zero_id;
    u32 zero;
    u16 command[2];
    u32 pose,metadata;
    u16 metadata_bytes;
    u8 match,segments,epoch,ready;
    PO_NativeImmutableSpan span[3];
} PO_NativeImmutableSources;
/* Failure leaves the caller's state unchanged. The existing read/admission
 * providers must finish each SPI transfer before returning. */
u8 PO_NativeImmutableSources_Init(PO_NativeImmutableSources*);
/* No SPI, allocation, cache, epoch or front ownership operation. IDs retain
 * their original semantic meaning across command-buffer swaps. Output is
 * atomic on failure and must be disjoint from the source state. */
u8 PO_NativeImmutableSources_Address(const PO_NativeImmutableSources*,u32 id,u32*);
