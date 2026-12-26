#pragma once

#include <uzebox.h>
#include "PunchOutRewardVM.h"

/* Title option, 0..9 gameplay frames; zero preserves original windups. */
extern u8 po_lag_comp;

#define PO_MACACTION_NEUTRAL              0
#define PO_MACACTION_DODGE_LEFT           1
#define PO_MACACTION_DODGE_RIGHT          2
#define PO_MACACTION_DUCK                 3
#define PO_MACACTION_BLOCK                4
#define PO_MACACTION_LEFT_BODY            5
#define PO_MACACTION_RIGHT_BODY           6
#define PO_MACACTION_LEFT_HEAD            7
#define PO_MACACTION_RIGHT_HEAD           8
#define PO_MACACTION_STAR_PUNCH           9
#define PO_MACACTION_HITSTUN              10
#define PO_MACACTION_KNOCKDOWN            11

#define PO_MACACTION_EVENT_NONE           0
#define PO_MACACTION_EVENT_DODGE_LEFT     1
#define PO_MACACTION_EVENT_DODGE_RIGHT    2
#define PO_MACACTION_EVENT_DUCK           3
#define PO_MACACTION_EVENT_LEFT_BODY      4
#define PO_MACACTION_EVENT_RIGHT_BODY     5
#define PO_MACACTION_EVENT_LEFT_HEAD      6
#define PO_MACACTION_EVENT_RIGHT_HEAD     7
#define PO_MACACTION_EVENT_STAR_PUNCH     8
#define PO_MACACTION_EVENT_HITSTUN        9
#define PO_MACACTION_EVENT_KNOCKDOWN      10
#define PO_MACACTION_EVENT_TIMER_DONE     11

#define PO_MACACTION_RESULT_NONE          0
#define PO_MACACTION_RESULT_STARTED       1
#define PO_MACACTION_RESULT_BUSY          2
#define PO_MACACTION_RESULT_LOCKED        3
#define PO_MACACTION_RESULT_NO_HEARTS     4
#define PO_MACACTION_RESULT_NO_STARS      5
#define PO_MACACTION_RESULT_TICK          6
#define PO_MACACTION_RESULT_ENDED         7

#define PO_MACACTION_FLAG_CAN_PUNCH       0x01
#define PO_MACACTION_FLAG_ACTIVE_WINDOW   0x02
#define PO_MACACTION_FLAG_CONNECTED       0x04
#define PO_MACACTION_FLAG_LOCKED          0x80

#define PO_MACACTION_WINDOW_NONE          0
#define PO_MACACTION_WINDOW_BODY          1
#define PO_MACACTION_WINDOW_HEAD          2
#define PO_MACACTION_WINDOW_STAR          3

/* Opponent action values mirrored from PunchOutCore.h.  Kept here to avoid a cyclic include. */
#define PO_MACACTION_OPP_JAB_LEFT         2
#define PO_MACACTION_OPP_JAB_RIGHT        3
#define PO_MACACTION_OPP_HOOK_LEFT        4
#define PO_MACACTION_OPP_HOOK_RIGHT       5
#define PO_MACACTION_OPP_UPPERCUT         6

/* Opponent open-window flags mirrored from PunchOutOpponents.h. */
#define PO_MACACTION_OPP_FLAG_MAJOR_TELL  0x04
#define PO_MACACTION_OPP_FLAG_BODY_OPEN   0x08
#define PO_MACACTION_OPP_FLAG_HEAD_OPEN   0x10

#define PO_MACACTION_INPUT_A              0x80
#define PO_MACACTION_INPUT_B              0x40
#define PO_MACACTION_INPUT_START          0x10
#define PO_MACACTION_INPUT_UP             0x08
#define PO_MACACTION_INPUT_DOWN           0x04
#define PO_MACACTION_INPUT_LEFT           0x02
#define PO_MACACTION_INPUT_RIGHT          0x01

typedef struct
{
	u8 action;
	u8 timer;
	u8 punch_connected;
	u8 last_event;
	u8 last_result;
	u8 last_punch_kind;
	u8 last_can_punch;
	u8 last_active_window;
	u8 last_flags;
	u8 last_input_now;
	u8 last_input_pressed;
} PO_MacActionVM;

void PO_MacActionVM_Init(PO_MacActionVM *vm, u8 *ram, u16 ram_size);
void PO_MacActionVM_UpdateCanPunch(PO_MacActionVM *vm, u8 *ram, u16 ram_size, u8 fight_active);
void PO_MacActionVM_PollDirection(u8 *ram,u16 ram_size,u8 buttons);
u8 PO_MacActionVM_FrameInput(PO_MacActionVM *vm, u8 *ram, u16 ram_size, u8 input_now, u8 input_pressed, PO_RewardVM *reward_vm, u8 fight_active);
void PO_MacActionVM_ForceAction(PO_MacActionVM *vm, u8 action, u8 duration);
void PO_MacActionVM_MarkPunchConnected(PO_MacActionVM *vm);
void PO_MacActionVM_ClearPunchConnected(PO_MacActionVM *vm);
u8 PO_MacActionVM_ActionIsPunch(u8 action);
u8 PO_MacActionVM_PunchIsActive(PO_MacActionVM *vm);
u8 PO_MacActionVM_PunchMatchesOpenWindow(PO_MacActionVM *vm, u8 opponent_flags);
u8 PO_MacActionVM_AvoidsOpponentAction(PO_MacActionVM *vm, u8 opponent_action);
