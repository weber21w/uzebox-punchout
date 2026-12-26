#pragma once

#include <uzebox.h>
#include "PunchOutCore.h"

typedef struct
{
	u8 body_bank;
	u8 matchup;
} PO_OpponentSelect;

void PO_GetOpponentSelect(u8 match_id, PO_OpponentSelect *dst);
const char *PO_GetOpponentName(u8 match_id);
