#pragma once

#include <uzebox.h>
#include "PunchOutFrameCommandVM.h"

#define PO_BANK4_FRAMECMD_MAX_TRIGGER_STEPS 16
#define PO_BANK4_FRAMECMD_STATUS_NONE       0
#define PO_BANK4_FRAMECMD_STATUS_PROVEN     1
#define PO_BANK4_FRAMECMD_STATUS_UNPROVEN   2
#define PO_BANK4_FRAMECMD_STATUS_MISSING    3

u8 PO_Bank4FrameCommandsHasData(u8 body_bank, u8 matchup);
u8 PO_Bank4FrameCommandsIsProvenCode(u8 matchup, u8 frame_code);
u8 PO_Bank4FrameCommandsPointerStatus(u8 matchup, u8 frame_code);
u16 PO_Bank4FrameCommandsLookupPointer(u8 matchup, u8 frame_code);
u8 PO_Bank4FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
u8 PO_Bank4FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size);
u8 PO_Bank4FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
