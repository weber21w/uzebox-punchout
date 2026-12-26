#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutRomFacts.h"
#include "PunchOutMatchSelect.h"

/*
 * Factual metadata from the local Rev-A ROM opponent records.
 *
 * This does not contain extracted gameplay code or large ROM tables. Each row is
 * the 16-byte opponent header reduced to bank/record offset plus the five
 * non-zero 16-bit pointers. These pointers are anchors for later transliteration.
 */
#define kRomOpponentHeaders (*(const PO_RomOpponentHeader (*)[180/sizeof(PO_RomOpponentHeader)])0x71ac)

static const u8 kRomOpponentHeaderCount = sizeof(kRomOpponentHeaders) / sizeof(kRomOpponentHeaders[0]);

void PO_GetRomOpponentHeader(u8 match_id, PO_RomOpponentHeader *dst)
{
	PO_MatchSelectInfo info;

	PO_MatchSelect_GetInfo(match_id, &info);
	if(PO_GetRomOpponentHeaderForSelect(info.body_bank, info.matchup, dst) == 0)
	{
		PO_TableCopy(dst, &kRomOpponentHeaders[0], sizeof(PO_RomOpponentHeader));
	}
}

u8 PO_GetRomOpponentHeaderForSelect(u8 body_bank, u8 matchup, PO_RomOpponentHeader *dst)
{
	u8 i;
	PO_RomOpponentHeader tmp;

	for(i = 0; i < kRomOpponentHeaderCount; i++)
	{
		PO_TableCopy(&tmp, &kRomOpponentHeaders[i], sizeof(PO_RomOpponentHeader));
		if(tmp.prg_bank8 == body_bank && tmp.record_offset == matchup)
		{
			*dst = tmp;
			return 1;
		}
	}

	return 0;
}

void PO_LoadRomOpponentHeader(PunchOutCore *po)
{
	PO_RomOpponentHeader hdr;

	if(PO_GetRomOpponentHeaderForSelect(po->opponent_body_bank, po->opponent_matchup, &hdr) == 0)
	{
		PO_GetRomOpponentHeader(PO_MATCH_GLASS_JOE, &hdr);
	}

	po->opponent_rom_bank = hdr.prg_bank8;
	po->opponent_rom_record = hdr.record_offset;
	po->opponent_rom_ptr0 = hdr.ptr0;
	po->opponent_rom_ptr1 = hdr.ptr1;
	po->opponent_rom_ptr2 = hdr.ptr2;
	po->opponent_rom_ptr3 = hdr.ptr3;
	po->opponent_rom_ptr4 = hdr.ptr4;
}
