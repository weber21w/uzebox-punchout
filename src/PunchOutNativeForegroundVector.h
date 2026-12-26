#pragma once
#include "PunchOutNativeForegroundIndex.h"

/* All eight results are indexed by ORIGINAL fineY (phase shift is applied
 * here). Return the valid-fine mask. Invalid entries are {65535,0}. On no
 * supported row/error leave the entire destination unchanged. No static SRAM.
 */
u8 PO_NativeForegroundVector_Find(PO_NativeForegroundIndex *state,const u8 *key,
    u16 length,PO_NativeForegroundSelection *eight);

/* Decode a stable FG62 payload already read into caller-owned memory. This
 * is the assembly implementation boundary, independent of SPI/epoch policy.
 * All format checks precede output changes; malformed payload sets FORMAT.
 * State, key, payload and output must be stable and disjoint throughout.
 */
u8 PO_NativeForegroundVector_Decode(PO_NativeForegroundIndex *state,const u8 *key,
    const u8 *payload,u8 bytes,PO_NativeForegroundSelection *eight);
