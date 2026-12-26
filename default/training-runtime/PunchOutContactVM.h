#pragma once

#include <uzebox.h>

#define PO_CONTACT_REASON_NONE             0
#define PO_CONTACT_REASON_MAC_BODY_HIT     1
#define PO_CONTACT_REASON_ROM_B457         2
#define PO_CONTACT_REASON_MAC_HEAD_HIT     3
#define PO_CONTACT_REASON_MAC_COUNTER_HIT  4
#define PO_CONTACT_REASON_MAC_STAR_HIT     5
#define PO_CONTACT_REASON_OPPONENT_WHIFF    6
#define PO_CONTACT_REASON_OPPONENT_HIT      7

#define PO_CONTACT_RESULT_IDLE             0
#define PO_CONTACT_RESULT_WAIT             1
#define PO_CONTACT_RESULT_WRITE36          2
#define PO_CONTACT_RESULT_SOUND_ONLY       3
#define PO_CONTACT_RESULT_BLOCKED          4
#define PO_CONTACT_RESULT_WRITE36_BRIDGE    5
#define PO_CONTACT_RESULT_FREEZE_TICK        6
#define PO_CONTACT_RESULT_FREEZE_CLEAR       7
#define PO_CONTACT_RESULT_FX_CLEAR           8
#define PO_CONTACT_RESULT_SELECTOR_CLEAR     9
#define PO_CONTACT_RESULT_PENDING_CLEAR      10
#define PO_CONTACT_RESULT_SELECTOR_BRIDGE_CLEAR 11
#define PO_CONTACT_RESULT_SELECTOR_BRIDGE_RELEASE 12
#define PO_CONTACT_RESULT_FX_STALE_CLEAR 13
#define PO_CONTACT_RESULT_B457_BUSY_DROP 14
#define PO_CONTACT_RESULT_B457_RESIDUE_CLEAR 15
#define PO_CONTACT_RESULT_B457_MISSING_PAYLOAD_CLEAR 16
#define PO_CONTACT_RESULT_B457_BAD_PAYLOAD_CLEAR 17
#define PO_CONTACT_RESULT_B457_BAD_HIT_KIND_DROP 18
#define PO_CONTACT_RESULT_BAD_OPPONENT_CONTROL_DROP 19
#define PO_CONTACT_RESULT_OPPONENT_BRIDGE_BUSY_DROP 20
#define PO_CONTACT_RESULT_B457_SELECTOR_BUSY_WAIT 21
#define PO_CONTACT_RESULT_OPPONENT_SELECTOR_BUSY_DROP 22
#define PO_CONTACT_RESULT_B457_ORPHAN_PAYLOAD_CLEAR 23
#define PO_CONTACT_RESULT_B457_BAD_METADATA_CLEAR 24
#define PO_CONTACT_RESULT_B457_MISSING_ENTRY_GATE_CLEAR 25
#define PO_CONTACT_RESULT_B457_MISSING_COUNTDOWN_CLEAR 26
#define PO_CONTACT_RESULT_B457_MISSING_ACTIVE_GATE_CLEAR 27
#define PO_CONTACT_RESULT_B457_FX_DEFER_WAIT 28
#define PO_CONTACT_RESULT_B457_FX_DEFER_EMIT 29

#define PO_CONTACT_ROUND_LOCK_CLEAR_PENDING  0x01
#define PO_CONTACT_ROUND_LOCK_CLEAR_FX       0x02
#define PO_CONTACT_ROUND_LOCK_CLEAR_FREEZE   0x04
#define PO_CONTACT_ROUND_LOCK_CLEAR_SELECTOR 0x08
#define PO_CONTACT_ROUND_LOCK_CLEAR_RESIDUE  0x10

#define PO_CONTACT_FX_NONE                0
#define PO_CONTACT_FX_MAC_HIT             1
#define PO_CONTACT_FX_OPPONENT_HIT        2
#define PO_CONTACT_FX_OTHER               3
#define PO_CONTACT_FX_BUSY_DROP           4

#define PO_CONTACT_FX_CODE_STAGE_MIN      0x43
#define PO_CONTACT_FX_CODE_STAGE_MAX      0x47
#define PO_CONTACT_FX_CODE_MAC_HIT        0x48
#define PO_CONTACT_FX_CODE_OPPONENT_HIT   0x49

