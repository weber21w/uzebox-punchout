#pragma once

#include <uzebox.h>

#define PO_BANK0_SCHED_RAM_BASE		0x0500
#define PO_BANK0_SCHED_ROW_COUNT		4
#define PO_BANK0_SCHED_ROW_SIZE		16

u8 PO_Bank0SchedulerHasData(u8 body_bank, u8 matchup);
void PO_Bank0SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size);
u8 PO_Bank0SchedulerRead0500(u8 matchup, u8 offset);
u16 PO_Bank0SchedulerReadPointer(u8 matchup, u8 selected);
