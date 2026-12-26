#pragma once

#include <uzebox.h>

#define PO_OPP_PROFILE_SCRIPT_BANK0_VM          0x00
#define PO_OPP_PROFILE_SCRIPT_LIGHT             0x01
#define PO_OPP_PROFILE_SCRIPT_FAST              0x02
#define PO_OPP_PROFILE_SCRIPT_HEAVY             0x03
#define PO_OPP_PROFILE_SCRIPT_HIPPO             0x04
#define PO_OPP_PROFILE_SCRIPT_TIGER             0x05
#define PO_OPP_PROFILE_SCRIPT_BULL              0x06
#define PO_OPP_PROFILE_SCRIPT_SODA              0x07
#define PO_OPP_PROFILE_SCRIPT_MACHO             0x08
#define PO_OPP_PROFILE_SCRIPT_TYSON             0x09
#define PO_OPP_PROFILE_SCRIPT_BANK2_VM          0x0A
#define PO_OPP_PROFILE_SCRIPT_BANK1_VM          0x0B
#define PO_OPP_PROFILE_SCRIPT_BANK3_VM          0x0C
#define PO_OPP_PROFILE_SCRIPT_BANK4_VM          0x0D
#define PO_OPP_PROFILE_SCRIPT_BANK5_VM          0x0E

#define PO_OPP_PROFILE_FLAG_VALID               0x01
#define PO_OPP_PROFILE_FLAG_BANK0_DECODED       0x02
#define PO_OPP_PROFILE_FLAG_SCAFFOLD            0x04
#define PO_OPP_PROFILE_FLAG_SPECIAL             0x08
#define PO_OPP_PROFILE_FLAG_SECOND_VERSION      0x10
#define PO_OPP_PROFILE_FLAG_DEMO                0x20
#define PO_OPP_PROFILE_FLAG_BANK2_DECODED       0x40
#define PO_OPP_PROFILE_FLAG_BANK1_DECODED       0x80

#define PO_OPP_PROFILE_LEVEL_NONE               0x00
#define PO_OPP_PROFILE_LEVEL_HEADER_ONLY        0x01
#define PO_OPP_PROFILE_LEVEL_BANK0_VM           0x02
#define PO_OPP_PROFILE_LEVEL_SCAFFOLD_SCRIPT    0x03
#define PO_OPP_PROFILE_LEVEL_BANK2_VM           0x04
#define PO_OPP_PROFILE_LEVEL_BANK1_VM           0x05
#define PO_OPP_PROFILE_LEVEL_BANK3_VM           0x06
#define PO_OPP_PROFILE_LEVEL_BANK4_VM           0x07
#define PO_OPP_PROFILE_LEVEL_BANK5_VM           0x08

#define PO_OPP_PROFILE_GLASS_JOE                0x00
#define PO_OPP_PROFILE_DON_FLAMENCO_1           0x01
#define PO_OPP_PROFILE_DON_FLAMENCO_2           0x02
#define PO_OPP_PROFILE_KING_HIPPO               0x10
#define PO_OPP_PROFILE_VON_KAISER               0x20
#define PO_OPP_PROFILE_GREAT_TIGER              0x21
#define PO_OPP_PROFILE_BALD_BULL_DEMO           0x30
#define PO_OPP_PROFILE_MR_SANDMAN               0x31
#define PO_OPP_PROFILE_BALD_BULL_2              0x32
#define PO_OPP_PROFILE_BALD_BULL_1              0x33
#define PO_OPP_PROFILE_SODA_POPINSKI            0x40
#define PO_OPP_PROFILE_SUPER_MACHO_MAN          0x41
#define PO_OPP_PROFILE_PISTON_HONDA_2           0x50
#define PO_OPP_PROFILE_PISTON_HONDA_1           0x51
#define PO_OPP_PROFILE_MIKE_TYSON               0x52
#define PO_OPP_PROFILE_UNKNOWN                  0xFF

typedef struct
{
	u8 profile_id;
	u8 body_bank;
	u8 matchup;
	u8 canonical_match;
	u8 script_id;
	u8 flags;
	u8 decoded_level;
	u8 difficulty;
} PO_OpponentProfileInfo;

void PO_OpponentProfile_GetInfo(u8 body_bank, u8 matchup, u8 canonical_match, PO_OpponentProfileInfo *dst);
u8 PO_OpponentProfile_IsBank0Decoded(const PO_OpponentProfileInfo *info);
u8 PO_OpponentProfile_IsBank2Decoded(const PO_OpponentProfileInfo *info);
u8 PO_OpponentProfile_IsBank1Decoded(const PO_OpponentProfileInfo *info);
u8 PO_OpponentProfile_IsBank3Decoded(const PO_OpponentProfileInfo *info);
u8 PO_OpponentProfile_IsBank4Decoded(const PO_OpponentProfileInfo *info);
u8 PO_OpponentProfile_IsBank5Decoded(const PO_OpponentProfileInfo *info);
