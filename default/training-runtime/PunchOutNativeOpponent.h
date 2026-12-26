#pragma once
#include "PunchOutNativeContact.h"
/* Original fixed-bank opponent scheduler stages. Same native $800-byte RAM
 * and bank-aware data reader as NativeContact. Zero is success; 1 invalid
 * RAM/write target, 2 malformed script loop, 3 unsupported pattern opcode.
 * Errors may follow earlier script mutations; they are not rollback points.
 * Run Profile, Select, then the intervening $C291 stage before Pattern. */
u8 PO_NativeOpponent_Profile(u8 *ram,u16 size,void *ctx,PO_ContactRead read);
void PO_NativeOpponent_Select(u8 *ram,u16 size);
u8 PO_NativeOpponent_Pattern(u8 *ram,u16 size,void *ctx,PO_ContactRead read);

/* Original $C291 vulnerability/directional reaction stage. */
void PO_NativeOpponent_React(u8 *ram,u16 size);

/* $B069 -> $B10A -> $C291 -> $B196 in the original NMI order. */
u8 PO_NativeOpponent_Schedule(u8 *ram,u16 size,void *ctx,PO_ContactRead read);
