#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutBank2ContactVM.h"

void PO_Bank2ContactVM_Init(PO_Bank2ContactVM *vm)
{
	memset(vm, 0, sizeof(PO_Bank2ContactVM));
}

u8 PO_Bank2ContactVM_IsActive(u8 body_bank, u8 matchup)
{
	if(body_bank != PO_BANK2_CONTACT_BODY_BANK)
	{
		return 0;
	}

	return (matchup == PO_BANK2_CONTACT_MATCHUP_KAISER || matchup == PO_BANK2_CONTACT_MATCHUP_TIGER) ? 1 : 0;
}

static void CaptureCommon(PO_Bank2ContactVM *vm, u8 matchup, u8 window_class, u8 side_effects, u8 opponent_action)
{
	vm->last_matchup = matchup;
	vm->last_window_class = window_class;
	vm->last_side_effects = side_effects;
	vm->last_opponent_action = opponent_action;
	vm->last_flags = PO_BANK2_CONTACT_FLAG_ACTIVE | PO_BANK2_CONTACT_FLAG_PROVISIONAL;
	if(window_class == PO_BANK2_CONTACT_WINDOW_SPECIAL || opponent_action == PO_BANK2_CONTACT_OPP_SPECIAL ||
		(side_effects & PO_BANK2_CONTACT_SIDE_SPECIAL) != 0)
	{
		vm->last_flags |= PO_BANK2_CONTACT_FLAG_SPECIAL;
	}
	if((side_effects & PO_BANK2_CONTACT_SIDE_COUNTER) != 0)
	{
		vm->last_flags |= PO_BANK2_CONTACT_FLAG_COUNTER_WINDOW;
	}
}

static u8 SideDodgeAvoids(u8 mac_action)
{
	return (mac_action == PO_BANK2_CONTACT_ACTION_DODGE_LEFT || mac_action == PO_BANK2_CONTACT_ACTION_DODGE_RIGHT) ? 1 : 0;
}

u8 PO_Bank2ContactVM_ComputeAvoids(PO_Bank2ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 side_effects,
	u8 opponent_action,
	u8 mac_action,
	u8 base_avoids)
{
	u8 avoids;

	vm->last_mac_action = mac_action;
	vm->last_base_avoids = base_avoids;
	vm->last_final_avoids = base_avoids;
	vm->last_avoid_rule = PO_BANK2_CONTACT_AVOID_BASE;

	if(PO_Bank2ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK2_CONTACT_RESULT_BASE_RULE;
		return base_avoids;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, opponent_action);
	avoids = base_avoids;

	if(matchup == PO_BANK2_CONTACT_MATCHUP_TIGER &&
		(window_class == PO_BANK2_CONTACT_WINDOW_SPECIAL || opponent_action == PO_BANK2_CONTACT_OPP_SPECIAL ||
		(side_effects & PO_BANK2_CONTACT_SIDE_SPECIAL) != 0))
	{
		/* Provisional: Great Tiger special frames are treated as side-dodgeable, not duck-blockable. */
		avoids = SideDodgeAvoids(mac_action);
		vm->last_avoid_rule = PO_BANK2_CONTACT_AVOID_SIDE_DODGE;
		vm->last_flags |= PO_BANK2_CONTACT_FLAG_AVOID_OVERRIDE;
	}
	else if(opponent_action == PO_BANK2_CONTACT_OPP_UPPERCUT)
	{
		avoids = mac_action == PO_BANK2_CONTACT_ACTION_DUCK ? 1 : 0;
		vm->last_avoid_rule = PO_BANK2_CONTACT_AVOID_DUCK;
		vm->last_flags |= PO_BANK2_CONTACT_FLAG_AVOID_OVERRIDE;
	}

	vm->last_final_avoids = avoids;
	vm->last_result = PO_BANK2_CONTACT_RESULT_BANK2_RULE;
	return avoids;
}

