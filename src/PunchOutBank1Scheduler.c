#include <avr/pgmspace.h>
#include "PunchOutBank1Scheduler.h"

/* Generated from local Rev-A ROM by tools/generate_bank1_scheduler_data.py. */

static const u8 kHIPPOSchedulerRows[4][16] PROGMEM =
{
	{0x58,0x8D,0xC3,0x8D,0x00,0x14,0x72,0x38,0xFF,0xFF,0xC0,0x00,0x00,0x00,0x00,0x00},	/* row 0 */
	{0xC3,0x8D,0xC3,0x8D,0x00,0x14,0x72,0x38,0xFF,0xFF,0xC0,0x00,0x00,0x00,0x00,0x00},	/* row 1 */
	{0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00},	/* row 2 */
	{0xBB,0x8D,0xC4,0x8D,0x00,0x14,0x72,0x38,0xFF,0xFF,0xC0,0x00,0x00,0x00,0x00,0x00}	/* row 3 */
};

static const u8 (*GetRows(u8 matchup))[16]
{
	(void)matchup;
	return kHIPPOSchedulerRows;
}

u8 PO_Bank1SchedulerHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x01)
	{
		return 0;
	}
	return matchup == 0x00 ? 1 : 0;
}

u8 PO_Bank1SchedulerRead0500(u8 matchup, u8 offset)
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
	return pgm_read_byte(&rows[row][col]);
}

void PO_Bank1SchedulerCopyInitialRam(u8 matchup, u8 *ram, u16 ram_size)
{
	u8 row;
	u8 col;
	u8 offset;

	for(row = 0; row < PO_BANK1_SCHED_ROW_COUNT; row++)
	{
		offset = (u8)(row << 5);
		for(col = 0; col < PO_BANK1_SCHED_ROW_SIZE; col++)
		{
			if((u16)(PO_BANK1_SCHED_RAM_BASE + offset + col) < ram_size)
			{
				ram[PO_BANK1_SCHED_RAM_BASE + offset + col] = PO_Bank1SchedulerRead0500(matchup, (u8)(offset + col));
			}
		}
	}
}

u16 PO_Bank1SchedulerReadPointer(u8 matchup, u8 selected)
{
	u8 base;
	u8 pair;
	u8 lo;
	u8 hi;

	base = (u8)((selected & 0x06) << 4);
	pair = (u8)((selected & 0x01) << 1);
	lo = PO_Bank1SchedulerRead0500(matchup, (u8)(base + pair));
	hi = PO_Bank1SchedulerRead0500(matchup, (u8)(base + pair + 1));
	return (u16)lo | ((u16)hi << 8);
}
