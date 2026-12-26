#pragma once

#include <uzebox.h>

#define PO_BANK3_CONTACT_RESULT_NONE          0
#define PO_BANK3_CONTACT_RESULT_BASE_RULE     1
#define PO_BANK3_CONTACT_RESULT_BANK3_RULE    2

#define PO_BANK3_CONTACT_AVOID_BASE           0
#define PO_BANK3_CONTACT_AVOID_SIDE_DODGE     1
#define PO_BANK3_CONTACT_AVOID_DUCK           2
#define PO_BANK3_CONTACT_AVOID_CHARGE_COUNTER 3

#define PO_BANK3_CONTACT_FLAG_ACTIVE          0x01
#define PO_BANK3_CONTACT_FLAG_BULL            0x02
#define PO_BANK3_CONTACT_FLAG_SANDMAN         0x04
#define PO_BANK3_CONTACT_FLAG_CHARGE          0x08
#define PO_BANK3_CONTACT_FLAG_DAMAGE_OVERRIDE 0x10
#define PO_BANK3_CONTACT_FLAG_AVOID_OVERRIDE  0x20
#define PO_BANK3_CONTACT_FLAG_COUNTER_WINDOW  0x40
#define PO_BANK3_CONTACT_FLAG_PROVISIONAL     0x80

#define PO_BANK3_CONTACT_BODY_BANK            0x03
#define PO_BANK3_CONTACT_MATCHUP_BULL_DEMO    0x00
#define PO_BANK3_CONTACT_MATCHUP_SANDMAN      0x10
#define PO_BANK3_CONTACT_MATCHUP_BULL_2       0x20
#define PO_BANK3_CONTACT_MATCHUP_BULL_1       0x30

#define PO_BANK3_CONTACT_ACTION_DODGE_LEFT    1
#define PO_BANK3_CONTACT_ACTION_DODGE_RIGHT   2
#define PO_BANK3_CONTACT_ACTION_DUCK          3
#define PO_BANK3_CONTACT_ACTION_LEFT_BODY     5
#define PO_BANK3_CONTACT_ACTION_RIGHT_BODY    6
#define PO_BANK3_CONTACT_ACTION_LEFT_HEAD     7
#define PO_BANK3_CONTACT_ACTION_RIGHT_HEAD    8
#define PO_BANK3_CONTACT_ACTION_STAR_PUNCH    9

#define PO_BANK3_CONTACT_OPP_JAB_LEFT         2
#define PO_BANK3_CONTACT_OPP_JAB_RIGHT        3
#define PO_BANK3_CONTACT_OPP_HOOK_LEFT        4
#define PO_BANK3_CONTACT_OPP_HOOK_RIGHT       5
#define PO_BANK3_CONTACT_OPP_UPPERCUT         6
#define PO_BANK3_CONTACT_OPP_SPECIAL          9

#define PO_BANK3_CONTACT_WINDOW_NONE          0
#define PO_BANK3_CONTACT_WINDOW_IDLE          1
#define PO_BANK3_CONTACT_WINDOW_TELL          2
#define PO_BANK3_CONTACT_WINDOW_ATTACK        3
#define PO_BANK3_CONTACT_WINDOW_RECOVER       4
#define PO_BANK3_CONTACT_WINDOW_CHARGE        5
#define PO_BANK3_CONTACT_WINDOW_HEAVY         6

#define PO_BANK3_CONTACT_SIDE_SPECIAL         0x02
#define PO_BANK3_CONTACT_SIDE_COUNTER         0x08

#define PO_BANK3_CONTACT_HIT_BODY            0
#define PO_BANK3_CONTACT_HIT_HEAD            1
#define PO_BANK3_CONTACT_HIT_COUNTER         2
#define PO_BANK3_CONTACT_HIT_STAR            3

typedef struct
{
	u8 last_result;
	u8 last_flags;
	u8 last_matchup;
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
	u8 last_side_effects;
} PO_Bank3ContactVM;

void PO_Bank3ContactVM_Init(PO_Bank3ContactVM *vm);
u8 PO_Bank3ContactVM_IsActive(u8 body_bank, u8 matchup);
u8 PO_Bank3ContactVM_ComputeAvoids(PO_Bank3ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 side_effects,
	u8 opponent_action,
	u8 mac_action,
	u8 base_avoids);
u8 PO_Bank3ContactVM_ComputeDamage(PO_Bank3ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 side_effects,
	u8 opponent_action,
	u8 base_damage);
u8 PO_Bank3ContactVM_OnMacHit(PO_Bank3ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 side_effects,
	u8 mac_action,
	u8 base_hit_kind,
	u8 *damage_override,
	u16 *score_override);
