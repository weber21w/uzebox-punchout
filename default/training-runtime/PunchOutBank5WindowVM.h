#pragma once

#include <uzebox.h>
#include "PunchOutFrameCommandVM.h"

#define PO_BANK5_WINDOW_CLASS_NONE          0
#define PO_BANK5_WINDOW_CLASS_IDLE          1
#define PO_BANK5_WINDOW_CLASS_TELL          2
#define PO_BANK5_WINDOW_CLASS_ATTACK        3
#define PO_BANK5_WINDOW_CLASS_RECOVER       4
#define PO_BANK5_WINDOW_CLASS_HEAVY         5
#define PO_BANK5_WINDOW_CLASS_RUSH          6
#define PO_BANK5_WINDOW_CLASS_SPECIAL       7
#define PO_BANK5_WINDOW_CLASS_UNKNOWN       8

#define PO_BANK5_WINDOW_SOURCE_NONE         0
#define PO_BANK5_WINDOW_SOURCE_FRAME_CODE   1
#define PO_BANK5_WINDOW_SOURCE_SIDE_EFFECT  2
#define PO_BANK5_WINDOW_SOURCE_SPECIAL      3
#define PO_BANK5_WINDOW_SOURCE_REJECTED     4

#define PO_BANK5_WINDOW_ACTION_IDLE         0
#define PO_BANK5_WINDOW_ACTION_TELL         1
#define PO_BANK5_WINDOW_ACTION_JAB_LEFT     2
#define PO_BANK5_WINDOW_ACTION_JAB_RIGHT    3
#define PO_BANK5_WINDOW_ACTION_HOOK_LEFT    4
#define PO_BANK5_WINDOW_ACTION_HOOK_RIGHT   5
#define PO_BANK5_WINDOW_ACTION_UPPERCUT     6
#define PO_BANK5_WINDOW_ACTION_SPECIAL      9

#define PO_BANK5_WINDOW_FLAG_CAN_BE_HIT     0x01
#define PO_BANK5_WINDOW_FLAG_CAN_HIT_MAC    0x02
#define PO_BANK5_WINDOW_FLAG_MAJOR_TELL     0x04
#define PO_BANK5_WINDOW_FLAG_BODY_OPEN      0x08
#define PO_BANK5_WINDOW_FLAG_HEAD_OPEN      0x10
#define PO_BANK5_WINDOW_FLAG_COUNTER_STAR   0x20
#define PO_BANK5_WINDOW_FLAG_RUSH           0x40
#define PO_BANK5_WINDOW_FLAG_PROVISIONAL    0x80

#define PO_BANK5_WINDOW_BODY_BANK           0x05
#define PO_BANK5_WINDOW_MATCHUP_HONDA2      0x20
#define PO_BANK5_WINDOW_MATCHUP_HONDA1      0x30
#define PO_BANK5_WINDOW_MATCHUP_TYSON       0x40

#define PO_BANK5_SIDE_80_TELL               0x01
#define PO_BANK5_SIDE_91_SPECIAL            0x02
#define PO_BANK5_SIDE_52_PENDING            0x04
#define PO_BANK5_SIDE_97_COUNTER            0x08
#define PO_BANK5_SIDE_UNPROVEN              0x10

#define PO_BANK5_EFFECT_HONDA_RUSH          0x20
#define PO_BANK5_EFFECT_TYSON_BLITZ         0x40

typedef struct
{
	u8 window_class;
	u8 source;
	u8 action;
	u8 flags;
	u8 duration;
	u8 confidence;
	u8 frame_code;
	u8 side_effects;
} PO_Bank5WindowState;

void PO_Bank5Window_Clear(PO_Bank5WindowState *state);
u8 PO_Bank5Window_IsActive(u8 body_bank, u8 matchup);
void PO_Bank5Window_Classify(u8 body_bank, u8 matchup, u8 frame_code, PO_FrameCommandVM *frame_vm, PO_Bank5WindowState *state);
