#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutBank2WindowVM.h"

#define PO_BANK2_SIDE_80_TELL       0x01
#define PO_BANK2_SIDE_91_SPECIAL    0x02
#define PO_BANK2_SIDE_52_PENDING    0x04
#define PO_BANK2_SIDE_97_COUNTER    0x08
#define PO_BANK2_SIDE_UNPROVEN      0x10

void PO_Bank2Window_Clear(PO_Bank2WindowState *state)
{
	memset(state, 0, sizeof(PO_Bank2WindowState));
}

static void SetIdle(PO_Bank2WindowState *state)
{
	state->window_class = PO_BANK2_WINDOW_CLASS_IDLE;
	state->source = PO_BANK2_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK2_WINDOW_ACTION_IDLE;
	state->flags = PO_BANK2_WINDOW_FLAG_CAN_BE_HIT | PO_BANK2_WINDOW_FLAG_BODY_OPEN;
	state->duration = 1;
	state->confidence = 1;
}

static void SetRecover(PO_Bank2WindowState *state)
{
	state->window_class = PO_BANK2_WINDOW_CLASS_RECOVER;
	state->source = PO_BANK2_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK2_WINDOW_ACTION_IDLE;
	state->flags = PO_BANK2_WINDOW_FLAG_CAN_BE_HIT | PO_BANK2_WINDOW_FLAG_BODY_OPEN | PO_BANK2_WINDOW_FLAG_HEAD_OPEN;
	state->duration = 1;
	state->confidence = 2;
}

static void SetTell(PO_Bank2WindowState *state)
{
	state->window_class = PO_BANK2_WINDOW_CLASS_TELL;
	state->source = PO_BANK2_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK2_WINDOW_ACTION_TELL;
	state->flags = PO_BANK2_WINDOW_FLAG_CAN_BE_HIT | PO_BANK2_WINDOW_FLAG_BODY_OPEN |
		PO_BANK2_WINDOW_FLAG_HEAD_OPEN | PO_BANK2_WINDOW_FLAG_MAJOR_TELL;
	state->duration = 1;
	state->confidence = 2;
}

static void SetAttack(PO_Bank2WindowState *state, u8 action)
{
	state->window_class = PO_BANK2_WINDOW_CLASS_ATTACK;
	state->source = PO_BANK2_WINDOW_SOURCE_FRAME_CODE;
	state->action = action;
	state->flags = PO_BANK2_WINDOW_FLAG_CAN_HIT_MAC;
	state->duration = 1;
	state->confidence = 2;
}

static void SetSpecial(PO_Bank2WindowState *state)
{
	state->window_class = PO_BANK2_WINDOW_CLASS_SPECIAL;
	state->source = PO_BANK2_WINDOW_SOURCE_SPECIAL;
	state->action = PO_BANK2_WINDOW_ACTION_SPECIAL;
	state->flags = PO_BANK2_WINDOW_FLAG_CAN_HIT_MAC;
	state->duration = 1;
	state->confidence = 2;
}

static void ApplyFrameCodeRules(u8 matchup, u8 code, PO_Bank2WindowState *state)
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
	case 0x16:
		SetAttack(state, PO_BANK2_WINDOW_ACTION_JAB_LEFT);
		break;
	case 0x17:
		SetAttack(state, PO_BANK2_WINDOW_ACTION_JAB_RIGHT);
		break;
	case 0x18:
		if(matchup == PO_BANK2_WINDOW_MATCHUP_TIGER)
		{
			SetSpecial(state);
		}
		else
		{
			SetAttack(state, PO_BANK2_WINDOW_ACTION_HOOK_LEFT);
		}
		break;
	case 0x19:
		if(matchup == PO_BANK2_WINDOW_MATCHUP_TIGER)
		{
			SetSpecial(state);
		}
		else
		{
			SetAttack(state, PO_BANK2_WINDOW_ACTION_HOOK_RIGHT);
		}
		break;
	case 0x40:
		SetTell(state);
		state->flags |= PO_BANK2_WINDOW_FLAG_COUNTER_STAR;
		break;
	case 0x41:
		SetRecover(state);
		state->flags |= PO_BANK2_WINDOW_FLAG_COUNTER_STAR;
		break;
	default:
		state->window_class = PO_BANK2_WINDOW_CLASS_UNKNOWN;
		state->source = PO_BANK2_WINDOW_SOURCE_FRAME_CODE;
		state->action = PO_BANK2_WINDOW_ACTION_IDLE;
		state->flags = PO_BANK2_WINDOW_FLAG_CAN_BE_HIT | PO_BANK2_WINDOW_FLAG_BODY_OPEN;
		state->duration = 1;
		state->confidence = 0;
		break;
	}
}

