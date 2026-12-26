#pragma once

#include <uzebox.h>
#include "PunchOutCore.h"

typedef struct
{
	u8 prg_bank8;
	u8 record_offset;
	u16 ptr0;
	u16 ptr1;
	u16 ptr2;
	u16 ptr3;
	u16 ptr4;
} PO_RomOpponentHeader;

void PO_GetRomOpponentHeader(u8 match_id, PO_RomOpponentHeader *dst);
u8 PO_GetRomOpponentHeaderForSelect(u8 body_bank, u8 matchup, PO_RomOpponentHeader *dst);
void PO_LoadRomOpponentHeader(PunchOutCore *po);
