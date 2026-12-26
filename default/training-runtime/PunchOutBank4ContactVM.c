#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutBank4ContactVM.h"

void PO_Bank4ContactVM_Init(PO_Bank4ContactVM *vm)
{
	memset(vm, 0, sizeof(PO_Bank4ContactVM));
}

u8 PO_Bank4ContactVM_IsActive(u8 body_bank, u8 matchup)
{
	if(body_bank != PO_BANK4_CONTACT_BODY_BANK)
	{
		return 0;
	}
	return (matchup == PO_BANK4_CONTACT_MATCHUP_SODA || matchup == PO_BANK4_CONTACT_MATCHUP_MACHO) ? 1 : 0;
}

static u8 IsMacho(u8 matchup)
{
	return matchup == PO_BANK4_CONTACT_MATCHUP_MACHO ? 1 : 0;
}

static void CaptureCommon(PO_Bank4ContactVM *vm, u8 matchup, u8 window_class, u8 side_effects, u8 opponent_action)
{
	vm->last_matchup = matchup;
	vm->last_window_class = window_class;
	vm->last_side_effects = side_effects;
	vm->last_opponent_action = opponent_action;
	vm->last_flags = PO_BANK4_CONTACT_FLAG_ACTIVE | PO_BANK4_CONTACT_FLAG_PROVISIONAL;
	if(IsMacho(matchup) != 0)
	{
		vm->last_flags |= PO_BANK4_CONTACT_FLAG_MACHO;
	}
	else
	{
		vm->last_flags |= PO_BANK4_CONTACT_FLAG_SODA;
	}
	if(window_class == PO_BANK4_CONTACT_WINDOW_SPECIAL || window_class == PO_BANK4_CONTACT_WINDOW_SPIN ||
		opponent_action == PO_BANK4_CONTACT_OPP_SPECIAL ||
		(side_effects & (PO_BANK4_CONTACT_SIDE_SPECIAL | PO_BANK4_CONTACT_SIDE_SODA_RUSH | PO_BANK4_CONTACT_SIDE_MACHO_SPIN)) != 0)
	{
		vm->last_flags |= PO_BANK4_CONTACT_FLAG_SPECIAL;
	}
	if((side_effects & PO_BANK4_CONTACT_SIDE_COUNTER) != 0)
	{
		vm->last_flags |= PO_BANK4_CONTACT_FLAG_COUNTER_WINDOW;
	}
}

static u8 SideDodgeAvoids(u8 mac_action)
{
	return mac_action == PO_BANK4_CONTACT_ACTION_DODGE_LEFT || mac_action == PO_BANK4_CONTACT_ACTION_DODGE_RIGHT ? 1 : 0;
}

static u8 DuckAvoids(u8 mac_action)
{
	return mac_action == PO_BANK4_CONTACT_ACTION_DUCK ? 1 : 0;
}

static u8 BlockOrDodgeAvoids(u8 mac_action)
{
	if(mac_action == PO_BANK4_CONTACT_ACTION_BLOCK)
	{
		return 1;
	}
	return SideDodgeAvoids(mac_action);
}

u8 PO_Bank4ContactVM_ComputeAvoids(PO_Bank4ContactVM *vm,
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
	vm->last_avoid_rule = PO_BANK4_CONTACT_AVOID_BASE;

	if(PO_Bank4ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK4_CONTACT_RESULT_BASE_RULE;
		return base_avoids;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, opponent_action);
	avoids = base_avoids;

	if(IsMacho(matchup) != 0 && (window_class == PO_BANK4_CONTACT_WINDOW_SPIN || opponent_action == PO_BANK4_CONTACT_OPP_SPECIAL))
	{
		avoids = SideDodgeAvoids(mac_action);
		vm->last_avoid_rule = PO_BANK4_CONTACT_AVOID_SIDE_DODGE;
		vm->last_flags |= PO_BANK4_CONTACT_FLAG_AVOID_OVERRIDE;
	}
	else if(window_class == PO_BANK4_CONTACT_WINDOW_SPECIAL || (side_effects & PO_BANK4_CONTACT_SIDE_SODA_RUSH) != 0)
	{
		avoids = BlockOrDodgeAvoids(mac_action);
		vm->last_avoid_rule = PO_BANK4_CONTACT_AVOID_BLOCK_OR_DODGE;
		vm->last_flags |= PO_BANK4_CONTACT_FLAG_AVOID_OVERRIDE;
	}
	else if(window_class == PO_BANK4_CONTACT_WINDOW_HEAVY || opponent_action == PO_BANK4_CONTACT_OPP_UPPERCUT)
	{
		avoids = DuckAvoids(mac_action);
		vm->last_avoid_rule = PO_BANK4_CONTACT_AVOID_DUCK;
		vm->last_flags |= PO_BANK4_CONTACT_FLAG_AVOID_OVERRIDE;
	}

	vm->last_final_avoids = avoids;
	vm->last_result = PO_BANK4_CONTACT_RESULT_BANK4_RULE;
	return avoids;
}

