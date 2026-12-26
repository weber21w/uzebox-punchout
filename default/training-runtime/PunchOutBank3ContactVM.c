#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutBank3ContactVM.h"

void PO_Bank3ContactVM_Init(PO_Bank3ContactVM *vm)
{
	memset(vm, 0, sizeof(PO_Bank3ContactVM));
}

u8 PO_Bank3ContactVM_IsActive(u8 body_bank, u8 matchup)
{
	if(body_bank != PO_BANK3_CONTACT_BODY_BANK)
	{
		return 0;
	}
	return (matchup == PO_BANK3_CONTACT_MATCHUP_BULL_DEMO ||
		matchup == PO_BANK3_CONTACT_MATCHUP_SANDMAN ||
		matchup == PO_BANK3_CONTACT_MATCHUP_BULL_2 ||
		matchup == PO_BANK3_CONTACT_MATCHUP_BULL_1) ? 1 : 0;
}

static u8 IsBullMatchup(u8 matchup)
{
	return matchup == PO_BANK3_CONTACT_MATCHUP_BULL_DEMO ||
		matchup == PO_BANK3_CONTACT_MATCHUP_BULL_2 ||
		matchup == PO_BANK3_CONTACT_MATCHUP_BULL_1 ? 1 : 0;
}

static void CaptureCommon(PO_Bank3ContactVM *vm, u8 matchup, u8 window_class, u8 side_effects, u8 opponent_action)
{
	vm->last_matchup = matchup;
	vm->last_window_class = window_class;
	vm->last_side_effects = side_effects;
	vm->last_opponent_action = opponent_action;
	vm->last_flags = PO_BANK3_CONTACT_FLAG_ACTIVE | PO_BANK3_CONTACT_FLAG_PROVISIONAL;
	if(IsBullMatchup(matchup) != 0)
	{
		vm->last_flags |= PO_BANK3_CONTACT_FLAG_BULL;
	}
	else
	{
		vm->last_flags |= PO_BANK3_CONTACT_FLAG_SANDMAN;
	}
	if(window_class == PO_BANK3_CONTACT_WINDOW_CHARGE || opponent_action == PO_BANK3_CONTACT_OPP_SPECIAL ||
		(side_effects & PO_BANK3_CONTACT_SIDE_SPECIAL) != 0)
	{
		vm->last_flags |= PO_BANK3_CONTACT_FLAG_CHARGE;
	}
	if((side_effects & PO_BANK3_CONTACT_SIDE_COUNTER) != 0)
	{
		vm->last_flags |= PO_BANK3_CONTACT_FLAG_COUNTER_WINDOW;
	}
}

static u8 SideDodgeAvoids(u8 mac_action)
{
	return mac_action == PO_BANK3_CONTACT_ACTION_DODGE_LEFT || mac_action == PO_BANK3_CONTACT_ACTION_DODGE_RIGHT ? 1 : 0;
}

static u8 BullChargeCounterAvoids(u8 mac_action)
{
	if(mac_action == PO_BANK3_CONTACT_ACTION_LEFT_BODY || mac_action == PO_BANK3_CONTACT_ACTION_RIGHT_BODY ||
		mac_action == PO_BANK3_CONTACT_ACTION_LEFT_HEAD || mac_action == PO_BANK3_CONTACT_ACTION_RIGHT_HEAD ||
		mac_action == PO_BANK3_CONTACT_ACTION_STAR_PUNCH)
	{
		return 1;
	}
	return SideDodgeAvoids(mac_action);
}

u8 PO_Bank3ContactVM_ComputeAvoids(PO_Bank3ContactVM *vm,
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
	vm->last_avoid_rule = PO_BANK3_CONTACT_AVOID_BASE;

	if(PO_Bank3ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK3_CONTACT_RESULT_BASE_RULE;
		return base_avoids;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, opponent_action);
	avoids = base_avoids;

	if(IsBullMatchup(matchup) != 0 &&
		(window_class == PO_BANK3_CONTACT_WINDOW_CHARGE || opponent_action == PO_BANK3_CONTACT_OPP_SPECIAL))
	{
		/* Provisional: a charge can be stopped by a committed punch, otherwise side-dodgeable. */
		avoids = BullChargeCounterAvoids(mac_action);
		vm->last_avoid_rule = PO_BANK3_CONTACT_AVOID_CHARGE_COUNTER;
		vm->last_flags |= PO_BANK3_CONTACT_FLAG_AVOID_OVERRIDE;
	}
	else if(IsBullMatchup(matchup) == 0 && opponent_action == PO_BANK3_CONTACT_OPP_SPECIAL)
	{
		avoids = SideDodgeAvoids(mac_action);
		vm->last_avoid_rule = PO_BANK3_CONTACT_AVOID_SIDE_DODGE;
		vm->last_flags |= PO_BANK3_CONTACT_FLAG_AVOID_OVERRIDE;
	}
	else if(window_class == PO_BANK3_CONTACT_WINDOW_HEAVY || opponent_action == PO_BANK3_CONTACT_OPP_UPPERCUT)
	{
		avoids = mac_action == PO_BANK3_CONTACT_ACTION_DUCK ? 1 : 0;
		vm->last_avoid_rule = PO_BANK3_CONTACT_AVOID_DUCK;
		vm->last_flags |= PO_BANK3_CONTACT_FLAG_AVOID_OVERRIDE;
	}

	vm->last_final_avoids = avoids;
	vm->last_result = PO_BANK3_CONTACT_RESULT_BANK3_RULE;
	return avoids;
}

