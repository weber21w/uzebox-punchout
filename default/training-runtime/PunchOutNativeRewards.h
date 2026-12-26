#pragma once
#include <uzebox.h>

/* Bank $07 contact/reward primitives, in native NES RAM format. Damage and heart-loss helpers stage
 * new values; the *_Frame functions commit and update the display pipeline.
 * All functions require at least $600 bytes of caller-owned RAM. */
void PO_NativeRewards_LoseHearts(u8 *ram, u16 size, u8 loss);
void PO_NativeRewards_RecoverHearts(u8 *ram, u16 size, u8 adjustment);
/* Return 0 when the original helper reports a knockdown, 1 otherwise.
 * opponent selects the $84FF path; zero selects $8503. Invalid RAM returns 1
 * without mutation. The ROM intentionally uses byte/signed-flag arithmetic. */
u8 PO_NativeRewards_Damage(u8 *ram, u16 size, u8 damage, u8 opponent);
void PO_NativeRewards_Boost(u8 *ram, u16 size, u8 opponent);
void PO_NativeRewards_MacHitReaction(u8 *ram, u16 size);
void PO_NativeRewards_ClearWindows(u8 *ram, u16 size);
void PO_NativeRewards_ClearCombo(u8 *ram, u16 size);
void PO_NativeRewards_StarCountdown(u8 *ram, u16 size);
void PO_NativeRewards_Knockdown(u8 *ram, u16 size, u8 opponent);
void PO_NativeRewards_OpponentState(u8 *ram, u16 size, u8 base, u8 mask);
/* Score digits must use the native decimal representation (0..9). */
void PO_NativeRewards_ScoreFrame(u8 *ram, u16 size);

/* Original pending/current/display update stages, called by the scheduler. */
void PO_NativeRewards_HealthFrame(u8 *ram, u16 size);
void PO_NativeRewards_HeartsFrame(u8 *ram, u16 size);
void PO_NativeRewards_StarsFrame(u8 *ram, u16 size);
