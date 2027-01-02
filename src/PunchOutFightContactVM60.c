#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutFightContactVM.h"

static u8 SetLast(PO_FightContactVM *vm, u8 event, u8 result, u8 flags)
{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_event = event;
	vm->last_result = result;
	vm->last_flags = flags;
#else
	(void)vm; (void)result; (void)flags;
#endif
	return event;
}

static u8 HitKindFromMacAction(u8 mac_action, u8 opponent_flags)
{
	if(mac_action == PO_MACACTION_STAR_PUNCH)
	{
		return PO_REWARD_HIT_STAR;
	}

	if((opponent_flags & PO_FIGHTCONTACT_OPP_FLAG_COUNTER_STAR) != 0)
	{
		return PO_REWARD_HIT_COUNTER;
	}

	if(mac_action == PO_MACACTION_LEFT_HEAD || mac_action == PO_MACACTION_RIGHT_HEAD)
	{
		return PO_REWARD_HIT_HEAD;
	}

	return PO_REWARD_HIT_BODY;
}

#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
static u8 ControlReasonFromMacHit(u8 mac_action, u8 opponent_flags)
{
	if(mac_action == PO_MACACTION_STAR_PUNCH)
	{
		return PO_CONTROL_REASON_MAC_STAR_HIT;
	}

	if((opponent_flags & PO_FIGHTCONTACT_OPP_FLAG_COUNTER_STAR) != 0)
	{
		return PO_CONTROL_REASON_MAC_COUNTER_HIT;
	}

	if(mac_action == PO_MACACTION_LEFT_HEAD || mac_action == PO_MACACTION_RIGHT_HEAD)
	{
		return PO_CONTROL_REASON_MAC_HEAD_HIT;
	}

	return PO_CONTROL_REASON_MAC_BODY_HIT;
}
#endif

void PO_FightContactVM_Init(PO_FightContactVM *vm)
{
	memset(vm, 0, sizeof(PO_FightContactVM));
}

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
	u8 opponent_health)
{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_mac_action = mac_action;
	vm->last_opponent_action = opponent_action;
	vm->last_opponent_flags = opponent_flags;
	vm->last_mac_active = mac_punch_active;
	vm->last_mac_matches = mac_punch_matches;
	vm->last_mac_avoids = mac_avoids;
	vm->last_mac_locked = mac_locked;
	vm->last_opponent_health = opponent_health;
	vm->last_control_reason = PO_CONTROL_REASON_NONE;
#else
	(void)opponent_action;
#endif
	vm->last_hit_kind = PO_REWARD_HIT_BODY;

	if((opponent_flags & PO_FIGHTCONTACT_OPP_FLAG_CAN_BE_HIT) != 0 &&
		mac_punch_active != 0 &&
		mac_punch_matches != 0)
	{
		if(opponent_health == 0)
		{
			return SetLast(vm, PO_FIGHTCONTACT_EVENT_SUPPRESSED, PO_FIGHTCONTACT_RESULT_OPPONENT_DOWN, PO_FIGHTCONTACT_FLAG_LOCKOUT);
		}

		if(mac_punch_connected != 0)
		{
			return SetLast(vm, PO_FIGHTCONTACT_EVENT_SUPPRESSED, PO_FIGHTCONTACT_RESULT_MAC_ALREADY_HIT, PO_FIGHTCONTACT_FLAG_LOCKOUT);
		}

		vm->last_hit_kind = HitKindFromMacAction(mac_action, opponent_flags);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_control_reason = ControlReasonFromMacHit(mac_action, opponent_flags);
#endif
		return SetLast(vm, PO_FIGHTCONTACT_EVENT_MAC_HIT_OPPONENT, PO_FIGHTCONTACT_RESULT_MAC_HIT,
			PO_FIGHTCONTACT_FLAG_MAC_CONNECT |
			(vm->last_hit_kind == PO_REWARD_HIT_COUNTER ? PO_FIGHTCONTACT_FLAG_COUNTER : 0) |
			(vm->last_hit_kind == PO_REWARD_HIT_STAR ? PO_FIGHTCONTACT_FLAG_STAR : 0));
	}

	if((opponent_flags & PO_FIGHTCONTACT_OPP_FLAG_CAN_HIT_MAC) != 0)
	{
		if(opponent_attack_connected != 0)
		{
			return SetLast(vm, PO_FIGHTCONTACT_EVENT_SUPPRESSED, PO_FIGHTCONTACT_RESULT_OPP_ALREADY_HIT, PO_FIGHTCONTACT_FLAG_LOCKOUT);
		}

		if(mac_avoids != 0)
		{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
			vm->last_control_reason = PO_CONTROL_REASON_OPPONENT_WHIFF;
#endif
			return SetLast(vm, PO_FIGHTCONTACT_EVENT_OPPONENT_WHIFF, PO_FIGHTCONTACT_RESULT_OPPONENT_WHIFF,
				PO_FIGHTCONTACT_FLAG_OPP_WHIFF);
		}

		if(mac_locked != 0)
		{
			return SetLast(vm, PO_FIGHTCONTACT_EVENT_SUPPRESSED, PO_FIGHTCONTACT_RESULT_MAC_LOCKED, PO_FIGHTCONTACT_FLAG_LOCKOUT);
		}

#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_control_reason = PO_CONTROL_REASON_OPPONENT_HIT;
#endif
		return SetLast(vm, PO_FIGHTCONTACT_EVENT_OPPONENT_HIT_MAC, PO_FIGHTCONTACT_RESULT_OPPONENT_HIT,
			PO_FIGHTCONTACT_FLAG_OPP_CONNECT);
	}

	return SetLast(vm, PO_FIGHTCONTACT_EVENT_NONE, PO_FIGHTCONTACT_RESULT_NONE, 0);
}
