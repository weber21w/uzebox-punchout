#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutBank1ContactVM.h"

void PO_Bank1ContactVM_Init(PO_Bank1ContactVM *vm)
{
	memset(vm, 0, sizeof(PO_Bank1ContactVM));
}

u8 PO_Bank1ContactVM_IsActive(u8 body_bank, u8 matchup)
{
	return body_bank == PO_BANK1_CONTACT_BODY_BANK && matchup == PO_BANK1_CONTACT_MATCHUP_HIPPO ? 1 : 0;
}

void PO_Bank1ContactVM_Frame(PO_Bank1ContactVM *vm)
{
	if(vm->belly_open_timer != 0)
	{
		vm->belly_open_timer--;
	}
	if(vm->mouth_hit_timer != 0)
	{
		vm->mouth_hit_timer--;
	}
}

static void CaptureCommon(PO_Bank1ContactVM *vm, u8 window_class, u8 opponent_action, u8 mac_action)
{
	vm->last_window_class = window_class;
	vm->last_opponent_action = opponent_action;
	vm->last_mac_action = mac_action;
	vm->last_flags = PO_BANK1_CONTACT_FLAG_ACTIVE | PO_BANK1_CONTACT_FLAG_PROVISIONAL;
	if(window_class == PO_BANK1_CONTACT_WINDOW_MOUTH_OPEN)
	{
		vm->last_flags |= PO_BANK1_CONTACT_FLAG_MOUTH_OPEN;
	}
	if(window_class == PO_BANK1_CONTACT_WINDOW_BELLY_OPEN || vm->belly_open_timer != 0)
	{
		vm->last_flags |= PO_BANK1_CONTACT_FLAG_BELLY_OPEN;
	}
}

static u8 SideDodgeAvoids(u8 mac_action)
{
	return mac_action == PO_BANK1_CONTACT_ACTION_DODGE_LEFT || mac_action == PO_BANK1_CONTACT_ACTION_DODGE_RIGHT ? 1 : 0;
}

u8 PO_Bank1ContactVM_ComputeAvoids(PO_Bank1ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 opponent_action,
	u8 mac_action,
	u8 base_avoids)
{
	u8 avoids;

	vm->last_base_avoids = base_avoids;
	vm->last_final_avoids = base_avoids;
	vm->last_avoid_rule = PO_BANK1_CONTACT_AVOID_BASE;

	if(PO_Bank1ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK1_CONTACT_RESULT_BASE_RULE;
		return base_avoids;
	}

	CaptureCommon(vm, window_class, opponent_action, mac_action);
	avoids = base_avoids;

	if(opponent_action == PO_BANK1_CONTACT_OPP_SPECIAL)
	{
		avoids = SideDodgeAvoids(mac_action);
		vm->last_avoid_rule = PO_BANK1_CONTACT_AVOID_SIDE_DODGE;
		vm->last_flags |= PO_BANK1_CONTACT_FLAG_AVOID_OVERRIDE;
	}
	else if(opponent_action == PO_BANK1_CONTACT_OPP_UPPERCUT)
	{
		avoids = mac_action == PO_BANK1_CONTACT_ACTION_DUCK ? 1 : 0;
		vm->last_avoid_rule = PO_BANK1_CONTACT_AVOID_DUCK;
		vm->last_flags |= PO_BANK1_CONTACT_FLAG_AVOID_OVERRIDE;
	}

	vm->last_final_avoids = avoids;
	vm->last_result = PO_BANK1_CONTACT_RESULT_HIPPO_RULE;
	return avoids;
}

u8 PO_Bank1ContactVM_ComputeOpponentDamage(PO_Bank1ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 opponent_action,
	u8 base_damage)
{
	u8 damage;

	vm->last_damage = base_damage;
	if(PO_Bank1ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK1_CONTACT_RESULT_BASE_RULE;
		return base_damage;
	}

	CaptureCommon(vm, window_class, opponent_action, vm->last_mac_action);
	damage = base_damage;
	if(opponent_action == PO_BANK1_CONTACT_OPP_SPECIAL)
	{
		damage = 8;
	}
	else if(opponent_action == PO_BANK1_CONTACT_OPP_UPPERCUT)
	{
		damage = 6;
	}
	else if(opponent_action == PO_BANK1_CONTACT_OPP_HOOK_LEFT || opponent_action == PO_BANK1_CONTACT_OPP_HOOK_RIGHT)
	{
		damage = 5;
	}

	if(damage != base_damage)
	{
		vm->last_flags |= PO_BANK1_CONTACT_FLAG_DAMAGE_OVERRIDE;
	}
	vm->last_damage = damage;
	vm->last_result = PO_BANK1_CONTACT_RESULT_HIPPO_RULE;
	return damage;
}

u8 PO_Bank1ContactVM_OnMacHit(PO_Bank1ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 mac_action,
	u8 base_hit_kind,
	u8 *damage_override,
	u16 *score_override)
{
	vm->last_hit_kind = base_hit_kind;
	vm->last_damage = 0;
	vm->last_score_hi = 0;
	vm->last_score_lo = 0;

	if(PO_Bank1ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK1_CONTACT_RESULT_BASE_RULE;
		return base_hit_kind;
	}

	CaptureCommon(vm, window_class, 0, mac_action);

	if(window_class == PO_BANK1_CONTACT_WINDOW_MOUTH_OPEN &&
		(mac_action == PO_BANK1_CONTACT_ACTION_LEFT_HEAD || mac_action == PO_BANK1_CONTACT_ACTION_RIGHT_HEAD ||
		mac_action == PO_BANK1_CONTACT_ACTION_STAR_PUNCH))
	{
		vm->belly_open_timer = 90;
		vm->mouth_hit_timer = 18;
		*damage_override = 0;
		*score_override = 0;
		vm->last_damage = 0;
		vm->last_score_hi = 0;
		vm->last_score_lo = 0;
		vm->last_result = PO_BANK1_CONTACT_RESULT_MOUTH_STUN;
		return PO_BANK1_CONTACT_HIT_HEAD;
	}

	if(window_class == PO_BANK1_CONTACT_WINDOW_BELLY_OPEN || vm->belly_open_timer != 0)
	{
		if(mac_action == PO_BANK1_CONTACT_ACTION_LEFT_BODY || mac_action == PO_BANK1_CONTACT_ACTION_RIGHT_BODY ||
			mac_action == PO_BANK1_CONTACT_ACTION_STAR_PUNCH)
		{
			*damage_override = mac_action == PO_BANK1_CONTACT_ACTION_STAR_PUNCH ? 8 : 6;
			*score_override = mac_action == PO_BANK1_CONTACT_ACTION_STAR_PUNCH ? 500 : 300;
			vm->last_damage = *damage_override;
			vm->last_score_hi = (u8)(*score_override >> 8);
			vm->last_score_lo = (u8)*score_override;
			vm->last_flags |= PO_BANK1_CONTACT_FLAG_DAMAGE_OVERRIDE;
			vm->last_result = PO_BANK1_CONTACT_RESULT_BELLY_HIT;
			return mac_action == PO_BANK1_CONTACT_ACTION_STAR_PUNCH ? PO_BANK1_CONTACT_HIT_STAR : PO_BANK1_CONTACT_HIT_BODY;
		}
	}

	vm->last_result = PO_BANK1_CONTACT_RESULT_HIPPO_RULE;
	return base_hit_kind;
}