static void ApplySideEffects(PO_FrameCommandVM *frame_vm, PO_Bank2WindowState *state)
{
	if(frame_vm->last_result == PO_FRAMECMD_RESULT_UNPROVEN_CODE ||
		frame_vm->last_result == PO_FRAMECMD_RESULT_MISSING_STREAM)
	{
		state->side_effects |= PO_BANK2_SIDE_UNPROVEN;
		state->source = PO_BANK2_WINDOW_SOURCE_REJECTED;
		state->confidence = 0;
		return;
	}

	if(frame_vm->last_80 == 0x08 || frame_vm->last_80 == 0x10)
	{
		state->side_effects |= PO_BANK2_SIDE_80_TELL;
		if(state->window_class != PO_BANK2_WINDOW_CLASS_ATTACK &&
			state->window_class != PO_BANK2_WINDOW_CLASS_SPECIAL)
		{
			state->window_class = PO_BANK2_WINDOW_CLASS_TELL;
			state->action = PO_BANK2_WINDOW_ACTION_TELL;
			state->flags |= PO_BANK2_WINDOW_FLAG_CAN_BE_HIT | PO_BANK2_WINDOW_FLAG_MAJOR_TELL;
			state->source = PO_BANK2_WINDOW_SOURCE_SIDE_EFFECT;
			if(state->confidence < 2)
			{
				state->confidence = 2;
			}
		}
	}

	if(frame_vm->last_91 == 0x82 || frame_vm->last_91 == 0x83)
	{
		state->side_effects |= PO_BANK2_SIDE_91_SPECIAL;
		if(state->window_class == PO_BANK2_WINDOW_CLASS_ATTACK ||
			state->window_class == PO_BANK2_WINDOW_CLASS_SPECIAL)
		{
			state->window_class = PO_BANK2_WINDOW_CLASS_SPECIAL;
			state->action = PO_BANK2_WINDOW_ACTION_SPECIAL;
			state->flags = PO_BANK2_WINDOW_FLAG_CAN_HIT_MAC;
			state->source = PO_BANK2_WINDOW_SOURCE_SIDE_EFFECT;
			state->confidence = 2;
		}
	}

	if(frame_vm->last_52 != 0 || frame_vm->last_53 != 0)
	{
		state->side_effects |= PO_BANK2_SIDE_52_PENDING;
		if(state->window_class != PO_BANK2_WINDOW_CLASS_ATTACK &&
			state->window_class != PO_BANK2_WINDOW_CLASS_SPECIAL)
		{
			state->flags |= PO_BANK2_WINDOW_FLAG_CAN_BE_HIT | PO_BANK2_WINDOW_FLAG_HEAD_OPEN;
			if(state->window_class == PO_BANK2_WINDOW_CLASS_IDLE)
			{
				state->window_class = PO_BANK2_WINDOW_CLASS_RECOVER;
			}
		}
	}

	if(frame_vm->last_97 != 0)
	{
		state->side_effects |= PO_BANK2_SIDE_97_COUNTER;
		if(state->window_class != PO_BANK2_WINDOW_CLASS_ATTACK &&
			state->window_class != PO_BANK2_WINDOW_CLASS_SPECIAL)
		{
			state->flags |= PO_BANK2_WINDOW_FLAG_COUNTER_STAR;
		}
	}

	if(frame_vm->last_92 != 0)
	{
		state->duration = frame_vm->last_92;
	}
}

void PO_Bank2Window_Classify(u8 matchup, u8 frame_code, PO_FrameCommandVM *frame_vm, PO_Bank2WindowState *state)
{
	u8 code;

	PO_Bank2Window_Clear(state);
	code = (u8)(frame_code & 0x7F);
	state->frame_code = code;
	ApplyFrameCodeRules(matchup, code, state);
	ApplySideEffects(frame_vm, state);
}
