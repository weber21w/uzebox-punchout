#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutBank4WindowVM.h"

void PO_Bank4Window_Clear(PO_Bank4WindowState *state)
{
	memset(state, 0, sizeof(PO_Bank4WindowState));
}

u8 PO_Bank4Window_IsActive(u8 body_bank, u8 matchup)
{
	if(body_bank != PO_BANK4_WINDOW_BODY_BANK)
	{
		return 0;
	}
	return (matchup == PO_BANK4_WINDOW_MATCHUP_SODA || matchup == PO_BANK4_WINDOW_MATCHUP_MACHO) ? 1 : 0;
}

static u8 IsMacho(u8 matchup)
{
	return matchup == PO_BANK4_WINDOW_MATCHUP_MACHO ? 1 : 0;
}

static void SetIdle(PO_Bank4WindowState *state)
{
	state->window_class = PO_BANK4_WINDOW_CLASS_IDLE;
	state->source = PO_BANK4_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK4_WINDOW_ACTION_IDLE;
	state->flags = PO_BANK4_WINDOW_FLAG_CAN_BE_HIT | PO_BANK4_WINDOW_FLAG_BODY_OPEN | PO_BANK4_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 1;
}

static void SetRecover(PO_Bank4WindowState *state)
{
	state->window_class = PO_BANK4_WINDOW_CLASS_RECOVER;
	state->source = PO_BANK4_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK4_WINDOW_ACTION_IDLE;
	state->flags = PO_BANK4_WINDOW_FLAG_CAN_BE_HIT | PO_BANK4_WINDOW_FLAG_BODY_OPEN |
		PO_BANK4_WINDOW_FLAG_HEAD_OPEN | PO_BANK4_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 2;
}

static void SetTell(PO_Bank4WindowState *state)
{
	state->window_class = PO_BANK4_WINDOW_CLASS_TELL;
	state->source = PO_BANK4_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK4_WINDOW_ACTION_TELL;
	state->flags = PO_BANK4_WINDOW_FLAG_CAN_BE_HIT | PO_BANK4_WINDOW_FLAG_BODY_OPEN |
		PO_BANK4_WINDOW_FLAG_HEAD_OPEN | PO_BANK4_WINDOW_FLAG_MAJOR_TELL | PO_BANK4_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 2;
}

static void SetAttack(PO_Bank4WindowState *state, u8 action)
{
	state->window_class = PO_BANK4_WINDOW_CLASS_ATTACK;
	state->source = PO_BANK4_WINDOW_SOURCE_FRAME_CODE;
	state->action = action;
	state->flags = PO_BANK4_WINDOW_FLAG_CAN_HIT_MAC | PO_BANK4_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 2;
}

static void SetHeavy(PO_Bank4WindowState *state, u8 action)
{
	state->window_class = PO_BANK4_WINDOW_CLASS_HEAVY;
	state->source = PO_BANK4_WINDOW_SOURCE_FRAME_CODE;
	state->action = action;
	state->flags = PO_BANK4_WINDOW_FLAG_CAN_HIT_MAC | PO_BANK4_WINDOW_FLAG_MAJOR_TELL |
		PO_BANK4_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 2;
}

static void SetSpecial(PO_Bank4WindowState *state, u8 spin)
{
	state->window_class = spin != 0 ? PO_BANK4_WINDOW_CLASS_SPIN : PO_BANK4_WINDOW_CLASS_SPECIAL;
	state->source = PO_BANK4_WINDOW_SOURCE_SPECIAL;
	state->action = PO_BANK4_WINDOW_ACTION_SPECIAL;
	state->flags = PO_BANK4_WINDOW_FLAG_CAN_HIT_MAC | PO_BANK4_WINDOW_FLAG_MAJOR_TELL |
		PO_BANK4_WINDOW_FLAG_PROVISIONAL;
	if(spin != 0)
	{
		state->flags |= PO_BANK4_WINDOW_FLAG_SPIN;
		state->side_effects |= PO_BANK4_EFFECT_MACHO_SPIN;
	}
	else
	{
		state->side_effects |= PO_BANK4_EFFECT_SODA_RUSH;
	}
	state->duration = 1;
	state->confidence = 2;
}

static void SetUnknown(PO_Bank4WindowState *state)
{
	state->window_class = PO_BANK4_WINDOW_CLASS_UNKNOWN;
	state->source = PO_BANK4_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK4_WINDOW_ACTION_IDLE;
	state->flags = PO_BANK4_WINDOW_FLAG_CAN_BE_HIT | PO_BANK4_WINDOW_FLAG_BODY_OPEN | PO_BANK4_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 0;
}

static void ApplySodaFrameCodeRules(u8 code, PO_Bank4WindowState *state)
{
	SetIdle(state);
	switch(code)
	{
	case 0x01:
		SetIdle(state);
		break;
	case 0x02:
		SetRecover(state);
		break;
	case 0x10:
		SetTell(state);
		state->flags |= PO_BANK4_WINDOW_FLAG_COUNTER_STAR;
		break;
	case 0x15:
		SetAttack(state, PO_BANK4_WINDOW_ACTION_HOOK_LEFT);
		break;
	case 0x16:
		SetAttack(state, PO_BANK4_WINDOW_ACTION_HOOK_RIGHT);
		break;
	case 0x17:
	case 0x18:
		SetHeavy(state, PO_BANK4_WINDOW_ACTION_UPPERCUT);
		break;
	case 0x19:
		SetSpecial(state, 0);
		break;
	case 0x1A:
		SetAttack(state, PO_BANK4_WINDOW_ACTION_HOOK_RIGHT);
		state->side_effects |= PO_BANK4_EFFECT_SODA_RUSH;
		break;
	case 0x40:
		SetTell(state);
		state->flags |= PO_BANK4_WINDOW_FLAG_COUNTER_STAR;
		break;
	case 0x41:
		SetRecover(state);
		state->flags |= PO_BANK4_WINDOW_FLAG_COUNTER_STAR;
		break;
	default:
		SetUnknown(state);
		break;
	}
}

