#pragma once

#include <uzebox.h>

#define PO_REFEREE_RESULT_NONE              0
#define PO_REFEREE_RESULT_OPPONENT_GETUP    1
#define PO_REFEREE_RESULT_OPPONENT_TKO      2
#define PO_REFEREE_RESULT_MAC_GETUP         3
#define PO_REFEREE_RESULT_MAC_KO            4
#define PO_REFEREE_RESULT_MAC_DECISION      5
#define PO_REFEREE_RESULT_OPP_DECISION      6

#define PO_REFEREE_RULE_NONE                0
#define PO_REFEREE_RULE_OPP_KD_1            1
#define PO_REFEREE_RULE_OPP_KD_2            2
#define PO_REFEREE_RULE_OPP_TKO_3KD         3
#define PO_REFEREE_RULE_MAC_MASH_GETUP      4
#define PO_REFEREE_RULE_MAC_COUNT_OUT       5
#define PO_REFEREE_RULE_DECISION_SCORE      6
#define PO_REFEREE_RULE_DECISION_DEFAULT    7
#define PO_REFEREE_RULE_OPP_COUNT_OUT       8

#define PO_REFEREE_OWNER_NONE               0
#define PO_REFEREE_OWNER_MAC                1
#define PO_REFEREE_OWNER_OPPONENT           2

#define PO_REFEREE_INPUT_MASH_MASK          0xF3

/*
 * Narrow referee/getup decision layer.
 *
 * This is intentionally isolated from RoundFlow so the current provisional
 * getup/decision rules can later be replaced with direct ROM translations
 * without disturbing the rest of the fight shell.
 */
typedef struct
{
	u8 last_result;
	u8 last_rule;
	u8 owner;
	u8 count_target;
	u8 getup_health;
	u8 getup_meter;
	u8 getup_needed;
	u8 decision_score_hi;
	/* These phases are disjoint; recovery needs no extra SRAM. */
    union { u8 decision_score_lo; u8 getup_gesture_timer; };
} PO_RefereeVM;

void PO_RefereeVM_Init(PO_RefereeVM *vm);
void PO_RefereeVM_StartOpponentKnockdown(PO_RefereeVM *vm, u8 *ram, u16 ram_size);
void PO_RefereeVM_StartMacKnockdown(PO_RefereeVM *vm, u8 *ram, u16 ram_size, u8 round);
u8 PO_RefereeVM_FrameOpponentCount(PO_RefereeVM *vm, u8 *ram, u16 ram_size, u8 count);
u8 PO_RefereeVM_FrameMacCount(PO_RefereeVM *vm, u8 *ram, u16 ram_size, u8 count, u8 input_pressed);
u8 PO_RefereeVM_DecideFightAfterRound3(PO_RefereeVM *vm, u8 *ram, u16 ram_size);
