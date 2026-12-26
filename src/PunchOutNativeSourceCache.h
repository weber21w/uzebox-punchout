#ifndef PO_NATIVE_SOURCE_CACHE_H
#define PO_NATIVE_SOURCE_CACHE_H
#include "PunchOutNativeDirectRecords.h"

#define PO_SOURCE_CACHE_SLOTS 144
#define PO_SOURCE_CACHE_WORK_BYTES 448
#define PO_SOURCE_CACHE_FORMAT 1
#define PO_SOURCE_CACHE_IO 2
#define PO_SOURCE_CACHE_WINDOW 3
#define PO_SOURCE_CACHE_FULL 4
#define PO_SOURCE_CACHE_PHASE 5
#define PO_SOURCE_CACHE_MISS 1
#define PO_SOURCE_CACHE_HIT 2

/* Caller-owned state and448-byte temporary workspace. The first288 bytes
 * hold144 tags, then16 hash heads and144 links. Tag bit15 is the current
 * field pin; it is never persisted. The22-byte decode buffer is on stack.
 * No static SRAM is allocated. The workspace may be raster scratch ONLY
 * during an explicitly admitted exclusive preparation window. State and
 * stack must survive interrupts. */
typedef struct {
    PO_NativeDirectRecords *records;
    u8 *work;
    u32 pixels,tags,zero;
    u8 epoch,error,phase,hand;
} PO_NativeSourceCache;

/* The frontend admits a window only after the old raster has retired and
 * closes it before the next raster can consume sources. Every provider must
 * finish its transfer before returning. A failed write may be partial.
 * Epoch/open checks are failure detection, NOT a preparation deadline proof.
 * The frontend must never publish an unfinished/failed preparation. */
u8 PO_NativeSourceCache_IsOpen(void);
u8 PO_NativeSourceCache_Epoch(void);
u8 PO_NativeSourceCache_Read(u32 address,u8 *to,u8 bytes);
u8 PO_NativeSourceCache_Write(u32 address,const u8 *from,u8 bytes);

/* ExplicitSC57 extension in aPN52 image. Match/count must agree with an
 * initialized direct-record reader. Init failure leaves *state unchanged;
 * workspace is not used until Begin. Old images have noSC57 and are rejected. */
u8 PO_NativeSourceCache_Init(PO_NativeSourceCache *state,u8 *workspace,
                           PO_NativeDirectRecords *records);
/* Begin reloads the persistent tags and invalidates the previous preparation.
 * Protect all anticipated cache IDs before Seal to retain them on eviction.
 * Missing IDs are not allocated by Protect. Every Get also pins its source.
 * Future Get calls cannot evict a returned source during this preparation.
 * There can be at most144 distinct cached sources in one field. */
u8 PO_NativeSourceCache_Begin(PO_NativeSourceCache *state);
u8 PO_NativeSourceCache_Protect(PO_NativeSourceCache *state,u32 id);
/* Phase1 combined lookup+pin: HIT returns the physical source, MISS leaves
 * address unchanged for resolution after Seal, zero is an error. This lets
 * the frontend stage already retained sources without a second lookup.
 * A null address performs pinning only (the Protect compatibility entry). */
u8 PO_NativeSourceCache_Probe(PO_NativeSourceCache *state,u32 id,u32 *address);
u8 PO_NativeSourceCache_Seal(PO_NativeSourceCache *state);
/* Returns an exact complete22-byte physical source. Malformed ID/failure
 * leaves *address unchanged; errors make the current preparation unusable.
 * A persistent dirty byte invalidates all tags before the first pixel write;
 * an aborted preparation is rebuilt from an empty cache on the next Begin.
 * After failure a fresh Begin is required (also reinitialize a failed reader).
 * This API does not publish command buffers. */
u8 PO_NativeSourceCache_Get(PO_NativeSourceCache *state,u32 id,u32 *address);
/* Commits pending tags, clears the dirty byte and seals the preparation.
 * No further Get/Probe is allowed until Begin. No pointer is published here.
 * Confirms the admission is still valid. The
 * frontend must finish its own atomic front-pointer/field-metadata commit
 * inside that same proven window, then retire this preparation. */
u8 PO_NativeSourceCache_Ready(PO_NativeSourceCache *state);
#endif