static void ApplyMachoFrameCodeRules(u8 code, PO_Bank4WindowState *state)
{
	SetIdle(state);
	switch(code)
	{
	case 0x01:
		SetIdle(state);
		break;
	case 0x02:
		SetRecover(state);
		break;
	case 0x10:
		SetTell(state);
		break;
	case 0x15:
		SetAttack(state, PO_BANK4_WINDOW_ACTION_HOOK_LEFT);
		break;
	case 0x17:
		SetAttack(state, PO_BANK4_WINDOW_ACTION_HOOK_RIGHT);
		break;
	case 0x18:
		SetHeavy(state, PO_BANK4_WINDOW_ACTION_UPPERCUT);
		break;
	case 0x19:
		SetSpecial(state, 1);
		break;
	case 0x1A:
	case 0x1B:
		SetSpecial(state, 1);
		break;
	case 0x40:
		SetTell(state);
		state->flags |= PO_BANK4_WINDOW_FLAG_COUNTER_STAR;
		break;
	case 0x41:
		SetRecover(state);
		state->flags |= PO_BANK4_WINDOW_FLAG_COUNTER_STAR;
		break;
	default:
		SetUnknown(state);
		break;
	}
}

static void ApplySideEffects(PO_FrameCommandVM *frame_vm, PO_Bank4WindowState *state)
{
	if(frame_vm->last_result == PO_FRAMECMD_RESULT_UNPROVEN_CODE ||
		frame_vm->last_result == PO_FRAMECMD_RESULT_MISSING_STREAM)
	{
		state->side_effects |= PO_BANK4_SIDE_UNPROVEN;
		state->source = PO_BANK4_WINDOW_SOURCE_REJECTED;
		state->confidence = 0;
		return;
	}

	if(frame_vm->last_80 == 0x08 || frame_vm->last_80 == 0x10 || frame_vm->last_80 == 0x18)
	{
		state->side_effects |= PO_BANK4_SIDE_80_TELL;
		if(state->window_class != PO_BANK4_WINDOW_CLASS_ATTACK &&
			state->window_class != PO_BANK4_WINDOW_CLASS_HEAVY &&
			state->window_class != PO_BANK4_WINDOW_CLASS_SPECIAL &&
			state->window_class != PO_BANK4_WINDOW_CLASS_SPIN)
		{
			state->window_class = PO_BANK4_WINDOW_CLASS_TELL;
			state->action = PO_BANK4_WINDOW_ACTION_TELL;
			state->flags |= PO_BANK4_WINDOW_FLAG_MAJOR_TELL;
			state->source = PO_BANK4_WINDOW_SOURCE_SIDE_EFFECT;
			state->confidence = 2;
		}
	}

	if(frame_vm->last_91 == 0x82 || frame_vm->last_91 == 0x83)
	{
		state->side_effects |= PO_BANK4_SIDE_91_SPECIAL;
		if(state->window_class == PO_BANK4_WINDOW_CLASS_ATTACK ||
			state->window_class == PO_BANK4_WINDOW_CLASS_HEAVY ||
			state->window_class == PO_BANK4_WINDOW_CLASS_SPECIAL ||
			state->window_class == PO_BANK4_WINDOW_CLASS_SPIN)
		{
			state->source = PO_BANK4_WINDOW_SOURCE_SIDE_EFFECT;
			state->confidence = 2;
		}
	}

	if(frame_vm->last_52 != 0 || frame_vm->last_53 != 0)
	{
		state->side_effects |= PO_BANK4_SIDE_52_PENDING;
		if(state->window_class == PO_BANK4_WINDOW_CLASS_IDLE)
		{
			state->window_class = PO_BANK4_WINDOW_CLASS_RECOVER;
			state->flags |= PO_BANK4_WINDOW_FLAG_CAN_BE_HIT | PO_BANK4_WINDOW_FLAG_HEAD_OPEN;
		}
	}

	if(frame_vm->last_97 != 0)
	{
		state->side_effects |= PO_BANK4_SIDE_97_COUNTER;
		if(state->window_class != PO_BANK4_WINDOW_CLASS_ATTACK &&
			state->window_class != PO_BANK4_WINDOW_CLASS_HEAVY &&
			state->window_class != PO_BANK4_WINDOW_CLASS_SPECIAL &&
			state->window_class != PO_BANK4_WINDOW_CLASS_SPIN)
		{
			state->flags |= PO_BANK4_WINDOW_FLAG_COUNTER_STAR;
		}
	}

	if(frame_vm->last_92 != 0)
	{
		state->duration = frame_vm->last_92;
	}
}

void PO_Bank4Window_Classify(u8 body_bank, u8 matchup, u8 frame_code, PO_FrameCommandVM *frame_vm, PO_Bank4WindowState *state)
{
	u8 code;

	PO_Bank4Window_Clear(state);
	code = (u8)(frame_code & 0x7F);
	state->frame_code = code;

	if(PO_Bank4Window_IsActive(body_bank, matchup) == 0)
	{
		return;
	}

	if(IsMacho(matchup) != 0)
	{
		ApplyMachoFrameCodeRules(code, state);
	}
	else
	{
		ApplySodaFrameCodeRules(code, state);
	}
	ApplySideEffects(frame_vm, state);
}
