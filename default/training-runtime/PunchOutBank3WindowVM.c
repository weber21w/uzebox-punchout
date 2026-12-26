#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutBank3WindowVM.h"

void PO_Bank3Window_Clear(PO_Bank3WindowState *state)
{
	memset(state, 0, sizeof(PO_Bank3WindowState));
}

u8 PO_Bank3Window_IsActive(u8 body_bank, u8 matchup)
{
	if(body_bank != PO_BANK3_WINDOW_BODY_BANK)
	{
		return 0;
	}

	return (matchup == PO_BANK3_WINDOW_MATCHUP_BULL_DEMO ||
		matchup == PO_BANK3_WINDOW_MATCHUP_SANDMAN ||
		matchup == PO_BANK3_WINDOW_MATCHUP_BULL_2 ||
		matchup == PO_BANK3_WINDOW_MATCHUP_BULL_1) ? 1 : 0;
}

static u8 IsBullMatchup(u8 matchup)
{
	return matchup == PO_BANK3_WINDOW_MATCHUP_BULL_DEMO ||
		matchup == PO_BANK3_WINDOW_MATCHUP_BULL_2 ||
		matchup == PO_BANK3_WINDOW_MATCHUP_BULL_1 ? 1 : 0;
}

static void SetIdle(PO_Bank3WindowState *state)
{
	state->window_class = PO_BANK3_WINDOW_CLASS_IDLE;
	state->source = PO_BANK3_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK3_WINDOW_ACTION_IDLE;
	state->flags = PO_BANK3_WINDOW_FLAG_CAN_BE_HIT | PO_BANK3_WINDOW_FLAG_BODY_OPEN | PO_BANK3_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 1;
}

static void SetRecover(PO_Bank3WindowState *state)
{
	state->window_class = PO_BANK3_WINDOW_CLASS_RECOVER;
	state->source = PO_BANK3_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK3_WINDOW_ACTION_IDLE;
	state->flags = PO_BANK3_WINDOW_FLAG_CAN_BE_HIT | PO_BANK3_WINDOW_FLAG_BODY_OPEN |
		PO_BANK3_WINDOW_FLAG_HEAD_OPEN | PO_BANK3_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 2;
}

static void SetTell(PO_Bank3WindowState *state)
{
	state->window_class = PO_BANK3_WINDOW_CLASS_TELL;
	state->source = PO_BANK3_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK3_WINDOW_ACTION_TELL;
	state->flags = PO_BANK3_WINDOW_FLAG_CAN_BE_HIT | PO_BANK3_WINDOW_FLAG_BODY_OPEN |
		PO_BANK3_WINDOW_FLAG_HEAD_OPEN | PO_BANK3_WINDOW_FLAG_MAJOR_TELL | PO_BANK3_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 2;
}

static void SetAttack(PO_Bank3WindowState *state, u8 action)
{
	state->window_class = PO_BANK3_WINDOW_CLASS_ATTACK;
	state->source = PO_BANK3_WINDOW_SOURCE_FRAME_CODE;
	state->action = action;
	state->flags = PO_BANK3_WINDOW_FLAG_CAN_HIT_MAC | PO_BANK3_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 2;
}

static void SetHeavy(PO_Bank3WindowState *state, u8 action)
{
	state->window_class = PO_BANK3_WINDOW_CLASS_HEAVY;
	state->source = PO_BANK3_WINDOW_SOURCE_FRAME_CODE;
	state->action = action;
	state->flags = PO_BANK3_WINDOW_FLAG_CAN_HIT_MAC | PO_BANK3_WINDOW_FLAG_MAJOR_TELL |
		PO_BANK3_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 2;
}

