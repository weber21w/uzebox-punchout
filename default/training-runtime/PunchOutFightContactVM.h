#pragma once

#include <uzebox.h>
#include "PunchOutControlVM.h"
#include "PunchOutMacActionVM.h"
#include "PunchOutRewardVM.h"

#define PO_FIGHTCONTACT_EVENT_NONE              0
#define PO_FIGHTCONTACT_EVENT_MAC_HIT_OPPONENT  1
#define PO_FIGHTCONTACT_EVENT_OPPONENT_WHIFF    2
#define PO_FIGHTCONTACT_EVENT_OPPONENT_HIT_MAC  3
#define PO_FIGHTCONTACT_EVENT_SUPPRESSED        4

#define PO_FIGHTCONTACT_RESULT_NONE             0
#define PO_FIGHTCONTACT_RESULT_MAC_HIT          1
#define PO_FIGHTCONTACT_RESULT_OPPONENT_WHIFF   2
#define PO_FIGHTCONTACT_RESULT_OPPONENT_HIT     3
#define PO_FIGHTCONTACT_RESULT_MAC_ALREADY_HIT  4
#define PO_FIGHTCONTACT_RESULT_OPP_ALREADY_HIT  5
#define PO_FIGHTCONTACT_RESULT_MAC_LOCKED       6
#define PO_FIGHTCONTACT_RESULT_OPPONENT_DOWN    7

#define PO_FIGHTCONTACT_FLAG_MAC_CONNECT        0x01
#define PO_FIGHTCONTACT_FLAG_OPP_CONNECT        0x02
#define PO_FIGHTCONTACT_FLAG_OPP_WHIFF          0x04
#define PO_FIGHTCONTACT_FLAG_COUNTER            0x08
#define PO_FIGHTCONTACT_FLAG_STAR               0x10
#define PO_FIGHTCONTACT_FLAG_LOCKOUT            0x80

#define PO_FIGHTCONTACT_OPP_FLAG_CAN_BE_HIT     0x01
#define PO_FIGHTCONTACT_OPP_FLAG_CAN_HIT_MAC    0x02
#define PO_FIGHTCONTACT_OPP_FLAG_MAJOR_TELL     0x04
#define PO_FIGHTCONTACT_OPP_FLAG_BODY_OPEN      0x08
#define PO_FIGHTCONTACT_OPP_FLAG_HEAD_OPEN      0x10
#define PO_FIGHTCONTACT_OPP_FLAG_COUNTER_STAR   0x20

typedef struct
{
	u8 last_event;
	u8 last_result;
	u8 last_flags;
	u8 last_hit_kind;
	u8 last_control_reason;
	u8 last_mac_action;
	u8 last_opponent_action;
	u8 last_opponent_flags;
	u8 last_mac_active;
	u8 last_mac_matches;
	u8 last_mac_avoids;
	u8 last_mac_locked;
	u8 last_opponent_health;
} PO_FightContactVM;

void PO_FightContactVM_Init(PO_FightContactVM *vm);
u8 PO_FightContactVM_Frame(PO_FightContactVM *vm,
	u8 mac_action,
	u8 opponent_action,
	u8 opponent_flags,
	u8 mac_punch_active,
	u8 mac_punch_matches,
	u8 mac_punch_connected,
	u8 mac_avoids,
	u8 mac_locked,
	u8 opponent_attack_connected,
	u8 opponent_health);
