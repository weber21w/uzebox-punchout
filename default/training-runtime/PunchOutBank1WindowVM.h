#pragma once

#include <uzebox.h>

#define PO_BANK1_WINDOW_CLASS_NONE          0
#define PO_BANK1_WINDOW_CLASS_GUARDED       1
#define PO_BANK1_WINDOW_CLASS_MOUTH_OPEN    2
#define PO_BANK1_WINDOW_CLASS_BELLY_OPEN    3
#define PO_BANK1_WINDOW_CLASS_ATTACK        4
#define PO_BANK1_WINDOW_CLASS_RECOVER       5
#define PO_BANK1_WINDOW_CLASS_UNKNOWN       6

#define PO_BANK1_WINDOW_SOURCE_NONE         0
#define PO_BANK1_WINDOW_SOURCE_FRAME_CODE   1
#define PO_BANK1_WINDOW_SOURCE_BELLY_TIMER  2
#define PO_BANK1_WINDOW_SOURCE_PATTERN_CLASS 3

#define PO_BANK1_WINDOW_ACTION_IDLE         0
#define PO_BANK1_WINDOW_ACTION_TELL         1
#define PO_BANK1_WINDOW_ACTION_JAB_LEFT     2
#define PO_BANK1_WINDOW_ACTION_JAB_RIGHT    3
#define PO_BANK1_WINDOW_ACTION_HOOK_LEFT    4
#define PO_BANK1_WINDOW_ACTION_HOOK_RIGHT   5
#define PO_BANK1_WINDOW_ACTION_UPPERCUT     6
#define PO_BANK1_WINDOW_ACTION_SPECIAL      9

#define PO_BANK1_WINDOW_FLAG_CAN_BE_HIT     0x01
#define PO_BANK1_WINDOW_FLAG_CAN_HIT_MAC    0x02
#define PO_BANK1_WINDOW_FLAG_MAJOR_TELL     0x04
#define PO_BANK1_WINDOW_FLAG_BODY_OPEN      0x08
#define PO_BANK1_WINDOW_FLAG_HEAD_OPEN      0x10
#define PO_BANK1_WINDOW_FLAG_COUNTER_STAR   0x20
#define PO_BANK1_WINDOW_FLAG_HIPPO_RULE     0x40
#define PO_BANK1_WINDOW_FLAG_PROVISIONAL    0x80

#define PO_BANK1_WINDOW_MATCHUP_HIPPO       0x00
#define PO_BANK1_WINDOW_BODY_BANK           0x01

typedef struct
{
	u8 window_class;
	u8 source;
	u8 action;
	u8 flags;
	u8 duration;
	u8 confidence;
	u8 frame_code;
	u8 belly_timer;
	u8 pattern_class;
} PO_Bank1WindowState;

void PO_Bank1Window_Clear(PO_Bank1WindowState *state);
u8 PO_Bank1Window_IsActive(u8 body_bank, u8 matchup);
void PO_Bank1Window_Classify(u8 body_bank, u8 matchup, u8 frame_code, u8 belly_timer, u8 pattern_class, PO_Bank1WindowState *state);