static void SetCharge(PO_Bank3WindowState *state, u8 active)
{
	if(active != 0)
	{
		state->window_class = PO_BANK3_WINDOW_CLASS_CHARGE;
		state->source = PO_BANK3_WINDOW_SOURCE_SPECIAL;
		state->action = PO_BANK3_WINDOW_ACTION_SPECIAL;
		state->flags = PO_BANK3_WINDOW_FLAG_CAN_HIT_MAC | PO_BANK3_WINDOW_FLAG_CHARGE |
			PO_BANK3_WINDOW_FLAG_PROVISIONAL;
	}
	else
	{
		state->window_class = PO_BANK3_WINDOW_CLASS_TELL;
		state->source = PO_BANK3_WINDOW_SOURCE_SPECIAL;
		state->action = PO_BANK3_WINDOW_ACTION_TELL;
		state->flags = PO_BANK3_WINDOW_FLAG_MAJOR_TELL | PO_BANK3_WINDOW_FLAG_COUNTER_STAR |
			PO_BANK3_WINDOW_FLAG_CHARGE | PO_BANK3_WINDOW_FLAG_PROVISIONAL;
	}
	state->duration = 1;
	state->confidence = 2;
}

static void ApplyBullFrameCodeRules(u8 code, PO_Bank3WindowState *state)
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
	case 0x12:
		SetCharge(state, 0);
		break;
	case 0x15:
		SetAttack(state, PO_BANK3_WINDOW_ACTION_HOOK_LEFT);
		break;
	case 0x16:
		SetAttack(state, PO_BANK3_WINDOW_ACTION_HOOK_RIGHT);
		break;
	case 0x17:
		SetHeavy(state, PO_BANK3_WINDOW_ACTION_UPPERCUT);
		break;
	case 0x19:
		SetAttack(state, PO_BANK3_WINDOW_ACTION_UPPERCUT);
		break;
	case 0x1A:
	case 0x1C:
		SetCharge(state, 1);
		break;
	case 0x40:
		SetCharge(state, 0);
		state->flags |= PO_BANK3_WINDOW_FLAG_COUNTER_STAR;
		break;
	case 0x41:
		SetRecover(state);
		state->flags |= PO_BANK3_WINDOW_FLAG_COUNTER_STAR;
		break;
	default:
		state->window_class = PO_BANK3_WINDOW_CLASS_UNKNOWN;
		state->source = PO_BANK3_WINDOW_SOURCE_FRAME_CODE;
		state->action = PO_BANK3_WINDOW_ACTION_IDLE;
		state->flags = PO_BANK3_WINDOW_FLAG_CAN_BE_HIT | PO_BANK3_WINDOW_FLAG_BODY_OPEN |
			PO_BANK3_WINDOW_FLAG_PROVISIONAL;
		state->duration = 1;
		state->confidence = 0;
		break;
	}
}

static void ApplySandmanFrameCodeRules(u8 code, PO_Bank3WindowState *state)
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
		SetAttack(state, PO_BANK3_WINDOW_ACTION_JAB_LEFT);
		break;
	case 0x16:
		SetAttack(state, PO_BANK3_WINDOW_ACTION_JAB_RIGHT);
		break;
	case 0x17:
		SetAttack(state, PO_BANK3_WINDOW_ACTION_HOOK_LEFT);
		break;
	case 0x18:
		SetAttack(state, PO_BANK3_WINDOW_ACTION_HOOK_RIGHT);
		break;
	case 0x19:
		SetHeavy(state, PO_BANK3_WINDOW_ACTION_UPPERCUT);
		break;
	case 0x1A:
	case 0x1B:
	case 0x1C:
	case 0x1D:
		SetHeavy(state, PO_BANK3_WINDOW_ACTION_SPECIAL);
		break;
	case 0x1F:
		SetRecover(state);
		break;
	case 0x40:
		SetTell(state);
		state->flags |= PO_BANK3_WINDOW_FLAG_COUNTER_STAR;
		break;
	case 0x41:
		SetRecover(state);
		state->flags |= PO_BANK3_WINDOW_FLAG_COUNTER_STAR;
		break;
	default:
		state->window_class = PO_BANK3_WINDOW_CLASS_UNKNOWN;
		state->source = PO_BANK3_WINDOW_SOURCE_FRAME_CODE;
		state->action = PO_BANK3_WINDOW_ACTION_IDLE;
		state->flags = PO_BANK3_WINDOW_FLAG_CAN_BE_HIT | PO_BANK3_WINDOW_FLAG_BODY_OPEN |
			PO_BANK3_WINDOW_FLAG_PROVISIONAL;
		state->duration = 1;
		state->confidence = 0;
		break;
	}
}

