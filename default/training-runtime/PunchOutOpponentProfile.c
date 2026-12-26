#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutOpponentProfile.h"
#include "PunchOutCore.h"

#define ROW(id, bank, part, canon, script, flags, level, diff) \
	{id, bank, part, canon, script, flags, level, diff}

#define kOpponentProfiles (*(const PO_OpponentProfileInfo (*)[120/sizeof(PO_OpponentProfileInfo)])0x6980)

void PO_OpponentProfile_GetInfo(u8 body_bank, u8 matchup, u8 canonical_match, PO_OpponentProfileInfo *dst)
{
	u8 i;
	PO_OpponentProfileInfo tmp;

	for(i = 0; i < (u8)(sizeof(kOpponentProfiles) / sizeof(kOpponentProfiles[0])); i++)
	{
		PO_TableCopy(&tmp, &kOpponentProfiles[i], sizeof(PO_OpponentProfileInfo));
		if(tmp.body_bank == body_bank && tmp.matchup == matchup)
		{
			*dst = tmp;
			return;
		}
	}

	dst->profile_id = PO_OPP_PROFILE_UNKNOWN;
	dst->body_bank = body_bank;
	dst->matchup = matchup;
	dst->canonical_match = canonical_match;
	dst->script_id = PO_OPP_PROFILE_SCRIPT_LIGHT;
	dst->flags = PO_OPP_PROFILE_FLAG_SCAFFOLD;
	dst->decoded_level = PO_OPP_PROFILE_LEVEL_NONE;
	dst->difficulty = 0;
}

u8 PO_OpponentProfile_IsBank0Decoded(const PO_OpponentProfileInfo *info)
{
	return (info->flags & PO_OPP_PROFILE_FLAG_BANK0_DECODED) != 0 ? 1 : 0;
}


u8 PO_OpponentProfile_IsBank2Decoded(const PO_OpponentProfileInfo *info)
{
	return (info->flags & PO_OPP_PROFILE_FLAG_BANK2_DECODED) != 0 ? 1 : 0;
}


u8 PO_OpponentProfile_IsBank1Decoded(const PO_OpponentProfileInfo *info)
{
	return (info->flags & PO_OPP_PROFILE_FLAG_BANK1_DECODED) != 0 ? 1 : 0;
}


u8 PO_OpponentProfile_IsBank3Decoded(const PO_OpponentProfileInfo *info)
{
	return info->decoded_level == PO_OPP_PROFILE_LEVEL_BANK3_VM ? 1 : 0;
}


u8 PO_OpponentProfile_IsBank4Decoded(const PO_OpponentProfileInfo *info)
{
	return info->decoded_level == PO_OPP_PROFILE_LEVEL_BANK4_VM ? 1 : 0;
}


u8 PO_OpponentProfile_IsBank5Decoded(const PO_OpponentProfileInfo *info)
{
	return info->decoded_level == PO_OPP_PROFILE_LEVEL_BANK5_VM ? 1 : 0;
}
