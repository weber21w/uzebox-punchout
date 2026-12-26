#include "PlayableStorage.h"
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

#define kMatchInfo (*(const PO_MatchSelectInfo (*)[PO_MATCH_SELECT_MAX_RAW])0x68d2)

#define kDebugMatchOrder (*(const u8 (*)[24/sizeof(u8)])0x68ba)

u8 PO_MatchSelect_GetInfo(u8 raw_match, PO_MatchSelectInfo *dst)
{
	PO_MatchSelectInfo tmp;

	if(raw_match >= PO_MATCH_SELECT_MAX_RAW)
	{
		raw_match = PO_MATCH_RAM_GLASS_JOE;
	}

	PO_TableCopy(&tmp, &kMatchInfo[raw_match], sizeof(PO_MatchSelectInfo));
	if((tmp.flags & PO_MATCH_SELECT_FLAG_VALID) == 0)
	{
		PO_TableCopy(&tmp, &kMatchInfo[PO_MATCH_RAM_GLASS_JOE], sizeof(PO_MatchSelectInfo));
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
		cur = PO_TableByte(&kDebugMatchOrder[i]);
		if(cur == raw_match)
		{
			if((u8)(i + 1) >= count)
			{
				return PO_TableByte(&kDebugMatchOrder[0]);
			}
			return PO_TableByte(&kDebugMatchOrder[i + 1]);
		}
	}

	return PO_TableByte(&kDebugMatchOrder[0]);
}

static void RamWrite8(u8 *ram, u16 ram_size, u16 addr, u8 value)
{
	if(addr >= ram_size)
	{
		return;
	}
	PO_PackedWrite(ram, addr, value);
}

void PO_MatchSelect_ApplyRam(u8 *ram, u16 ram_size, u8 raw_match, const PO_MatchSelectInfo *info)
{
	RamWrite8(ram, ram_size, PO_RAMMAP_CURRENT_MATCH, raw_match);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_ROM_BANK, info->body_bank);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_MATCHUP_PART, info->matchup);
	RamWrite8(ram, ram_size, PO_RAMMAP_PASSWORD_USED, info->password_used);
	RamWrite8(ram, ram_size, PO_RAMMAP_ANOTHER_WORLD_CIRCUIT_FLAG, info->another_world_flag);
}
