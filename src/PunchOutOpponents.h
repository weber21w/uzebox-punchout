#pragma once

#include <uzebox.h>
#include "PunchOutCore.h"

#define PO_OPP_EVENT_NEXT_AUTO		0xFF

#define PO_OPP_FLAG_CAN_BE_HIT		0x01
#define PO_OPP_FLAG_CAN_HIT_MAC		0x02
#define PO_OPP_FLAG_MAJOR_TELL		0x04
#define PO_OPP_FLAG_BODY_OPEN		0x08
#define PO_OPP_FLAG_HEAD_OPEN		0x10
#define PO_OPP_FLAG_COUNTER_STAR		0x20
#define PO_OPP_FLAG_BANK0_PROFILE	0x80
#define PO_OPP_FLAG_ROM_DERIVED	0x40

#define PO_OPP_PHASE_IDLE			0
#define PO_OPP_PHASE_TELL			1
#define PO_OPP_PHASE_ATTACK			2
#define PO_OPP_PHASE_RECOVER			3
#define PO_OPP_PHASE_STUN			4
#define PO_OPP_PHASE_KNOCKDOWN		5

typedef struct
{
	u8 action;
	u8 duration;
	u8 flags;
	u8 next_index;
} PO_OpponentEvent;

void PO_OpponentStart(PunchOutCore *po);
void PO_OpponentFrame(PunchOutCore *po);
void PO_OpponentApplyFrameCommandWindows(PunchOutCore *po);
u8 PO_OpponentCurrentFlags(PunchOutCore *po);

#if PO_ROM_MAC_MOTION
void PO_OpponentSelectPattern(PunchOutCore *po);
#endif