static void ApplySideEffects(PO_FrameCommandVM *frame_vm, PO_Bank3WindowState *state)
{
	if(frame_vm->last_result == PO_FRAMECMD_RESULT_UNPROVEN_CODE ||
		frame_vm->last_result == PO_FRAMECMD_RESULT_MISSING_STREAM)
	{
		state->side_effects |= PO_BANK3_SIDE_UNPROVEN;
		state->source = PO_BANK3_WINDOW_SOURCE_REJECTED;
		state->confidence = 0;
		return;
	}

	if(frame_vm->last_80 == 0x08 || frame_vm->last_80 == 0x10 || frame_vm->last_80 == 0x18)
	{
		state->side_effects |= PO_BANK3_SIDE_80_TELL;
		if(state->window_class != PO_BANK3_WINDOW_CLASS_ATTACK &&
			state->window_class != PO_BANK3_WINDOW_CLASS_CHARGE &&
			state->window_class != PO_BANK3_WINDOW_CLASS_HEAVY)
		{
			state->window_class = PO_BANK3_WINDOW_CLASS_TELL;
			state->action = PO_BANK3_WINDOW_ACTION_TELL;
			state->flags |= PO_BANK3_WINDOW_FLAG_MAJOR_TELL;
			state->source = PO_BANK3_WINDOW_SOURCE_SIDE_EFFECT;
			if(state->confidence < 2)
			{
				state->confidence = 2;
			}
		}
	}

	if(frame_vm->last_91 == 0x82 || frame_vm->last_91 == 0x83)
	{
		state->side_effects |= PO_BANK3_SIDE_91_SPECIAL;
		if(state->window_class == PO_BANK3_WINDOW_CLASS_ATTACK ||
			state->window_class == PO_BANK3_WINDOW_CLASS_HEAVY ||
			state->window_class == PO_BANK3_WINDOW_CLASS_CHARGE)
		{
			state->flags |= PO_BANK3_WINDOW_FLAG_CHARGE;
			state->source = PO_BANK3_WINDOW_SOURCE_SIDE_EFFECT;
			state->confidence = 2;
		}
	}

	if(frame_vm->last_52 != 0 || frame_vm->last_53 != 0)
	{
		state->side_effects |= PO_BANK3_SIDE_52_PENDING;
		if(state->window_class != PO_BANK3_WINDOW_CLASS_ATTACK &&
			state->window_class != PO_BANK3_WINDOW_CLASS_CHARGE &&
			state->window_class != PO_BANK3_WINDOW_CLASS_HEAVY)
		{
			state->flags |= PO_BANK3_WINDOW_FLAG_CAN_BE_HIT | PO_BANK3_WINDOW_FLAG_HEAD_OPEN;
			if(state->window_class == PO_BANK3_WINDOW_CLASS_IDLE)
			{
				state->window_class = PO_BANK3_WINDOW_CLASS_RECOVER;
			}
		}
	}

	if(frame_vm->last_97 != 0)
	{
		state->side_effects |= PO_BANK3_SIDE_97_COUNTER;
		if(state->window_class != PO_BANK3_WINDOW_CLASS_ATTACK &&
			state->window_class != PO_BANK3_WINDOW_CLASS_CHARGE &&
			state->window_class != PO_BANK3_WINDOW_CLASS_HEAVY)
		{
			state->flags |= PO_BANK3_WINDOW_FLAG_COUNTER_STAR;
		}
	}

	if(frame_vm->last_92 != 0)
	{
		state->duration = frame_vm->last_92;
	}
}

void PO_Bank3Window_Classify(u8 body_bank, u8 matchup, u8 frame_code, PO_FrameCommandVM *frame_vm, PO_Bank3WindowState *state)
{
	u8 code;

	PO_Bank3Window_Clear(state);
	code = (u8)(frame_code & 0x7F);
	state->frame_code = code;

	if(PO_Bank3Window_IsActive(body_bank, matchup) == 0)
	{
		return;
	}

	if(IsBullMatchup(matchup) != 0)
	{
		ApplyBullFrameCodeRules(code, state);
	}
	else
	{
		ApplySandmanFrameCodeRules(code, state);
	}
	ApplySideEffects(frame_vm, state);
}