#define PO_CONTACT_HIT_KIND_BODY           0
#define PO_CONTACT_HIT_KIND_HEAD           1
#define PO_CONTACT_HIT_KIND_COUNTER        2
#define PO_CONTACT_HIT_KIND_STAR           3

#define PO_CONTACT_RAM_CF                  0x00CF
#define PO_CONTACT_RAM_D4                  0x00D4
#define PO_CONTACT_RAM_D5                  0x00D5
#define PO_CONTACT_RAM_D6                  0x00D6
#define PO_CONTACT_RAM_D7                  0x00D7
#define PO_CONTACT_RAM_C1                  0x00C1
#define PO_CONTACT_RAM_60                  0x0060
#define PO_CONTACT_RAM_61                  0x0061
#define PO_CONTACT_RAM_70                  0x0070
#define PO_CONTACT_RAM_36                  0x0036
#define PO_CONTACT_RAM_37                  0x0037
#define PO_CONTACT_RAM_39                  0x0039
#define PO_CONTACT_RAM_90                  0x0090
#define PO_CONTACT_RAM_03C1                0x03C1
#define PO_CONTACT_RAM_03C3                0x03C3
#define PO_CONTACT_RAM_03C4                0x03C4
#define PO_CONTACT_RAM_03C5                0x03C5
#define PO_CONTACT_RAM_03CB                0x03CB
#define PO_CONTACT_RAM_0321                0x0321
#define PO_CONTACT_RAM_0322                0x0322
#define PO_CONTACT_RAM_05D2                0x05D2

/*
 * Narrow translation of the fixed-bank $B457-$B530 contact/control path.
 * The ROM routine is called late in the fight frame after the pattern VM and
 * display/control routines. Its most important bank-0 gameplay effect is the
 * confirmed $B4D1 write of $36=$02, which causes $B10A to select action-set
 * $07 on the next frame.
 *
 * This VM keeps the same intermediate RAM shape ($CF,$D5,$D7,$03C3,$03C4,
 * $0321/$0322,$03C5,$03CB,$60/$61/$70) for the translated body-hit path.
 */
typedef struct
{
	u8 enabled;
	u8 pending;
	u8 last_reason;
	u8 last_result;
	u8 last_contact_byte;
	u8 last_hit_kind;
	u8 last_control_reason;
	u8 last_drop_reason;
	u8 last_drop_contact_byte;
	u8 last_drop_hit_kind;
	u8 last_drop_control_reason;
	u8 last_round_lock_clear_mask;
	u8 last_write36;
	u8 last_0322;
	u8 last_03c3;
	u8 last_03c4;
	u8 last_70;
	u8 last_60;
	u8 last_61;
	u8 last_03c5;
	u8 last_03cb;
	u8 last_fx;
	u8 last_fx_code;
	u8 last_fx_drop;
	u8 queued_contact_byte;
	u8 queued_hit_kind;
	u8 queued_control_reason;
	u8 deferred_fx_code;
	u8 selector_bridge_owned;
	u8 selector_bridge_flags36;
} PO_ContactVM;

void PO_ContactVM_Clear(PO_ContactVM *vm);
void PO_ContactVM_Reset(PO_ContactVM *vm);
void PO_ContactVM_BeginFrame(PO_ContactVM *vm);
u8 PO_ContactVM_QueueMacHit(PO_ContactVM *vm, u8 *ram, u16 ram_size, u8 hit_kind);
u8 PO_ContactVM_QueueMacBodyHit(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_QueueOpponentInteraction(PO_ContactVM *vm, u8 *ram, u16 ram_size, u8 control_reason);
u8 PO_ContactVM_IsFrameFreezeActive(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_FrameFreeze(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_ClearFrameFreeze(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_ConsumeFx(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_ClearFx(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_ClearSelectorRequest(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_ClearRoundLockState(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_ReleaseSelectorBridgeIfConsumed(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_ClearPending(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_ServiceDeferredFx(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_FrameB4FB(PO_ContactVM *vm, u8 *ram, u16 ram_size);
u8 PO_ContactVM_FrameB457(PO_ContactVM *vm, u8 *ram, u16 ram_size);
