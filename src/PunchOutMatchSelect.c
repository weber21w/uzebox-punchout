#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutMatchSelect.h"
#include "PunchOutCore.h"

#define F_VALID     PO_MATCH_SELECT_FLAG_VALID
#define F_STD       PO_MATCH_SELECT_FLAG_STANDARD
#define F_DEMO      PO_MATCH_SELECT_FLAG_DEMO
#define F_ANOTHER   PO_MATCH_SELECT_FLAG_ANOTHER_WORLD

#define ROW(canon, bank, part, pass, another, flags) {canon, bank, part, pass, another, flags}
#define ROW_INVALID ROW(PO_MATCH_GLASS_JOE, 0x00, 0x00, 0x00, 0x00, 0x00)

static const PO_MatchSelectInfo kMatchInfo[PO_MATCH_SELECT_MAX_RAW] PROGMEM =
{
	/* $00-$0D normal game order. */
	ROW(PO_MATCH_GLASS_JOE,       0x00, 0x00, 0x00, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_VON_KAISER,      0x02, 0x00, 0x00, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_PISTON_HONDA_1,  0x05, 0x30, 0x00, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_DON_FLAMENCO_1,  0x00, 0x10, 0x01, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_KING_HIPPO,      0x01, 0x00, 0x01, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_GREAT_TIGER,     0x02, 0x10, 0x01, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_BALD_BULL_1,     0x03, 0x30, 0x01, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_PISTON_HONDA_2,  0x05, 0x20, 0x02, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_SODA_POPINSKI,   0x04, 0x10, 0x02, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_BALD_BULL_2,     0x03, 0x20, 0x02, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_DON_FLAMENCO_2,  0x00, 0x20, 0x02, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_MR_SANDMAN,      0x03, 0x10, 0x02, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_SUPER_MACHO_MAN, 0x04, 0x30, 0x03, 0x00, F_VALID | F_STD),
	ROW(PO_MATCH_MIKE_TYSON,      0x05, 0x40, 0x05, 0x00, F_VALID | F_STD),

	/* $0E-$12 are deliberately out of range in the original RAM map. */
	ROW_INVALID,
	ROW_INVALID,
	ROW_INVALID,
	ROW_INVALID,
	ROW_INVALID,

	/* $13 is attract/demo Bald Bull.  It uses the bank-3, part-$00 record. */
	ROW(PO_MATCH_BALD_BULL_1,     0x03, 0x00, 0x00, 0x00, F_VALID | F_DEMO),

	/* $14-$1C Another World Circuit.  These reuse existing opponent logic/body
	 * records, but require $013E nonzero so the circuit label is not glitched.
	 */
	ROW(PO_MATCH_KING_HIPPO,      0x01, 0x00, 0x04, 0x01, F_VALID | F_ANOTHER),
	ROW(PO_MATCH_GREAT_TIGER,     0x02, 0x10, 0x04, 0x01, F_VALID | F_ANOTHER),
	ROW(PO_MATCH_PISTON_HONDA_2,  0x05, 0x20, 0x04, 0x01, F_VALID | F_ANOTHER),
	ROW(PO_MATCH_SODA_POPINSKI,   0x04, 0x10, 0x04, 0x01, F_VALID | F_ANOTHER),
	ROW(PO_MATCH_BALD_BULL_2,     0x03, 0x20, 0x04, 0x01, F_VALID | F_ANOTHER),
	ROW(PO_MATCH_DON_FLAMENCO_2,  0x00, 0x20, 0x04, 0x01, F_VALID | F_ANOTHER),
	ROW(PO_MATCH_MR_SANDMAN,      0x03, 0x10, 0x04, 0x01, F_VALID | F_ANOTHER),
	ROW(PO_MATCH_SUPER_MACHO_MAN, 0x04, 0x30, 0x04, 0x01, F_VALID | F_ANOTHER),
	ROW(PO_MATCH_MIKE_TYSON,      0x05, 0x40, 0x04, 0x01, F_VALID | F_ANOTHER),
};

static const u8 kDebugMatchOrder[] PROGMEM =
{
	0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06,
	0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D,
	0x13,
	0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x1B, 0x1C,
};

u8 PO_MatchSelect_GetInfo(u8 raw_match, PO_MatchSelectInfo *dst)
{
	PO_MatchSelectInfo tmp;

	if(raw_match >= PO_MATCH_SELECT_MAX_RAW)
	{
		raw_match = PO_MATCH_RAM_GLASS_JOE;
	}

	memcpy_P(&tmp, &kMatchInfo[raw_match], sizeof(PO_MatchSelectInfo));
	if((tmp.flags & PO_MATCH_SELECT_FLAG_VALID) == 0)
	{
		memcpy_P(&tmp, &kMatchInfo[PO_MATCH_RAM_GLASS_JOE], sizeof(PO_MatchSelectInfo));
		raw_match = PO_MATCH_RAM_GLASS_JOE;
	}

	*dst = tmp;
	return raw_match;
}

u8 PO_MatchSelect_RawToCanonical(u8 raw_match)
{
	PO_MatchSelectInfo info;

	PO_MatchSelect_GetInfo(raw_match, &info);
	return info.canonical_match;
}

u8 PO_MatchSelect_NextDebugMatch(u8 raw_match)
{
	u8 i;
	u8 count;
	u8 cur;

	count = sizeof(kDebugMatchOrder) / sizeof(kDebugMatchOrder[0]);
	for(i = 0; i < count; i++)
	{
		cur = pgm_read_byte(&kDebugMatchOrder[i]);
		if(cur == raw_match)
		{
			if((u8)(i + 1) >= count)
			{
				return pgm_read_byte(&kDebugMatchOrder[0]);
			}
			return pgm_read_byte(&kDebugMatchOrder[i + 1]);
		}
	}

	return pgm_read_byte(&kDebugMatchOrder[0]);
}

static void RamWrite8(u8 *ram, u16 ram_size, u16 addr, u8 value)
{
	if(addr >= ram_size)
	{
		return;
	}
	ram[addr] = value;
}

void PO_MatchSelect_ApplyRam(u8 *ram, u16 ram_size, u8 raw_match, const PO_MatchSelectInfo *info)
{
	RamWrite8(ram, ram_size, PO_RAMMAP_CURRENT_MATCH, raw_match);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_ROM_BANK, info->body_bank);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_MATCHUP_PART, info->matchup);
	RamWrite8(ram, ram_size, PO_RAMMAP_PASSWORD_USED, info->password_used);
	RamWrite8(ram, ram_size, PO_RAMMAP_ANOTHER_WORLD_CIRCUIT_FLAG, info->another_world_flag);
}
