#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutBank3Scheduler.h"

/* Generated from local Rev-A ROM by tools/generate_bank3_scheduler_data.py. */

#define kBULL_DEMOSchedulerRows (*(const u8 (*)[4][16])0x2ffd)

#define kSANDMANSchedulerRows (*(const u8 (*)[4][16])0x2fbd)

#define kBULL2SchedulerRows (*(const u8 (*)[4][16])0x2f7d)

#define kBULL1SchedulerRows (*(const u8 (*)[4][16])0x2f3d)

static const u8 (*GetRows(u8 matchup))[16]
{
	switch(matchup)
	{
		case 0x10: return kSANDMANSchedulerRows;
		case 0x20: return kBULL2SchedulerRows;
		case 0x30: return kBULL1SchedulerRows;
		case 0x00:
		default: return kBULL_DEMOSchedulerRows;
	}
}

u8 PO_Bank3SchedulerHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x03)
	{
		return 0;
	}
	return (matchup == 0x00 || matchup == 0x10 || matchup == 0x20 || matchup == 0x30) ? 1 : 0;
}

u8 PO_Bank3SchedulerRead0500(u8 matchup, u8 offset)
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

void PO_Bank3SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size)
{
	u8 row;
	u8 col;
	u8 offset;

	for(row = 0; row < PO_BANK3_SCHED_ROW_COUNT; row++)
	{
		offset = (u8)(row << 5);
		for(col = 0; col < PO_BANK3_SCHED_ROW_SIZE; col++)
		{
			if((u16)(PO_BANK3_SCHED_RAM_BASE + offset + col) < ram_size)
			{
				PO_PackedWrite(ram, PO_BANK3_SCHED_RAM_BASE + offset + col, PO_Bank3SchedulerRead0500(matchup, (u8)(offset + col)));
			}
		}
	}
}

u16 PO_Bank3SchedulerReadPointer(u8 matchup, u8 selected)
{
	u8 base;
	u8 pair;
	u8 lo;
	u8 hi;

	base = (u8)((selected & 0x06) << 4);
	pair = (u8)((selected & 0x01) << 1);
	lo = PO_Bank3SchedulerRead0500(matchup, (u8)(base + pair));
	hi = PO_Bank3SchedulerRead0500(matchup, (u8)(base + pair + 1));
	return (u16)lo | ((u16)hi << 8);
}
