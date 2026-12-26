#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutBank5ContactVM.h"

void PO_Bank5ContactVM_Init(PO_Bank5ContactVM *vm)
{
	memset(vm, 0, sizeof(PO_Bank5ContactVM));
}

u8 PO_Bank5ContactVM_IsActive(u8 body_bank, u8 matchup)
{
	if(body_bank != PO_BANK5_CONTACT_BODY_BANK)
	{
		return 0;
	}
	return (matchup == PO_BANK5_CONTACT_MATCHUP_HONDA2 ||
		matchup == PO_BANK5_CONTACT_MATCHUP_HONDA1 ||
		matchup == PO_BANK5_CONTACT_MATCHUP_TYSON) ? 1 : 0;
}

static u8 IsTyson(u8 matchup)
{
	return matchup == PO_BANK5_CONTACT_MATCHUP_TYSON ? 1 : 0;
}

static void CaptureCommon(PO_Bank5ContactVM *vm, u8 matchup, u8 window_class, u8 side_effects, u8 opponent_action)
{
	vm->last_matchup = matchup;
	vm->last_window_class = window_class;
	vm->last_side_effects = side_effects;
	vm->last_opponent_action = opponent_action;
	vm->last_flags = PO_BANK5_CONTACT_FLAG_ACTIVE | PO_BANK5_CONTACT_FLAG_PROVISIONAL;
	if(IsTyson(matchup) != 0)
	{
		vm->last_flags |= PO_BANK5_CONTACT_FLAG_TYSON;
	}
	else
	{
		vm->last_flags |= PO_BANK5_CONTACT_FLAG_HONDA;
	}
	if(window_class == PO_BANK5_CONTACT_WINDOW_RUSH || window_class == PO_BANK5_CONTACT_WINDOW_SPECIAL ||
		opponent_action == PO_BANK5_CONTACT_OPP_SPECIAL ||
		(side_effects & (PO_BANK5_CONTACT_SIDE_SPECIAL | PO_BANK5_CONTACT_SIDE_HONDA_RUSH | PO_BANK5_CONTACT_SIDE_TYSON_BLITZ)) != 0)
	{
		vm->last_flags |= PO_BANK5_CONTACT_FLAG_SPECIAL;
	}
	if((side_effects & PO_BANK5_CONTACT_SIDE_COUNTER) != 0)
	{
		vm->last_flags |= PO_BANK5_CONTACT_FLAG_COUNTER_WINDOW;
	}
}

static u8 SideDodgeAvoids(u8 mac_action)
{
	return mac_action == PO_BANK5_CONTACT_ACTION_DODGE_LEFT || mac_action == PO_BANK5_CONTACT_ACTION_DODGE_RIGHT ? 1 : 0;
}

static u8 DuckAvoids(u8 mac_action)
{
	return mac_action == PO_BANK5_CONTACT_ACTION_DUCK ? 1 : 0;
}

static u8 BlockOrDodgeAvoids(u8 mac_action)
{
	if(mac_action == PO_BANK5_CONTACT_ACTION_BLOCK)
	{
		return 1;
	}
	return SideDodgeAvoids(mac_action);
}

u8 PO_Bank5ContactVM_ComputeAvoids(PO_Bank5ContactVM *vm,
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
	vm->last_avoid_rule = PO_BANK5_CONTACT_AVOID_BASE;

	if(PO_Bank5ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK5_CONTACT_RESULT_BASE_RULE;
		return base_avoids;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, opponent_action);
	avoids = base_avoids;

	if(IsTyson(matchup) != 0 && (window_class == PO_BANK5_CONTACT_WINDOW_SPECIAL ||
		(side_effects & PO_BANK5_CONTACT_SIDE_TYSON_BLITZ) != 0))
	{
		avoids = SideDodgeAvoids(mac_action);
		vm->last_avoid_rule = PO_BANK5_CONTACT_AVOID_SIDE_DODGE;
		vm->last_flags |= PO_BANK5_CONTACT_FLAG_AVOID_OVERRIDE;
	}
	else if(window_class == PO_BANK5_CONTACT_WINDOW_RUSH || (side_effects & PO_BANK5_CONTACT_SIDE_HONDA_RUSH) != 0)
	{
		avoids = BlockOrDodgeAvoids(mac_action);
		vm->last_avoid_rule = PO_BANK5_CONTACT_AVOID_BLOCK_OR_DODGE;
		vm->last_flags |= PO_BANK5_CONTACT_FLAG_AVOID_OVERRIDE;
	}
	else if(window_class == PO_BANK5_CONTACT_WINDOW_HEAVY || opponent_action == PO_BANK5_CONTACT_OPP_UPPERCUT)
	{
		avoids = DuckAvoids(mac_action);
		vm->last_avoid_rule = PO_BANK5_CONTACT_AVOID_DUCK;
		vm->last_flags |= PO_BANK5_CONTACT_FLAG_AVOID_OVERRIDE;
	}

	vm->last_final_avoids = avoids;
	vm->last_result = PO_BANK5_CONTACT_RESULT_BANK5_RULE;
	return avoids;
}