u8 PO_Bank4ContactVM_ComputeDamage(PO_Bank4ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 side_effects,
	u8 opponent_action,
	u8 base_damage)
{
	u8 damage;

	vm->last_damage = base_damage;
	if(PO_Bank4ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK4_CONTACT_RESULT_BASE_RULE;
		return base_damage;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, opponent_action);
	damage = base_damage;

	if(IsMacho(matchup) != 0)
	{
		if(window_class == PO_BANK4_CONTACT_WINDOW_SPIN || opponent_action == PO_BANK4_CONTACT_OPP_SPECIAL)
		{
			damage = 14;
		}
		else if(window_class == PO_BANK4_CONTACT_WINDOW_HEAVY || opponent_action == PO_BANK4_CONTACT_OPP_UPPERCUT)
		{
			damage = 10;
		}
		else if(opponent_action == PO_BANK4_CONTACT_OPP_HOOK_LEFT || opponent_action == PO_BANK4_CONTACT_OPP_HOOK_RIGHT)
		{
			damage = 8;
		}
	}
	else
	{
		if(window_class == PO_BANK4_CONTACT_WINDOW_SPECIAL || (side_effects & PO_BANK4_CONTACT_SIDE_SODA_RUSH) != 0)
		{
			damage = 10;
		}
		else if(window_class == PO_BANK4_CONTACT_WINDOW_HEAVY || opponent_action == PO_BANK4_CONTACT_OPP_UPPERCUT)
		{
			damage = 8;
		}
		else if(opponent_action == PO_BANK4_CONTACT_OPP_HOOK_LEFT || opponent_action == PO_BANK4_CONTACT_OPP_HOOK_RIGHT)
		{
			damage = 6;
		}
	}

	if(damage != base_damage)
	{
		vm->last_flags |= PO_BANK4_CONTACT_FLAG_DAMAGE_OVERRIDE;
	}
	vm->last_damage = damage;
	vm->last_result = PO_BANK4_CONTACT_RESULT_BANK4_RULE;
	return damage;
}

u8 PO_Bank4ContactVM_OnMacHit(PO_Bank4ContactVM *vm,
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
	u8 macho;
	u8 special_counter;
	u8 counter_window;

	vm->last_mac_action = mac_action;
	vm->last_hit_kind = base_hit_kind;
	vm->last_score_hi = 0;
	vm->last_score_lo = 0;

	if(PO_Bank4ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK4_CONTACT_RESULT_BASE_RULE;
		return base_hit_kind;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, 0);
	hit_kind = base_hit_kind;
	macho = IsMacho(matchup);
	special_counter = (window_class == PO_BANK4_CONTACT_WINDOW_SPECIAL ||
		window_class == PO_BANK4_CONTACT_WINDOW_SPIN ||
		(side_effects & (PO_BANK4_CONTACT_SIDE_SPECIAL | PO_BANK4_CONTACT_SIDE_SODA_RUSH | PO_BANK4_CONTACT_SIDE_MACHO_SPIN)) != 0) ? 1 : 0;
	counter_window = (base_hit_kind == PO_BANK4_CONTACT_HIT_COUNTER ||
		(side_effects & PO_BANK4_CONTACT_SIDE_COUNTER) != 0 || special_counter != 0) ? 1 : 0;

	if(counter_window != 0 && base_hit_kind != PO_BANK4_CONTACT_HIT_STAR)
	{
		hit_kind = PO_BANK4_CONTACT_HIT_COUNTER;
		*damage_override = macho != 0 && special_counter != 0 ? 5 : 4;
		*score_override = macho != 0 && special_counter != 0 ? 600 : 400;
		vm->last_flags |= PO_BANK4_CONTACT_FLAG_DAMAGE_OVERRIDE | PO_BANK4_CONTACT_FLAG_COUNTER_WINDOW;
	}
	else if(base_hit_kind == PO_BANK4_CONTACT_HIT_STAR && special_counter != 0)
	{
		*damage_override = macho != 0 ? 10 : 9;
		*score_override = macho != 0 ? 700 : 600;
		vm->last_flags |= PO_BANK4_CONTACT_FLAG_DAMAGE_OVERRIDE | PO_BANK4_CONTACT_FLAG_SPECIAL;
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
	vm->last_result = PO_BANK4_CONTACT_RESULT_BANK4_RULE;
	return hit_kind;
}
