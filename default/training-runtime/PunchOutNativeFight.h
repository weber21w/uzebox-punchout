#pragma once
#include <uzebox.h>
#include "PunchOutMacSequence.h"
#define PO_NATIVE_FIGHT_ATTRACT_UNSUPPORTED 4

/* Native scheduler stages, sharing the caller's existing $800-byte RAM.
 * These are not a complete fight loop: opponent, referee and round-flow
 * stages must run at their original intervening call sites. Do not also run
 * the provisional MacActionVM/reward path on this RAM. */
void PO_NativeFight_Clock(u8 *ram, u16 size);
/* $A66D-$A67C: clock, score, health, hearts, stars, then input history. */
void PO_NativeFight_BeginFrame(u8 *ram, u16 size, u8 nes_buttons);
/* Human-play $AA87: select input, sequence Mac, resolve his pending pose.
 * Returns PO_MAC_SEQUENCE_*; 4 means unsupported attract-mode input ($04!=FF).
 * A pose request stays pending on failure. Renderer acknowledges $60 only
 * after consuming the resolved $63/$64 destination and $66/$67 stream. */
u8 PO_NativeFight_MacFrame(u8 *ram, u16 size);
u8 PO_NativeFight_MacPose(u8 *ram, u16 size);
/* $B549 active-fight completion handshake, after contact/referee processing.
 * The caller dispatches other $B530 modes separately (round/result flow). */
void PO_NativeFight_ActiveGate(u8 *ram, u16 size);
