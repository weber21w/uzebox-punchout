#pragma once

#include <uzebox.h>

#define PO_BANK4_SCHED_RAM_BASE 0x0500
#define PO_BANK4_SCHED_ROW_COUNT 4
#define PO_BANK4_SCHED_ROW_SIZE 16

u8 PO_Bank4SchedulerHasData(u8 body_bank, u8 matchup);
u8 PO_Bank4SchedulerRead0500(u8 matchup, u8 offset);
void PO_Bank4SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size);
u16 PO_Bank4SchedulerReadPointer(u8 matchup, u8 selected);
