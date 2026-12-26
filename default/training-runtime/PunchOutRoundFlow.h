#pragma once

#include <uzebox.h>
#include "PunchOutRefereeVM.h"

#define PO_ROUND_FLOW_PHASE_FIGHT             0
#define PO_ROUND_FLOW_PHASE_OPPONENT_COUNT    1
#define PO_ROUND_FLOW_PHASE_MAC_COUNT         2
#define PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS    3
#define PO_ROUND_FLOW_PHASE_FIGHT_OVER        4
#define PO_ROUND_FLOW_PHASE_VICTORY           5

#define PO_ROUND_FLOW_RESULT_NONE             0
#define PO_ROUND_FLOW_RESULT_CLOCK_EXPIRED    1
#define PO_ROUND_FLOW_RESULT_NEXT_ROUND       2
#define PO_ROUND_FLOW_RESULT_OPPONENT_GETUP   3
#define PO_ROUND_FLOW_RESULT_MAC_GETUP        4
#define PO_ROUND_FLOW_RESULT_OPPONENT_TKO     5
#define PO_ROUND_FLOW_RESULT_MAC_KO           6
#define PO_ROUND_FLOW_RESULT_DECISION         7
#define PO_ROUND_FLOW_RESULT_MAC_DECISION     8
#define PO_ROUND_FLOW_RESULT_OPP_DECISION     9

#define PO_ROUND_FLOW_WIN_NONE                0
#define PO_ROUND_FLOW_WIN_MAC                 1
#define PO_ROUND_FLOW_WIN_OPPONENT            2
#define PO_ROUND_FLOW_WIN_DECISION_PENDING    3

#define PO_ROUND_FLOW_COUNT_FRAMES            55
#define PO_ROUND_FLOW_BETWEEN_ROUND_FRAMES    78
#define PO_ROUND_FLOW_MAX_ROUNDS              3

typedef struct
{
	u8 phase;
	u8 last_result;
	u8 winner;
	u8 round;
	u8 count;
	u8 timer;
	u8 hold_frames;
	u8 lock_normal_logic;
	PO_RefereeVM referee_vm;
} PO_RoundFlow;

void PO_RoundFlow_Init(PO_RoundFlow *rf, u8 *ram, u16 ram_size, u8 round);
void PO_RoundFlow_StartRound(PO_RoundFlow *rf, u8 *ram, u16 ram_size, u8 round);
void PO_RoundFlow_StartOpponentKnockdown(PO_RoundFlow *rf, u8 *ram, u16 ram_size);
void PO_RoundFlow_StartMacKnockdown(PO_RoundFlow *rf, u8 *ram, u16 ram_size);
void PO_RoundFlow_FrameClockHeld(PO_RoundFlow *rf, u8 *ram, u16 ram_size);
u8 PO_RoundFlow_Frame(PO_RoundFlow *rf, u8 *ram, u16 ram_size, u8 input_now, u8 input_pressed);
u8 PO_RoundFlow_IsFightActive(PO_RoundFlow *rf);
u8 PO_RoundFlow_IsNormalLogicAllowed(PO_RoundFlow *rf);
