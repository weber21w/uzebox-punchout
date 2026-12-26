#pragma once

#include <uzebox.h>

#define PO_BANK5_SCHED_RAM_BASE 0x0500
#define PO_BANK5_SCHED_ROW_COUNT 4
#define PO_BANK5_SCHED_ROW_SIZE 16

u8 PO_Bank5SchedulerHasData(u8 body_bank, u8 matchup);
u8 PO_Bank5SchedulerRead0500(u8 matchup, u8 offset);
void PO_Bank5SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size);
u16 PO_Bank5SchedulerReadPointer(u8 matchup, u8 selected);