u8 PO_Bank2ContactVM_ComputeDamage(PO_Bank2ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 side_effects,
	u8 opponent_action,
	u8 base_damage)
{
	u8 damage;

	vm->last_damage = base_damage;

	if(PO_Bank2ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK2_CONTACT_RESULT_BASE_RULE;
		return base_damage;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, opponent_action);
	damage = base_damage;

	if(matchup == PO_BANK2_CONTACT_MATCHUP_KAISER)
	{
		if(opponent_action == PO_BANK2_CONTACT_OPP_JAB_LEFT || opponent_action == PO_BANK2_CONTACT_OPP_JAB_RIGHT)
		{
			damage = 3;
		}
		else if(opponent_action == PO_BANK2_CONTACT_OPP_HOOK_LEFT || opponent_action == PO_BANK2_CONTACT_OPP_HOOK_RIGHT)
		{
			damage = 5;
		}
	}
	else if(matchup == PO_BANK2_CONTACT_MATCHUP_TIGER)
	{
		if(window_class == PO_BANK2_CONTACT_WINDOW_SPECIAL || opponent_action == PO_BANK2_CONTACT_OPP_SPECIAL ||
			(side_effects & PO_BANK2_CONTACT_SIDE_SPECIAL) != 0)
		{
			damage = 8;
		}
		else if(opponent_action == PO_BANK2_CONTACT_OPP_JAB_LEFT || opponent_action == PO_BANK2_CONTACT_OPP_JAB_RIGHT)
		{
			damage = 4;
		}
		else if(opponent_action == PO_BANK2_CONTACT_OPP_HOOK_LEFT || opponent_action == PO_BANK2_CONTACT_OPP_HOOK_RIGHT)
		{
			damage = 6;
		}
	}

	if(damage != base_damage)
	{
		vm->last_flags |= PO_BANK2_CONTACT_FLAG_DAMAGE_OVERRIDE;
	}
	vm->last_damage = damage;
	vm->last_result = PO_BANK2_CONTACT_RESULT_BANK2_RULE;
	return damage;
}

u8 PO_Bank2ContactVM_OnMacHit(PO_Bank2ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 side_effects,
	u8 mac_action,
	u8 base_hit_kind,
	u8 *damage_override,
	u16 *score_override)
{
	u8 hit_kind;
	u8 counter_window;

	vm->last_mac_action = mac_action;
	vm->last_hit_kind = base_hit_kind;
	vm->last_score_hi = 0;
	vm->last_score_lo = 0;

	if(PO_Bank2ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK2_CONTACT_RESULT_BASE_RULE;
		return base_hit_kind;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, 0);
	hit_kind = base_hit_kind;
	counter_window = (base_hit_kind == PO_BANK2_CONTACT_HIT_COUNTER ||
		(side_effects & PO_BANK2_CONTACT_SIDE_COUNTER) != 0) ? 1 : 0;

	if(counter_window != 0 && base_hit_kind != PO_BANK2_CONTACT_HIT_STAR)
	{
		hit_kind = PO_BANK2_CONTACT_HIT_COUNTER;
		*damage_override = matchup == PO_BANK2_CONTACT_MATCHUP_TIGER ? 3 : 2;
		*score_override = matchup == PO_BANK2_CONTACT_MATCHUP_TIGER ? 300 : 200;
		vm->last_flags |= PO_BANK2_CONTACT_FLAG_DAMAGE_OVERRIDE | PO_BANK2_CONTACT_FLAG_COUNTER_WINDOW;
	}
	else if(base_hit_kind == PO_BANK2_CONTACT_HIT_STAR &&
		(window_class == PO_BANK2_CONTACT_WINDOW_SPECIAL || (side_effects & PO_BANK2_CONTACT_SIDE_SPECIAL) != 0))
	{
		*damage_override = matchup == PO_BANK2_CONTACT_MATCHUP_TIGER ? 9 : 8;
		*score_override = matchup == PO_BANK2_CONTACT_MATCHUP_TIGER ? 600 : 500;
		vm->last_flags |= PO_BANK2_CONTACT_FLAG_DAMAGE_OVERRIDE | PO_BANK2_CONTACT_FLAG_SPECIAL;
	}

	vm->last_hit_kind = hit_kind;
	if(*damage_override != 0xFF)
	{
		vm->last_damage = *damage_override;
		vm->last_score_hi = (u8)(*score_override >> 8);
		vm->last_score_lo = (u8)*score_override;
	}
	else
	{
		vm->last_damage = 0;
	}
	vm->last_result = PO_BANK2_CONTACT_RESULT_BANK2_RULE;
	return hit_kind;
}
