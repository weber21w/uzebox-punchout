#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutBank5Scheduler.h"

/* Generated from local Rev-A ROM by tools/generate_bank5_scheduler_data.py. */

#define kHONDA2SchedulerRows (*(const u8 (*)[4][16])0x4da8)

#define kHONDA1SchedulerRows (*(const u8 (*)[4][16])0x4d68)

#define kTYSONSchedulerRows (*(const u8 (*)[4][16])0x4d28)

static const u8 (*GetRows(u8 matchup))[16]
{
	switch(matchup)
	{
		case 0x40: return kTYSONSchedulerRows;
		case 0x30: return kHONDA1SchedulerRows;
		case 0x20:
		default: return kHONDA2SchedulerRows;
	}
}

u8 PO_Bank5SchedulerHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x05)
	{
		return 0;
	}
	return (matchup == 0x20 || matchup == 0x30 || matchup == 0x40) ? 1 : 0;
}

u8 PO_Bank5SchedulerRead0500(u8 matchup, u8 offset)
{
	const u8 (*rows)[16];
	u8 row;
	u8 col;

	row = 0xFF;
	if(offset < 0x10)
	{
		row = 0;
		col = offset;
	}
	else if(offset >= 0x20 && offset < 0x30)
	{
		row = 1;
		col = offset - 0x20;
	}
	else if(offset >= 0x40 && offset < 0x50)
	{
		row = 2;
		col = offset - 0x40;
	}
	else if(offset >= 0x60 && offset < 0x70)
	{
		row = 3;
		col = offset - 0x60;
	}
	else
	{
		return 0;
	}

	rows = GetRows(matchup);
	return PO_TableByte(&rows[row][col]);
}

void PO_Bank5SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size)
{
	u8 row;
	u8 col;
	u8 offset;

	for(row = 0; row < PO_BANK5_SCHED_ROW_COUNT; row++)
	{
		offset = (u8)(row << 5);
		for(col = 0; col < PO_BANK5_SCHED_ROW_SIZE; col++)
		{
			if((u16)(PO_BANK5_SCHED_RAM_BASE + offset + col) < ram_size)
			{
				PO_PackedWrite(ram, PO_BANK5_SCHED_RAM_BASE + offset + col, PO_Bank5SchedulerRead0500(matchup, (u8)(offset + col)));
			}
		}
	}
}

u16 PO_Bank5SchedulerReadPointer(u8 matchup, u8 selected)
{
	u8 base;
	u8 pair;
	u8 lo;
	u8 hi;

	base = (u8)((selected & 0x06) << 4);
	pair = (u8)((selected & 0x01) << 1);
	lo = PO_Bank5SchedulerRead0500(matchup, (u8)(base + pair));
	hi = PO_Bank5SchedulerRead0500(matchup, (u8)(base + pair + 1));
	return (u16)lo | ((u16)hi << 8);
}
