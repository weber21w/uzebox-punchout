#pragma once
#include "PunchOutNativeForeground.h"

/* FG62 source-only resolver. Original priority-bearing foreground inputs
 * remain necessary for Mac/referee composition. No frame/pose ID is used.
 * The provider is the existing completed-transfer native row SPI backend.
 */
typedef struct {
    u32 address;
    u16 size,buckets,entries,vectors,rows,groups,zero;
    u8 bits,match,source_epoch,error;
} PO_NativeForegroundIndex;
typedef struct {u16 record;u8 x;} PO_NativeForegroundSelection;

#define PO_FOREGROUND_INDEX_FORMAT 1
#define PO_FOREGROUND_INDEX_IO 2
#define PO_FOREGROUND_INDEX_INTERRUPTED 3

/* Load the explicitly allocated FG62 extension at EXTRA+32. Atomic state
 * initialization; no allocation, no changes to game RAM, OAM or SPI data. */
u8 PO_NativeForegroundIndex_Init(PO_NativeForegroundIndex *state,u8 match);

/* Consume the complete NativeForeground_Key output and original fineY.
 * Exact hash-bucket key comparison is mandatory. Return zero for unknown
 * keys/fines or unsupported placement, leaving *to unchanged. Errors are
 * sticky except interruption. An interrupted query is not retried against
 * possibly IRQ-overwritten scratch; the caller must restart preparation.
 * Empty OAM keys bypass this resolver and use the command builder's zero ID.
 * Query/state/output must not overlap and must remain stable throughout.
 */
u8 PO_NativeForegroundIndex_Find(PO_NativeForegroundIndex *state,const u8 *key,
    u16 length,u8 fine,PO_NativeForegroundSelection *to);
