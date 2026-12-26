#pragma once

#include <uzebox.h>

#define PO_BANK1_CONTACT_RESULT_NONE             0
#define PO_BANK1_CONTACT_RESULT_BASE_RULE        1
#define PO_BANK1_CONTACT_RESULT_HIPPO_RULE       2
#define PO_BANK1_CONTACT_RESULT_MOUTH_STUN       3
#define PO_BANK1_CONTACT_RESULT_BELLY_HIT        4

#define PO_BANK1_CONTACT_AVOID_BASE              0
#define PO_BANK1_CONTACT_AVOID_SIDE_DODGE        1
#define PO_BANK1_CONTACT_AVOID_DUCK              2

#define PO_BANK1_CONTACT_FLAG_ACTIVE             0x01
#define PO_BANK1_CONTACT_FLAG_MOUTH_OPEN         0x02
#define PO_BANK1_CONTACT_FLAG_BELLY_OPEN         0x04
#define PO_BANK1_CONTACT_FLAG_DAMAGE_OVERRIDE    0x08
#define PO_BANK1_CONTACT_FLAG_AVOID_OVERRIDE     0x10
#define PO_BANK1_CONTACT_FLAG_PROVISIONAL        0x80

#define PO_BANK1_CONTACT_BODY_BANK               0x01
#define PO_BANK1_CONTACT_MATCHUP_HIPPO           0x00

#define PO_BANK1_CONTACT_ACTION_DODGE_LEFT       1
#define PO_BANK1_CONTACT_ACTION_DODGE_RIGHT      2
#define PO_BANK1_CONTACT_ACTION_DUCK             3
#define PO_BANK1_CONTACT_ACTION_LEFT_BODY        5
#define PO_BANK1_CONTACT_ACTION_RIGHT_BODY       6
#define PO_BANK1_CONTACT_ACTION_LEFT_HEAD        7
#define PO_BANK1_CONTACT_ACTION_RIGHT_HEAD       8
#define PO_BANK1_CONTACT_ACTION_STAR_PUNCH       9

#define PO_BANK1_CONTACT_OPP_HOOK_LEFT           4
#define PO_BANK1_CONTACT_OPP_HOOK_RIGHT          5
#define PO_BANK1_CONTACT_OPP_UPPERCUT            6
#define PO_BANK1_CONTACT_OPP_SPECIAL             9

#define PO_BANK1_CONTACT_WINDOW_NONE             0
#define PO_BANK1_CONTACT_WINDOW_GUARDED          1
#define PO_BANK1_CONTACT_WINDOW_MOUTH_OPEN       2
#define PO_BANK1_CONTACT_WINDOW_BELLY_OPEN       3
#define PO_BANK1_CONTACT_WINDOW_ATTACK           4
#define PO_BANK1_CONTACT_WINDOW_RECOVER          5

#define PO_BANK1_CONTACT_HIT_BODY                0
#define PO_BANK1_CONTACT_HIT_HEAD                1
#define PO_BANK1_CONTACT_HIT_COUNTER             2
#define PO_BANK1_CONTACT_HIT_STAR                3

typedef struct
{
	u8 last_result;
	u8 last_flags;
	u8 last_window_class;
	u8 last_opponent_action;
	u8 last_mac_action;
	u8 last_hit_kind;
	u8 last_damage;
	u8 last_score_hi;
	u8 last_score_lo;
	u8 last_avoid_rule;
	u8 last_base_avoids;
	u8 last_final_avoids;
	u8 belly_open_timer;
	u8 mouth_hit_timer;
} PO_Bank1ContactVM;

void PO_Bank1ContactVM_Init(PO_Bank1ContactVM *vm);
u8 PO_Bank1ContactVM_IsActive(u8 body_bank, u8 matchup);
void PO_Bank1ContactVM_Frame(PO_Bank1ContactVM *vm);
u8 PO_Bank1ContactVM_ComputeAvoids(PO_Bank1ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 opponent_action,
	u8 mac_action,
	u8 base_avoids);
u8 PO_Bank1ContactVM_ComputeOpponentDamage(PO_Bank1ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 opponent_action,
	u8 base_damage);
u8 PO_Bank1ContactVM_OnMacHit(PO_Bank1ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 mac_action,
	u8 base_hit_kind,
	u8 *damage_override,
	u16 *score_override);
