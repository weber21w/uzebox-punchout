#pragma once
#include "NativeIndependentGroup.h"
#include "PunchOutNativeRowLookup.h"
#define PO_GROUP_CACHE_READY 182
#define PO_GROUP_CACHE_TAG 32512U
/* Private field ABI. programs occupy batch90..217, header218..229. The
 * frontend must own250 batch bytes, emit at most90, initialize ready0 each
 * field, and install its cache pointer in rowwork16..17 after glyph loading.
 * The derived foreground memo invalidates ready on every key miss, and the
 * field row entry invalidates it at fineY0. Caller image/OAM/shadow stable.
 */
typedef struct {
    PO_NativeRowProgram programs[8];
    u8 ready,epoch,key[6],accepted,fine;
    u16 reader;
} PO_NativeIndependentGroupCache;
u8 PO_NativeIndependent_CachedFind(PO_NativeRowStorage*,const u8 *key,
    const u8 *foreground,u16 bytes,PO_NativeRowSelection*,u8 *work);
u8 PO_NativeIndependent_CachedDecode(PO_NativeRowStorage*,u16 address,u8 bytes,
    u8 count,u8 index,PO_NativeRowProgram*,u8 *work);
