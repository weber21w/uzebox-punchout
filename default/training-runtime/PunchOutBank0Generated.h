#pragma once

#include <uzebox.h>
#include "PunchOutOpponents.h"

#define PO_BANK0_GROUP_COUNT	8

#define PO_BANK0_CMD_CLASS_UNKNOWN	0
#define PO_BANK0_CMD_CLASS_ATTACK	1
#define PO_BANK0_CMD_CLASS_TELL		2
#define PO_BANK0_CMD_CLASS_RECOVER	3
#define PO_BANK0_CMD_CLASS_OPEN		4

typedef struct
{
	u8 op;
	u8 a;
	u8 b;
	u8 c;
} PO_Bank0CommandGroup;

typedef struct
{
	u8 cmd_class;
	u8 family;
	u8 phase_marker;
	u8 duration;
	u8 action;
	u8 flags;
	u8 next_index;
} PO_Bank0DecodedCommand;

u8 PO_Bank0HasGeneratedData(u8 body_bank, u8 matchup);
void PO_Bank0GetCommandGroup(u8 matchup, u8 index, PO_Bank0CommandGroup *dst);
void PO_Bank0DecodeCommand(u8 matchup, u8 index, PO_Bank0CommandGroup *group, PO_Bank0DecodedCommand *decoded);
void PO_Bank0BuildEvent(u8 matchup, u8 index, PO_Bank0CommandGroup *group, PO_OpponentEvent *event);
