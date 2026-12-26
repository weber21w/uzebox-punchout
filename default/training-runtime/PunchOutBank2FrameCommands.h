#pragma once

#include <uzebox.h>
#include "PunchOutFrameCommandVM.h"

#define PO_BANK2_FRAMECMD_MAX_TRIGGER_STEPS 16
#define PO_BANK2_FRAMECMD_STATUS_NONE       0
#define PO_BANK2_FRAMECMD_STATUS_PROVEN     1
#define PO_BANK2_FRAMECMD_STATUS_UNPROVEN   2
#define PO_BANK2_FRAMECMD_STATUS_MISSING    3

u8 PO_Bank2FrameCommandsHasData(u8 body_bank, u8 matchup);
u8 PO_Bank2FrameCommandsIsProvenCode(u8 matchup, u8 frame_code);
u8 PO_Bank2FrameCommandsPointerStatus(u8 matchup, u8 frame_code);
u16 PO_Bank2FrameCommandsLookupPointer(u8 matchup, u8 frame_code);
u8 PO_Bank2FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
u8 PO_Bank2FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size);
u8 PO_Bank2FrameCommandsRunTrigger(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size);
