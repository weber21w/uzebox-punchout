#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutBank1WindowVM.h"
#include "PunchOutPatternVM.h"

void PO_Bank1Window_Clear(PO_Bank1WindowState *state)
{
	memset(state, 0, sizeof(PO_Bank1WindowState));
}

u8 PO_Bank1Window_IsActive(u8 body_bank, u8 matchup)
{
	return body_bank == PO_BANK1_WINDOW_BODY_BANK && matchup == PO_BANK1_WINDOW_MATCHUP_HIPPO ? 1 : 0;
}

static void SetGuarded(PO_Bank1WindowState *state)
{
	state->window_class = PO_BANK1_WINDOW_CLASS_GUARDED;
	state->source = PO_BANK1_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK1_WINDOW_ACTION_IDLE;
	state->flags = PO_BANK1_WINDOW_FLAG_HIPPO_RULE | PO_BANK1_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 1;
}

static void SetMouthOpen(PO_Bank1WindowState *state)
{
	state->window_class = PO_BANK1_WINDOW_CLASS_MOUTH_OPEN;
	state->source = PO_BANK1_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK1_WINDOW_ACTION_TELL;
	state->flags = PO_BANK1_WINDOW_FLAG_HIPPO_RULE | PO_BANK1_WINDOW_FLAG_PROVISIONAL |
		PO_BANK1_WINDOW_FLAG_CAN_BE_HIT | PO_BANK1_WINDOW_FLAG_HEAD_OPEN |
		PO_BANK1_WINDOW_FLAG_MAJOR_TELL | PO_BANK1_WINDOW_FLAG_COUNTER_STAR;
	state->duration = 1;
	state->confidence = 2;
}

static void SetBellyOpen(PO_Bank1WindowState *state)
{
	state->window_class = PO_BANK1_WINDOW_CLASS_BELLY_OPEN;
	state->source = PO_BANK1_WINDOW_SOURCE_BELLY_TIMER;
	state->action = PO_BANK1_WINDOW_ACTION_IDLE;
	state->flags = PO_BANK1_WINDOW_FLAG_HIPPO_RULE | PO_BANK1_WINDOW_FLAG_PROVISIONAL |
		PO_BANK1_WINDOW_FLAG_CAN_BE_HIT | PO_BANK1_WINDOW_FLAG_BODY_OPEN;
	state->duration = 1;
	state->confidence = 2;
}

static void SetRecover(PO_Bank1WindowState *state)
{
	state->window_class = PO_BANK1_WINDOW_CLASS_RECOVER;
	state->source = PO_BANK1_WINDOW_SOURCE_FRAME_CODE;
	state->action = PO_BANK1_WINDOW_ACTION_IDLE;
	state->flags = PO_BANK1_WINDOW_FLAG_HIPPO_RULE | PO_BANK1_WINDOW_FLAG_PROVISIONAL;
	state->duration = 1;
	state->confidence = 1;
}

static void SetAttack(PO_Bank1WindowState *state, u8 action)
{
	state->window_class = PO_BANK1_WINDOW_CLASS_ATTACK;
	state->source = PO_BANK1_WINDOW_SOURCE_FRAME_CODE;
	state->action = action;
	state->flags = PO_BANK1_WINDOW_FLAG_HIPPO_RULE | PO_BANK1_WINDOW_FLAG_PROVISIONAL |
		PO_BANK1_WINDOW_FLAG_CAN_HIT_MAC;
	state->duration = 1;
	state->confidence = 2;
}

static void ApplyFrameCodeRules(u8 code, PO_Bank1WindowState *state)
{
	SetGuarded(state);

	switch(code & 0x7F)
	{
	case 0x15:
		SetGuarded(state);
		break;
	case 0x16:
		SetRecover(state);
		break;
	case 0x17:
		SetAttack(state, PO_BANK1_WINDOW_ACTION_HOOK_LEFT);
		break;
	case 0x18:
		SetRecover(state);
		break;
	case 0x19:
		SetMouthOpen(state);
		break;
	case 0x1A:
		SetAttack(state, PO_BANK1_WINDOW_ACTION_SPECIAL);
		break;
	default:
		state->window_class = PO_BANK1_WINDOW_CLASS_UNKNOWN;
		state->source = PO_BANK1_WINDOW_SOURCE_FRAME_CODE;
		state->action = PO_BANK1_WINDOW_ACTION_IDLE;
		state->flags = PO_BANK1_WINDOW_FLAG_HIPPO_RULE | PO_BANK1_WINDOW_FLAG_PROVISIONAL;
		state->duration = 1;
		state->confidence = 0;
		break;
	}
}

static void ApplyPatternFallback(u8 pattern_class, PO_Bank1WindowState *state)
{
	if(state->confidence != 0)
	{
		return;
	}

	state->source = PO_BANK1_WINDOW_SOURCE_PATTERN_CLASS;
	if(pattern_class == PO_PATTERN_VM_CLASS_TELL)
	{
		SetMouthOpen(state);
		state->source = PO_BANK1_WINDOW_SOURCE_PATTERN_CLASS;
		return;
	}
	if(pattern_class == PO_PATTERN_VM_CLASS_ATTACK)
	{
		SetAttack(state, PO_BANK1_WINDOW_ACTION_HOOK_LEFT);
		state->source = PO_BANK1_WINDOW_SOURCE_PATTERN_CLASS;
		return;
	}
	if(pattern_class == PO_PATTERN_VM_CLASS_RECOVER || pattern_class == PO_PATTERN_VM_CLASS_OPEN)
	{
		SetRecover(state);
		state->source = PO_BANK1_WINDOW_SOURCE_PATTERN_CLASS;
		return;
	}
}

void PO_Bank1Window_Classify(u8 body_bank, u8 matchup, u8 frame_code, u8 belly_timer, u8 pattern_class, PO_Bank1WindowState *state)
{
	PO_Bank1Window_Clear(state);
	state->frame_code = (u8)(frame_code & 0x7F);
	state->belly_timer = belly_timer;
	state->pattern_class = pattern_class;

	if(PO_Bank1Window_IsActive(body_bank, matchup) == 0)
	{
		return;
	}

	if(belly_timer != 0)
	{
		SetBellyOpen(state);
		return;
	}

	ApplyFrameCodeRules(frame_code, state);
	ApplyPatternFallback(pattern_class, state);
}