u8 PO_Bank5ContactVM_ComputeDamage(PO_Bank5ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 side_effects,
	u8 opponent_action,
	u8 base_damage)
{
	u8 damage;

	vm->last_damage = base_damage;
	if(PO_Bank5ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK5_CONTACT_RESULT_BASE_RULE;
		return base_damage;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, opponent_action);
	damage = base_damage;

	if(IsTyson(matchup) != 0)
	{
		if(window_class == PO_BANK5_CONTACT_WINDOW_SPECIAL || (side_effects & PO_BANK5_CONTACT_SIDE_TYSON_BLITZ) != 0 || opponent_action == PO_BANK5_CONTACT_OPP_SPECIAL)
		{
			damage = 18;
		}
		else if(window_class == PO_BANK5_CONTACT_WINDOW_HEAVY || opponent_action == PO_BANK5_CONTACT_OPP_UPPERCUT)
		{
			damage = 14;
		}
		else if(opponent_action == PO_BANK5_CONTACT_OPP_HOOK_LEFT || opponent_action == PO_BANK5_CONTACT_OPP_HOOK_RIGHT)
		{
			damage = 12;
		}
		else if(opponent_action == PO_BANK5_CONTACT_OPP_JAB_LEFT || opponent_action == PO_BANK5_CONTACT_OPP_JAB_RIGHT)
		{
			damage = 8;
		}
	}
	else
	{
		if(window_class == PO_BANK5_CONTACT_WINDOW_RUSH || (side_effects & PO_BANK5_CONTACT_SIDE_HONDA_RUSH) != 0 || opponent_action == PO_BANK5_CONTACT_OPP_SPECIAL)
		{
			damage = 12;
		}
		else if(window_class == PO_BANK5_CONTACT_WINDOW_HEAVY || opponent_action == PO_BANK5_CONTACT_OPP_UPPERCUT)
		{
			damage = 10;
		}
		else if(opponent_action == PO_BANK5_CONTACT_OPP_HOOK_LEFT || opponent_action == PO_BANK5_CONTACT_OPP_HOOK_RIGHT)
		{
			damage = matchup == PO_BANK5_CONTACT_MATCHUP_HONDA2 ? 8 : 6;
		}
		else if(opponent_action == PO_BANK5_CONTACT_OPP_JAB_LEFT || opponent_action == PO_BANK5_CONTACT_OPP_JAB_RIGHT)
		{
			damage = matchup == PO_BANK5_CONTACT_MATCHUP_HONDA2 ? 6 : 4;
		}
	}

	if(damage != base_damage)
	{
		vm->last_flags |= PO_BANK5_CONTACT_FLAG_DAMAGE_OVERRIDE;
	}
	vm->last_damage = damage;
	vm->last_result = PO_BANK5_CONTACT_RESULT_BANK5_RULE;
	return damage;
}

u8 PO_Bank5ContactVM_OnMacHit(PO_Bank5ContactVM *vm,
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
	u8 tyson;
	u8 special_counter;
	u8 counter_window;

	vm->last_mac_action = mac_action;
	vm->last_hit_kind = base_hit_kind;
	vm->last_score_hi = 0;
	vm->last_score_lo = 0;

	if(PO_Bank5ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK5_CONTACT_RESULT_BASE_RULE;
		return base_hit_kind;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, 0);
	hit_kind = base_hit_kind;
	tyson = IsTyson(matchup);
	special_counter = (window_class == PO_BANK5_CONTACT_WINDOW_RUSH ||
		window_class == PO_BANK5_CONTACT_WINDOW_SPECIAL ||
		(side_effects & (PO_BANK5_CONTACT_SIDE_SPECIAL | PO_BANK5_CONTACT_SIDE_HONDA_RUSH | PO_BANK5_CONTACT_SIDE_TYSON_BLITZ)) != 0) ? 1 : 0;
	counter_window = (base_hit_kind == PO_BANK5_CONTACT_HIT_COUNTER ||
		(side_effects & PO_BANK5_CONTACT_SIDE_COUNTER) != 0 || special_counter != 0) ? 1 : 0;

	if(counter_window != 0 && base_hit_kind != PO_BANK5_CONTACT_HIT_STAR)
	{
		hit_kind = PO_BANK5_CONTACT_HIT_COUNTER;
		*damage_override = tyson != 0 && special_counter != 0 ? 6 : 5;
		*score_override = tyson != 0 && special_counter != 0 ? 800 : 500;
		vm->last_flags |= PO_BANK5_CONTACT_FLAG_DAMAGE_OVERRIDE | PO_BANK5_CONTACT_FLAG_COUNTER_WINDOW;
	}
	else if(base_hit_kind == PO_BANK5_CONTACT_HIT_STAR && special_counter != 0)
	{
		*damage_override = tyson != 0 ? 12 : 10;
		*score_override = tyson != 0 ? 900 : 700;
		vm->last_flags |= PO_BANK5_CONTACT_FLAG_DAMAGE_OVERRIDE | PO_BANK5_CONTACT_FLAG_SPECIAL;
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
	vm->last_result = PO_BANK5_CONTACT_RESULT_BANK5_RULE;
	return hit_kind;
}
