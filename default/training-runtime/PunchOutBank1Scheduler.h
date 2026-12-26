#pragma once

#include <uzebox.h>

#define PO_BANK1_SCHED_RAM_BASE 0x0500
#define PO_BANK1_SCHED_ROW_COUNT 4
#define PO_BANK1_SCHED_ROW_SIZE 16

u8 PO_Bank1SchedulerHasData(u8 body_bank, u8 matchup);
u8 PO_Bank1SchedulerRead0500(u8 matchup, u8 offset);
void PO_Bank1SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size);
u16 PO_Bank1SchedulerReadPointer(u8 matchup, u8 selected);
