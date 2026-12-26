#pragma once
#include "PunchOutNativeForegroundVector.h"
/* FG64 uses the same state and exact key ABI as FG62, with fixed25-byte
 * vectors. A zero mask means no supported placement and is not an error. */
u8 PO_NativeForegroundFixed_Init(PO_NativeForegroundIndex *state,u8 match);
u8 PO_NativeForegroundFixed_Decode(PO_NativeForegroundIndex *state,const u8 *key,
    const u8 *payload,u8 bytes,PO_NativeForegroundSelection *eight);
u8 PO_NativeForegroundFixed_Finish(PO_NativeForegroundIndex *state,const u8 *key,
    u16 offset,PO_NativeForegroundSelection *eight);
u8 PO_NativeForegroundFixed_FindReference(PO_NativeForegroundIndex *state,const u8 *key,
    u16 length,PO_NativeForegroundSelection *eight);
