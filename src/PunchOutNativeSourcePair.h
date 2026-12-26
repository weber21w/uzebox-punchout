#pragma once
#include "PunchOutNativeSourceCache.h"
/* The first member is the original20-byte cache ABI. Existing probe/command
 * assembly sees this prefix. The extra22 bytes are caller-owned, no static
 * SRAM. Front ownership changes only in the combined atomic publisher, which
 * closes preparation. Old front pixels/tags never belong to a preparation. */
typedef struct {
    PO_NativeSourceCache cache;
    u32 pixels[2],tags[2],dirty;
    u8 front,back;
} PO_NativeSourcePair;
u8 PO_NativeSourcePair_Front(void);
u8 PO_NativeSourcePair_IsCurrent(const PO_NativeSourcePair *state);
u8 PO_NativeSourcePair_Init(PO_NativeSourcePair*,u8 *work,PO_NativeDirectRecords*);
u8 PO_NativeSourcePair_Begin(PO_NativeSourcePair*);
u8 PO_NativeSourcePair_Protect(PO_NativeSourcePair*,u32 id);
u8 PO_NativeSourcePair_Probe(PO_NativeSourcePair*,u32 id,u32 *address);
u8 PO_NativeSourcePair_Seal(PO_NativeSourcePair*);
u8 PO_NativeSourcePair_Get(PO_NativeSourcePair*,u32 id,u32 *address);
u8 PO_NativeSourcePair_Ready(PO_NativeSourcePair*);
