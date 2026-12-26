#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutTables.h"
#include "PunchOutMatchSelect.h"

#define kNameGlassJoe (*(const char (*)[10/sizeof(char)])0x72f1)
#define kNameVonKaiser (*(const char (*)[11/sizeof(char)])0x72e6)
#define kNamePistonHonda1 (*(const char (*)[11/sizeof(char)])0x72db)
#define kNameDonFlamenco1 (*(const char (*)[11/sizeof(char)])0x72d0)
#define kNameKingHippo (*(const char (*)[11/sizeof(char)])0x72c5)
#define kNameGreatTiger (*(const char (*)[12/sizeof(char)])0x72b9)
#define kNameBaldBull1 (*(const char (*)[12/sizeof(char)])0x72ad)
#define kNamePistonHonda2 (*(const char (*)[11/sizeof(char)])0x72a2)
#define kNameSodaPopinski (*(const char (*)[9/sizeof(char)])0x7299)
#define kNameBaldBull2 (*(const char (*)[12/sizeof(char)])0x728d)
#define kNameDonFlamenco2 (*(const char (*)[11/sizeof(char)])0x7282)
#define kNameMrSandman (*(const char (*)[11/sizeof(char)])0x7277)
#define kNameSuperMachoMan (*(const char (*)[12/sizeof(char)])0x726b)
#define kNameMikeTyson (*(const char (*)[11/sizeof(char)])0x7260)

void PO_GetOpponentSelect(u8 match_id, PO_OpponentSelect *dst)
{
	PO_MatchSelectInfo info;

	PO_MatchSelect_GetInfo(match_id, &info);
	dst->body_bank = info.body_bank;
	dst->matchup = info.matchup;
}

const char *PO_GetOpponentName(u8 match_id)
{
	match_id = PO_MatchSelect_RawToCanonical(match_id);
	switch(match_id)
	{
		case PO_MATCH_VON_KAISER:
			return kNameVonKaiser;
		case PO_MATCH_PISTON_HONDA_1:
			return kNamePistonHonda1;
		case PO_MATCH_DON_FLAMENCO_1:
			return kNameDonFlamenco1;
		case PO_MATCH_KING_HIPPO:
			return kNameKingHippo;
		case PO_MATCH_GREAT_TIGER:
			return kNameGreatTiger;
		case PO_MATCH_BALD_BULL_1:
			return kNameBaldBull1;
		case PO_MATCH_PISTON_HONDA_2:
			return kNamePistonHonda2;
		case PO_MATCH_SODA_POPINSKI:
			return kNameSodaPopinski;
		case PO_MATCH_BALD_BULL_2:
			return kNameBaldBull2;
		case PO_MATCH_DON_FLAMENCO_2:
			return kNameDonFlamenco2;
		case PO_MATCH_MR_SANDMAN:
			return kNameMrSandman;
		case PO_MATCH_SUPER_MACHO_MAN:
			return kNameSuperMachoMan;
		case PO_MATCH_MIKE_TYSON:
			return kNameMikeTyson;
		default:
			return kNameGlassJoe;
	}
}
