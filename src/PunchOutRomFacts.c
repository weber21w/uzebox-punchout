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
static const PO_RomOpponentHeader kRomOpponentHeaders[] PROGMEM =
{
	/* bank rec    ptr0    ptr1    ptr2    ptr3    ptr4 */
	{0x00, 0x00, 0x8030, 0x8AEF, 0x8B23, 0x92B6, 0x9316},	/* Glass Joe */
	{0x02, 0x00, 0x8020, 0x89CD, 0x8A01, 0x9223, 0x9263},	/* Von Kaiser */
	{0x05, 0x30, 0x8056, 0x8D1D, 0x8D59, 0x97C9, 0x9B38},	/* Piston Honda 1 */
	{0x00, 0x10, 0x8036, 0x8B27, 0x8B5B, 0x92D6, 0x94C3},	/* Don Flamenco 1 */
	{0x01, 0x00, 0x8010, 0x871B, 0x8751, 0x8C2E, 0x8C4E},	/* King Hippo */
	{0x02, 0x10, 0x8026, 0x8A05, 0x8A39, 0x9243, 0x93C9},	/* Great Tiger */
	{0x03, 0x30, 0x8040, 0x8D1A, 0x8D50, 0x9817, 0x98D7},	/* Bald Bull 1 */
	{0x05, 0x20, 0x8056, 0x8D1D, 0x8D59, 0x97E9, 0x9AD8},	/* Piston Honda 2 */
	{0x04, 0x10, 0x8046, 0x8EA6, 0x8EDC, 0x9858, 0x9A4C},	/* Soda Popinski */
	{0x03, 0x20, 0x8040, 0x8D54, 0x8D8A, 0x9837, 0x9937},	/* Bald Bull 2 */
	{0x00, 0x20, 0x8036, 0x8B27, 0x8B5B, 0x92F6, 0x9523},	/* Don Flamenco 2 */
	{0x03, 0x10, 0x8046, 0x8D8E, 0x8DCE, 0x9857, 0x9CF5},	/* Mr. Sandman */
	{0x04, 0x30, 0x8040, 0x8E6A, 0x8EA2, 0x9838, 0x9878},	/* Super Macho Man */
	{0x05, 0x40, 0x8050, 0x8CDD, 0x8D19, 0x97A9, 0x9809},	/* Mike Tyson */
	{0x03, 0x00, 0x8040, 0x8D1A, 0x8D50, 0x97F7, 0x9877},	/* Bald Bull demo/attract */
};

static const u8 kRomOpponentHeaderCount = sizeof(kRomOpponentHeaders) / sizeof(kRomOpponentHeaders[0]);

void PO_GetRomOpponentHeader(u8 match_id, PO_RomOpponentHeader *dst)
{
	PO_MatchSelectInfo info;

	PO_MatchSelect_GetInfo(match_id, &info);
	if(PO_GetRomOpponentHeaderForSelect(info.body_bank, info.matchup, dst) == 0)
	{
		memcpy_P(dst, &kRomOpponentHeaders[0], sizeof(PO_RomOpponentHeader));
	}
}

u8 PO_GetRomOpponentHeaderForSelect(u8 body_bank, u8 matchup, PO_RomOpponentHeader *dst)
{
	u8 i;
	PO_RomOpponentHeader tmp;

	for(i = 0; i < kRomOpponentHeaderCount; i++)
	{
		memcpy_P(&tmp, &kRomOpponentHeaders[i], sizeof(PO_RomOpponentHeader));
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
