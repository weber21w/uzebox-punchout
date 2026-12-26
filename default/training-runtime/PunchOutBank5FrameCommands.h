#pragma once

#include <uzebox.h>
#include "PunchOutFrameCommandVM.h"

#define PO_BANK5_FRAMECMD_MAX_TRIGGER_STEPS 16
#define PO_BANK5_FRAMECMD_STATUS_NONE       0
#define PO_BANK5_FRAMECMD_STATUS_PROVEN     1
#define PO_BANK5_FRAMECMD_STATUS_UNPROVEN   2
#define PO_BANK5_FRAMECMD_STATUS_MISSING    3

u8 PO_Bank5FrameCommandsHasData(u8 body_bank, u8 matchup);
u8 PO_Bank5FrameCommandsIsProvenCode(u8 matchup, u8 frame_code);
u8 PO_Bank5FrameCommandsPointerStatus(u8 matchup, u8 frame_code);
u16 PO_Bank5FrameCommandsLookupPointer(u8 matchup, u8 frame_code);
u8 PO_Bank5FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
u8 PO_Bank5FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size);
u8 PO_Bank5FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
