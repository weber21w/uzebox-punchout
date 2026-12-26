#include <avr/pgmspace.h>
#include "PunchOutTables.h"
#include "PunchOutMatchSelect.h"

static const char kNameGlassJoe[] PROGMEM = "GLASS JOE";
static const char kNameVonKaiser[] PROGMEM = "VON KAISER";
static const char kNamePistonHonda1[] PROGMEM = "PISTON H 1";
static const char kNameDonFlamenco1[] PROGMEM = "DON FLAM 1";
static const char kNameKingHippo[] PROGMEM = "KING HIPPO";
static const char kNameGreatTiger[] PROGMEM = "GREAT TIGER";
static const char kNameBaldBull1[] PROGMEM = "BALD BULL 1";
static const char kNamePistonHonda2[] PROGMEM = "PISTON H 2";
static const char kNameSodaPopinski[] PROGMEM = "SODA POP";
static const char kNameBaldBull2[] PROGMEM = "BALD BULL 2";
static const char kNameDonFlamenco2[] PROGMEM = "DON FLAM 2";
static const char kNameMrSandman[] PROGMEM = "MR SANDMAN";
static const char kNameSuperMachoMan[] PROGMEM = "SUPER MACHO";
static const char kNameMikeTyson[] PROGMEM = "MIKE TYSON";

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
