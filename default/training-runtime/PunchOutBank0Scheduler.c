#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutBank0Scheduler.h"

/*
 * Generated/curated from the Rev-A ROM by tools/generate_bank0_scheduler_data.py.
 * These are the initial $0500 scheduler rows produced by the fixed-bank $B069
 * profile loader for bank-0 opponents.
 */

#define kGLASSSchedulerRows (*(const u8 (*)[4][16])0xc53)

#define kDON1SchedulerRows (*(const u8 (*)[4][16])0xc13)

#define kDON2SchedulerRows (*(const u8 (*)[4][16])0xbd3)

static const u8 (*GetRows(u8 matchup))[16]
{
	if(matchup == 0x10)
	{
		return kDON1SchedulerRows;
	}
	if(matchup == 0x20)
	{
		return kDON2SchedulerRows;
	}
	return kGLASSSchedulerRows;
}

u8 PO_Bank0SchedulerHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x00)
	{
		return 0;
	}
	return (matchup == 0x00 || matchup == 0x10 || matchup == 0x20) ? 1 : 0;
}

u8 PO_Bank0SchedulerRead0500(u8 matchup, u8 offset)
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

void PO_Bank0SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size)
{
	u8 row;
	u8 col;
	u8 offset;

	for(row = 0; row < PO_BANK0_SCHED_ROW_COUNT; row++)
	{
		offset = (u8)(row << 5);
		for(col = 0; col < PO_BANK0_SCHED_ROW_SIZE; col++)
		{
			if((u16)(PO_BANK0_SCHED_RAM_BASE + offset + col) < ram_size)
			{
				PO_PackedWrite(ram, PO_BANK0_SCHED_RAM_BASE + offset + col, PO_Bank0SchedulerRead0500(matchup, (u8)(offset + col)));
			}
		}
	}
}

u16 PO_Bank0SchedulerReadPointer(u8 matchup, u8 selected)
{
	u8 base;
	u8 pair;
	u8 lo;
	u8 hi;

	base = (u8)((selected & 0x06) << 4);
	pair = (u8)((selected & 0x01) << 1);
	lo = PO_Bank0SchedulerRead0500(matchup, (u8)(base + pair));
	hi = PO_Bank0SchedulerRead0500(matchup, (u8)(base + pair + 1));
	return (u16)lo | ((u16)hi << 8);
}