u8 PO_Bank3ContactVM_ComputeDamage(PO_Bank3ContactVM *vm,
	u8 body_bank,
	u8 matchup,
	u8 window_class,
	u8 side_effects,
	u8 opponent_action,
	u8 base_damage)
{
	u8 damage;

	vm->last_damage = base_damage;
	if(PO_Bank3ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK3_CONTACT_RESULT_BASE_RULE;
		return base_damage;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, opponent_action);
	damage = base_damage;

	if(IsBullMatchup(matchup) != 0)
	{
		if(window_class == PO_BANK3_CONTACT_WINDOW_CHARGE || opponent_action == PO_BANK3_CONTACT_OPP_SPECIAL)
		{
			damage = 12;
		}
		else if(window_class == PO_BANK3_CONTACT_WINDOW_HEAVY || opponent_action == PO_BANK3_CONTACT_OPP_UPPERCUT)
		{
			damage = 8;
		}
		else if(opponent_action == PO_BANK3_CONTACT_OPP_HOOK_LEFT || opponent_action == PO_BANK3_CONTACT_OPP_HOOK_RIGHT)
		{
			damage = 6;
		}
	}
	else
	{
		if(opponent_action == PO_BANK3_CONTACT_OPP_UPPERCUT)
		{
			damage = 10;
		}
		else if(window_class == PO_BANK3_CONTACT_WINDOW_HEAVY || opponent_action == PO_BANK3_CONTACT_OPP_SPECIAL)
		{
			damage = 12;
		}
		else if(opponent_action == PO_BANK3_CONTACT_OPP_HOOK_LEFT || opponent_action == PO_BANK3_CONTACT_OPP_HOOK_RIGHT)
		{
			damage = 8;
		}
		else if(opponent_action == PO_BANK3_CONTACT_OPP_JAB_LEFT || opponent_action == PO_BANK3_CONTACT_OPP_JAB_RIGHT)
		{
			damage = 6;
		}
	}

	if(damage != base_damage)
	{
		vm->last_flags |= PO_BANK3_CONTACT_FLAG_DAMAGE_OVERRIDE;
	}
	vm->last_damage = damage;
	vm->last_result = PO_BANK3_CONTACT_RESULT_BANK3_RULE;
	return damage;
}

u8 PO_Bank3ContactVM_OnMacHit(PO_Bank3ContactVM *vm,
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
	u8 bull;
	u8 charge_counter;
	u8 counter_window;

	vm->last_mac_action = mac_action;
	vm->last_hit_kind = base_hit_kind;
	vm->last_score_hi = 0;
	vm->last_score_lo = 0;

	if(PO_Bank3ContactVM_IsActive(body_bank, matchup) == 0)
	{
		vm->last_result = PO_BANK3_CONTACT_RESULT_BASE_RULE;
		return base_hit_kind;
	}

	CaptureCommon(vm, matchup, window_class, side_effects, 0);
	hit_kind = base_hit_kind;
	bull = IsBullMatchup(matchup);
	charge_counter = (bull != 0 && (window_class == PO_BANK3_CONTACT_WINDOW_CHARGE ||
		(side_effects & PO_BANK3_CONTACT_SIDE_SPECIAL) != 0)) ? 1 : 0;
	counter_window = (base_hit_kind == PO_BANK3_CONTACT_HIT_COUNTER ||
		(side_effects & PO_BANK3_CONTACT_SIDE_COUNTER) != 0 || charge_counter != 0) ? 1 : 0;

	if(counter_window != 0 && base_hit_kind != PO_BANK3_CONTACT_HIT_STAR)
	{
		hit_kind = PO_BANK3_CONTACT_HIT_COUNTER;
		if(charge_counter != 0)
		{
			*damage_override = 6;
			*score_override = 700;
			vm->last_flags |= PO_BANK3_CONTACT_FLAG_CHARGE;
		}
		else
		{
			*damage_override = bull != 0 ? 4 : 3;
			*score_override = bull != 0 ? 400 : 300;
		}
		vm->last_flags |= PO_BANK3_CONTACT_FLAG_DAMAGE_OVERRIDE | PO_BANK3_CONTACT_FLAG_COUNTER_WINDOW;
	}
	else if(base_hit_kind == PO_BANK3_CONTACT_HIT_STAR && (charge_counter != 0 ||
		window_class == PO_BANK3_CONTACT_WINDOW_HEAVY))
	{
		*damage_override = charge_counter != 0 ? 10 : 8;
		*score_override = charge_counter != 0 ? 800 : 500;
		vm->last_flags |= PO_BANK3_CONTACT_FLAG_DAMAGE_OVERRIDE;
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
	vm->last_result = PO_BANK3_CONTACT_RESULT_BANK3_RULE;
	return hit_kind;
}
