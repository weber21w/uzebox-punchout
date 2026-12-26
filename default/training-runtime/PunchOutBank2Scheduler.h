#pragma once

#include <uzebox.h>

#define PO_BANK2_SCHED_RAM_BASE		0x0500
#define PO_BANK2_SCHED_ROW_COUNT		4
#define PO_BANK2_SCHED_ROW_SIZE		16

u8 PO_Bank2SchedulerHasData(u8 body_bank, u8 matchup);
void PO_Bank2SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size);
u8 PO_Bank2SchedulerRead0500(u8 matchup, u8 offset);
u16 PO_Bank2SchedulerReadPointer(u8 matchup, u8 selected);
