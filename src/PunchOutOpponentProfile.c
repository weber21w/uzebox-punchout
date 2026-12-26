#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutOpponentProfile.h"
#include "PunchOutCore.h"

#define ROW(id, bank, part, canon, script, flags, level, diff) \
	{id, bank, part, canon, script, flags, level, diff}

static const PO_OpponentProfileInfo kOpponentProfiles[] PROGMEM =
{
	/* Bank 0: currently decoded farthest through selector/pattern/frame-command VM. */
	ROW(PO_OPP_PROFILE_GLASS_JOE,       0x00, 0x00, PO_MATCH_GLASS_JOE,
		PO_OPP_PROFILE_SCRIPT_BANK0_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_BANK0_DECODED,
		PO_OPP_PROFILE_LEVEL_BANK0_VM, 0x01),
	ROW(PO_OPP_PROFILE_DON_FLAMENCO_1, 0x00, 0x10, PO_MATCH_DON_FLAMENCO_1,
		PO_OPP_PROFILE_SCRIPT_BANK0_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_BANK0_DECODED,
		PO_OPP_PROFILE_LEVEL_BANK0_VM, 0x04),
	ROW(PO_OPP_PROFILE_DON_FLAMENCO_2, 0x00, 0x20, PO_MATCH_DON_FLAMENCO_2,
		PO_OPP_PROFILE_SCRIPT_BANK0_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_BANK0_DECODED | PO_OPP_PROFILE_FLAG_SECOND_VERSION,
		PO_OPP_PROFILE_LEVEL_BANK0_VM, 0x06),

	/* Bank 1: scheduler/stream path is now ROM-derived; Hippo-specific contact/window rules are still provisional. */
	ROW(PO_OPP_PROFILE_KING_HIPPO,      0x01, 0x00, PO_MATCH_KING_HIPPO,
		PO_OPP_PROFILE_SCRIPT_BANK1_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_BANK1_DECODED | PO_OPP_PROFILE_FLAG_SPECIAL,
		PO_OPP_PROFILE_LEVEL_BANK1_VM, 0x04),

	/* Banks 2: scheduler/stream/frame-command/contact paths are partly decoded. */

	ROW(PO_OPP_PROFILE_VON_KAISER,      0x02, 0x00, PO_MATCH_VON_KAISER,
		PO_OPP_PROFILE_SCRIPT_BANK2_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_BANK2_DECODED,
		PO_OPP_PROFILE_LEVEL_BANK2_VM, 0x02),
	ROW(PO_OPP_PROFILE_GREAT_TIGER,     0x02, 0x10, PO_MATCH_GREAT_TIGER,
		PO_OPP_PROFILE_SCRIPT_BANK2_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_BANK2_DECODED | PO_OPP_PROFILE_FLAG_SPECIAL,
		PO_OPP_PROFILE_LEVEL_BANK2_VM, 0x05),

	ROW(PO_OPP_PROFILE_BALD_BULL_DEMO,  0x03, 0x00, PO_MATCH_BALD_BULL_1,
		PO_OPP_PROFILE_SCRIPT_BANK3_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_DEMO,
		PO_OPP_PROFILE_LEVEL_BANK3_VM, 0x05),
	ROW(PO_OPP_PROFILE_MR_SANDMAN,      0x03, 0x10, PO_MATCH_MR_SANDMAN,
		PO_OPP_PROFILE_SCRIPT_BANK3_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_SPECIAL,
		PO_OPP_PROFILE_LEVEL_BANK3_VM, 0x08),
	ROW(PO_OPP_PROFILE_BALD_BULL_2,     0x03, 0x20, PO_MATCH_BALD_BULL_2,
		PO_OPP_PROFILE_SCRIPT_BANK3_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_SECOND_VERSION,
		PO_OPP_PROFILE_LEVEL_BANK3_VM, 0x07),
	ROW(PO_OPP_PROFILE_BALD_BULL_1,     0x03, 0x30, PO_MATCH_BALD_BULL_1,
		PO_OPP_PROFILE_SCRIPT_BANK3_VM, PO_OPP_PROFILE_FLAG_VALID,
		PO_OPP_PROFILE_LEVEL_BANK3_VM, 0x05),

	ROW(PO_OPP_PROFILE_SODA_POPINSKI,   0x04, 0x10, PO_MATCH_SODA_POPINSKI,
		PO_OPP_PROFILE_SCRIPT_BANK4_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_SPECIAL,
		PO_OPP_PROFILE_LEVEL_BANK4_VM, 0x06),
	ROW(PO_OPP_PROFILE_SUPER_MACHO_MAN, 0x04, 0x30, PO_MATCH_SUPER_MACHO_MAN,
		PO_OPP_PROFILE_SCRIPT_BANK4_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_SPECIAL,
		PO_OPP_PROFILE_LEVEL_BANK4_VM, 0x08),

	ROW(PO_OPP_PROFILE_PISTON_HONDA_2,  0x05, 0x20, PO_MATCH_PISTON_HONDA_2,
		PO_OPP_PROFILE_SCRIPT_BANK5_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_SECOND_VERSION,
		PO_OPP_PROFILE_LEVEL_BANK5_VM, 0x06),
	ROW(PO_OPP_PROFILE_PISTON_HONDA_1,  0x05, 0x30, PO_MATCH_PISTON_HONDA_1,
		PO_OPP_PROFILE_SCRIPT_BANK5_VM, PO_OPP_PROFILE_FLAG_VALID,
		PO_OPP_PROFILE_LEVEL_BANK5_VM, 0x03),
	ROW(PO_OPP_PROFILE_MIKE_TYSON,      0x05, 0x40, PO_MATCH_MIKE_TYSON,
		PO_OPP_PROFILE_SCRIPT_BANK5_VM, PO_OPP_PROFILE_FLAG_VALID | PO_OPP_PROFILE_FLAG_SPECIAL,
		PO_OPP_PROFILE_LEVEL_BANK5_VM, 0x09),
};

void PO_OpponentProfile_GetInfo(u8 body_bank, u8 matchup, u8 canonical_match, PO_OpponentProfileInfo *dst)
{
	u8 i;
	PO_OpponentProfileInfo tmp;

	for(i = 0; i < (u8)(sizeof(kOpponentProfiles) / sizeof(kOpponentProfiles[0])); i++)
	{
		memcpy_P(&tmp, &kOpponentProfiles[i], sizeof(PO_OpponentProfileInfo));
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
