#pragma once

#include <uzebox.h>
#include "PunchOutRamMap.h"

#define PO_MATCH_SELECT_FLAG_VALID          0x01
#define PO_MATCH_SELECT_FLAG_STANDARD       0x02
#define PO_MATCH_SELECT_FLAG_DEMO           0x04
#define PO_MATCH_SELECT_FLAG_ANOTHER_WORLD  0x08

#define PO_MATCH_SELECT_MAX_RAW             0x1D

/* Canonical match IDs are the compact 0..13 table used by the current C
 * scaffold.  Raw match IDs are the original RAM $0001 values, including demo
 * and Another World entries from the RAM map.
 */
typedef struct
{
	u8 canonical_match;
	u8 body_bank;
	u8 matchup;
	u8 password_used;
	u8 another_world_flag;
	u8 flags;
} PO_MatchSelectInfo;

u8 PO_MatchSelect_GetInfo(u8 raw_match, PO_MatchSelectInfo *dst);
u8 PO_MatchSelect_NextDebugMatch(u8 raw_match);
u8 PO_MatchSelect_RawToCanonical(u8 raw_match);
void PO_MatchSelect_ApplyRam(u8 *ram, u16 ram_size, u8 raw_match, const PO_MatchSelectInfo *info);
