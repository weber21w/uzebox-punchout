#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutOpponents.h"
#include "PunchOutBank0Generated.h"
#include "PunchOutBank0Streams.h"
#include "PunchOutBank0Scheduler.h"
#include "PunchOutBank1Scheduler.h"
#include "PunchOutBank2Scheduler.h"
#include "PunchOutBank3Scheduler.h"
#include "PunchOutBank4Scheduler.h"
#include "PunchOutBank5Scheduler.h"
#include "PunchOutBank3FrameCommands.h"
#include "PunchOutBank4FrameCommands.h"
#include "PunchOutBank5FrameCommands.h"
#include "PunchOutBank2FrameCommands.h"
#include "PunchOutBank2WindowVM.h"
#include "PunchOutBank3WindowVM.h"
#include "PunchOutBank4WindowVM.h"
#include "PunchOutBank5WindowVM.h"
#include "PunchOutBank1WindowVM.h"
#include "PunchOutPatternVM.h"
#include "PunchOutActionSetVM.h"
#include "PunchOutOpponentProfile.h"
#if PO_ROM_OPP_PATTERN
#include "PunchOutNativeOpponent.h"
extern u8 PO_MacMotionRead(void *,u8,u16);
#endif


/*
 * Opponent module v26.
 *
 * Bank-0 opponents now run the $B10A/$B139 selector and $B196 pattern VM
 * on a per-frame cadence. The coarse opponent_action_timer remains only as
 * a pose/debug countdown for ROM-derived events, not as the gate that decides
 * when the ROM VM is allowed to execute. Non-bank-0 opponents still use
 * compact placeholder scripts until their banks are decoded.
 */

static const PO_OpponentEvent kScriptLight[] PROGMEM =
{
	{PO_OPP_IDLE,          48,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_TELL,          18,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_MAJOR_TELL, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_JAB_LEFT,      8,      PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_IDLE,          30,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN, 0},
};

static const PO_OpponentEvent kScriptFast[] PROGMEM =
{
	{PO_OPP_IDLE,          36,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_TELL,          12,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_MAJOR_TELL, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_JAB_RIGHT,     7,      PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_HOOK_LEFT,     10,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_IDLE,          24,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN, 0},
};

static const PO_OpponentEvent kScriptHeavy[] PROGMEM =
{
	{PO_OPP_IDLE,          70,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_TELL,          36,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_MAJOR_TELL, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_UPPERCUT,      15,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_IDLE,          45,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN, 0},
};

static const PO_OpponentEvent kScriptHippo[] PROGMEM =
{
	{PO_OPP_IDLE,          66,     0, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_TELL,          30,     PO_OPP_FLAG_MAJOR_TELL | PO_OPP_FLAG_HEAD_OPEN, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_UPPERCUT,      18,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_IDLE,          36,     PO_OPP_FLAG_HEAD_OPEN, 0},
};

static const PO_OpponentEvent kScriptTiger[] PROGMEM =
{
	{PO_OPP_IDLE,          42,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_TELL,          10,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_MAJOR_TELL, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_JAB_LEFT,      6,      PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_JAB_RIGHT,     6,      PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_SPECIAL,       18,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_IDLE,          28,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN, 0},
};

static const PO_OpponentEvent kScriptBull[] PROGMEM =
{
	{PO_OPP_IDLE,          58,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_TELL,          26,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_MAJOR_TELL, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_HOOK_RIGHT,    13,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_TELL,          44,     PO_OPP_FLAG_MAJOR_TELL | PO_OPP_FLAG_COUNTER_STAR, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_SPECIAL,       22,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_IDLE,          34,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN, 0},
};

static const PO_OpponentEvent kScriptSoda[] PROGMEM =
{
	{PO_OPP_IDLE,          46,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_TELL,          16,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_MAJOR_TELL, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_UPPERCUT,      12,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_HOOK_LEFT,     11,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_IDLE,          31,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN, 0},
};

static const PO_OpponentEvent kScriptMacho[] PROGMEM =
{
	{PO_OPP_IDLE,          50,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_TELL,          22,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_MAJOR_TELL, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_HOOK_LEFT,     10,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_HOOK_RIGHT,    10,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_SPECIAL,       30,     PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_IDLE,          36,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN, 0},
};

static const PO_OpponentEvent kScriptTyson[] PROGMEM =
{
	{PO_OPP_IDLE,          34,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_TELL,          8,      PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_MAJOR_TELL, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_UPPERCUT,      8,      PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_HOOK_RIGHT,    8,      PO_OPP_FLAG_CAN_HIT_MAC, PO_OPP_EVENT_NEXT_AUTO},
	{PO_OPP_IDLE,          20,     PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN, 0},
};

static void ReadEventFromTable(const PO_OpponentEvent *table, u8 count, u8 index, PO_OpponentEvent *event)
{
	if(index >= count)
	{
		index = 0;
	}

	memcpy_P(event, &table[index], sizeof(PO_OpponentEvent));
}


static void ReadProfileScriptEvent(PunchOutCore *po, u8 index, PO_OpponentEvent *event)
{
	switch(po->opponent_profile_script)
	{
		case PO_OPP_PROFILE_SCRIPT_BANK0_VM:
		case PO_OPP_PROFILE_SCRIPT_BANK1_VM:
		case PO_OPP_PROFILE_SCRIPT_BANK2_VM:
		case PO_OPP_PROFILE_SCRIPT_BANK3_VM:
		case PO_OPP_PROFILE_SCRIPT_BANK4_VM:
		case PO_OPP_PROFILE_SCRIPT_BANK5_VM:
			ReadEventFromTable(kScriptLight, 4, index, event);
			break;

		case PO_OPP_PROFILE_SCRIPT_FAST:
			ReadEventFromTable(kScriptFast, 5, index, event);
			break;

		case PO_OPP_PROFILE_SCRIPT_HEAVY:
			ReadEventFromTable(kScriptHeavy, 4, index, event);
			break;

		case PO_OPP_PROFILE_SCRIPT_HIPPO:
			ReadEventFromTable(kScriptHippo, 4, index, event);
			break;

		case PO_OPP_PROFILE_SCRIPT_TIGER:
			ReadEventFromTable(kScriptTiger, 6, index, event);
			break;

		case PO_OPP_PROFILE_SCRIPT_BULL:
			ReadEventFromTable(kScriptBull, 6, index, event);
			break;

		case PO_OPP_PROFILE_SCRIPT_SODA:
			ReadEventFromTable(kScriptSoda, 5, index, event);
			break;

		case PO_OPP_PROFILE_SCRIPT_MACHO:
			ReadEventFromTable(kScriptMacho, 6, index, event);
			break;

		case PO_OPP_PROFILE_SCRIPT_TYSON:
			ReadEventFromTable(kScriptTyson, 5, index, event);
			break;

		case PO_OPP_PROFILE_SCRIPT_LIGHT:
		default:
			ReadEventFromTable(kScriptLight, 4, index, event);
			break;
	}
}

static u8 DecodedSchedulerHasData(PunchOutCore *po)
{
#ifdef PO_COMPLETE_ROSTER
    /* The cartridge exposes only the 14 verified ROM scheduler matchups.
     * Keep legacy fallback behavior in general-purpose/reference builds. */
    (void)po;return 1;
#else
	if(PO_Bank5SchedulerHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		return 1;
	}
	if(PO_Bank4SchedulerHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		return 1;
	}
	if(PO_Bank0SchedulerHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		return 1;
	}
	if(PO_Bank1SchedulerHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		return 1;
	}
	if(PO_Bank3SchedulerHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		return 1;
	}
	return PO_Bank2SchedulerHasData(po->opponent_body_bank, po->opponent_matchup);
#endif
}

static void DecodedSchedulerCopyInitialRam(PunchOutCore *po)
{
	if(PO_Bank5SchedulerHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		PO_Bank5SchedulerCopyInitialRam(po->opponent_matchup, po->ram, PO_RAM_SIZE);
		return;
	}
	if(PO_Bank4SchedulerHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		PO_Bank4SchedulerCopyInitialRam(po->opponent_matchup, po->ram, PO_RAM_SIZE);
		return;
	}
	if(PO_Bank3SchedulerHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		PO_Bank3SchedulerCopyInitialRam(po->opponent_matchup, po->ram, PO_RAM_SIZE);
		return;
	}
	if(PO_Bank2SchedulerHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		PO_Bank2SchedulerCopyInitialRam(po->opponent_matchup, po->ram, PO_RAM_SIZE);
		return;
	}
	if(PO_Bank1SchedulerHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		PO_Bank1SchedulerCopyInitialRam(po->opponent_matchup, po->ram, PO_RAM_SIZE);
		return;
	}
	PO_Bank0SchedulerCopyInitialRam(po->opponent_matchup, po->ram, PO_RAM_SIZE);
}

static void ClearRomCommandDebug(PunchOutCore *po)
{
	po->opponent_rom_cmd_op = 0;
	po->opponent_rom_cmd_a = 0;
	po->opponent_rom_cmd_b = 0;
	po->opponent_rom_cmd_c = 0;
	po->opponent_rom_cmd_class = PO_BANK0_CMD_CLASS_UNKNOWN;
	po->opponent_rom_cmd_family = PO_PATTERN_VM_FAMILY_NONE;
}

static void ReadBank0Event(PunchOutCore *po, u8 index, PO_OpponentEvent *event)
{
	PO_Bank0CommandGroup group;
	PO_Bank0DecodedCommand decoded;

	PO_Bank0GetCommandGroup(po->opponent_matchup, index, &group);
	PO_Bank0DecodeCommand(po->opponent_matchup, index, &group, &decoded);

	po->opponent_rom_cmd_op = group.op;
	po->opponent_rom_cmd_a = group.a;
	po->opponent_rom_cmd_b = group.b;
	po->opponent_rom_cmd_c = group.c;
	po->opponent_rom_cmd_class = decoded.cmd_class;
	po->opponent_rom_cmd_family = PO_PATTERN_VM_FAMILY_NONE;

	event->action = decoded.action;
	event->duration = decoded.duration;
	event->flags = decoded.flags;
	event->next_index = decoded.next_index;
}


static u8 AttackActionFromPattern(PunchOutCore *po, u8 frame_code)
{
	u8 left;

	left = ((po->bank0_pattern_vm.offset ^ po->fight_frame) & 1) == 0 ? 1 : 0;
	if(po->opponent_body_bank == 0x02)
	{
		if(po->opponent_matchup == 0x10 && frame_code == 0x98)
		{
			return PO_OPP_SPECIAL;
		}
		return left != 0 ? PO_OPP_JAB_LEFT : PO_OPP_JAB_RIGHT;
	}

	if(po->opponent_matchup == 0x00)
	{
		return left != 0 ? PO_OPP_JAB_LEFT : PO_OPP_JAB_RIGHT;
	}

	if(frame_code == 0x96)
	{
		return left != 0 ? PO_OPP_HOOK_LEFT : PO_OPP_HOOK_RIGHT;
	}
	return PO_OPP_UPPERCUT;
}

static void ApplyActionSetSelectIfNeeded(PunchOutCore *po)
{
#if PO_ROM_OPP_PATTERN
    PO_NativeOpponent_Select(po->ram,PO_RAM_SIZE);
    return;
#endif

	u8 result;

	result = PO_ActionSetVM_TrySelect(&po->bank0_action_vm, po->ram, PO_RAM_SIZE);
	if(result == PO_ACTIONSET_RESULT_SELECTED || result == PO_ACTIONSET_RESULT_BAD_PTR)
	{
		PO_PatternVM_SelectStream(&po->bank0_pattern_vm, po->bank0_action_vm.last_stream_addr);
	}

	/*
	 * Drop opponent selector-bridge ownership whenever the bridge request is no
	 * longer still pending in $36. This must run even when the action-set VM did
	 * not select this frame, because another path may have locked/replaced $36
	 * before TrySelect() observed it.
	 */
#if !defined(PO_ATLAS_RENDERER) || !PO_ATLAS_RENDERER
	PO_ContactVM_ReleaseSelectorBridgeIfConsumed(&po->bank0_contact_vm, po->ram, PO_RAM_SIZE);
#endif
}

#if PO_ROM_MAC_MOTION
void PO_OpponentSelectPattern(PunchOutCore *po){ApplyActionSetSelectIfNeeded(po);}
#endif

static void FillBank0EventFromVm(PunchOutCore *po, u8 result, PO_OpponentEvent *event)
{
	u8 cls;
	u8 code;

	cls = po->bank0_pattern_vm.last_class;
	code = po->bank0_pattern_vm.last_frame_code;

	po->opponent_rom_cmd_op = po->bank0_pattern_vm.last_op;
	po->opponent_rom_cmd_a = po->bank0_pattern_vm.last_arg0;
	po->opponent_rom_cmd_b = code;
	po->opponent_rom_cmd_c = po->bank0_pattern_vm.offset;
	po->opponent_rom_cmd_class = cls;
	po->opponent_rom_cmd_family = po->bank0_pattern_vm.last_family;

	event->duration = po->bank0_pattern_vm.last_duration;
	if(event->duration == 0 || result == PO_PATTERN_VM_RESULT_LIMIT || result == PO_PATTERN_VM_RESULT_RESELECT)
	{
		event->duration = 1;
	}
	event->next_index = PO_OPP_EVENT_NEXT_AUTO;
	event->flags = PO_OPP_FLAG_BANK0_PROFILE | PO_OPP_FLAG_ROM_DERIVED;

	if(cls == PO_PATTERN_VM_CLASS_ATTACK)
	{
		event->action = AttackActionFromPattern(po, code);
		event->flags |= PO_OPP_FLAG_CAN_HIT_MAC;
		return;
	}

	if(cls == PO_PATTERN_VM_CLASS_TELL)
	{
		event->action = PO_OPP_TELL;
		event->flags |= PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN |
			PO_OPP_FLAG_HEAD_OPEN | PO_OPP_FLAG_MAJOR_TELL | PO_OPP_FLAG_COUNTER_STAR;
		return;
	}

	if(cls == PO_PATTERN_VM_CLASS_RECOVER)
	{
		event->action = PO_OPP_IDLE;
		event->flags |= PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN;
		return;
	}

	event->action = PO_OPP_IDLE;
	event->flags |= PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN;
}

static u8 ReadBank0PatternFrame(PunchOutCore *po, PO_OpponentEvent *event)
{
	u8 result;

	ApplyActionSetSelectIfNeeded(po);

	/* $B196 runs only while the opponent is in neutral state 1. */
	if(PO_RamRead8(po, 0x90) != 1) return 0;
	result = PO_PatternVM_Frame(&po->bank0_pattern_vm, po->ram, PO_RAM_SIZE, po->rng);
	if(result == PO_PATTERN_VM_RESULT_RESELECT)
	{
        /* $B24A selects through $B139 and returns to the caller. The new
         * stream starts next update; executing it here shortens every F0. */
		PO_ActionSetVM_Select(&po->bank0_action_vm, po->ram, PO_RAM_SIZE, po->bank0_pattern_vm.last_arg0);
		PO_PatternVM_SelectStream(&po->bank0_pattern_vm, po->bank0_action_vm.last_stream_addr);
        return 0;
	}

	po->opponent_rom_cmd_op = po->bank0_pattern_vm.last_op;
	po->opponent_rom_cmd_a = po->bank0_pattern_vm.last_arg0;
	po->opponent_rom_cmd_b = po->bank0_pattern_vm.last_frame_code;
	po->opponent_rom_cmd_c = po->bank0_pattern_vm.offset;
	po->opponent_rom_cmd_class = po->bank0_pattern_vm.last_class;
	po->opponent_rom_cmd_family = po->bank0_pattern_vm.last_family;

	if(result == PO_PATTERN_VM_RESULT_WAIT || result == PO_PATTERN_VM_RESULT_IDLE ||
		result == PO_PATTERN_VM_RESULT_BRANCH || result == PO_PATTERN_VM_RESULT_WRITE_ABS)
	{
		return 0;
	}

	FillBank0EventFromVm(po, result, event);
	return 1;
}

static void ReadOpponentEvent(PunchOutCore *po, u8 index, PO_OpponentEvent *event)
{
	if(DecodedSchedulerHasData(po) != 0)
	{
		if(ReadBank0PatternFrame(po, event) == 0)
		{
			event->action = PO_OPP_IDLE;
			event->duration = 1;
			event->flags = PO_OPP_FLAG_BANK0_PROFILE | PO_OPP_FLAG_ROM_DERIVED |
				PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN;
			event->next_index = PO_OPP_EVENT_NEXT_AUTO;
		}
		return;
	}

	if(PO_Bank0HasGeneratedData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		ReadBank0Event(po, index, event);
		return;
	}

	ClearRomCommandDebug(po);
	ReadProfileScriptEvent(po, index, event);
}

static u8 PhaseFromEvent(PO_OpponentEvent *event)
{
	if(event->action == PO_OPP_STUN)
	{
		return PO_OPP_PHASE_STUN;
	}
	if(event->action == PO_OPP_KNOCKDOWN)
	{
		return PO_OPP_PHASE_KNOCKDOWN;
	}
	if((event->flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0)
	{
		return PO_OPP_PHASE_ATTACK;
	}
	if((event->flags & PO_OPP_FLAG_MAJOR_TELL) != 0)
	{
		return PO_OPP_PHASE_TELL;
	}
	if(event->action == PO_OPP_IDLE && (event->flags & PO_OPP_FLAG_HEAD_OPEN) != 0)
	{
		return PO_OPP_PHASE_RECOVER;
	}
	return PO_OPP_PHASE_IDLE;
}


static u8 OppFlagsFromBank1Window(u8 flags)
{
	u8 out;

	out = PO_OPP_FLAG_BANK0_PROFILE | PO_OPP_FLAG_ROM_DERIVED;
	if((flags & PO_BANK1_WINDOW_FLAG_CAN_BE_HIT) != 0)
	{
		out |= PO_OPP_FLAG_CAN_BE_HIT;
	}
	if((flags & PO_BANK1_WINDOW_FLAG_CAN_HIT_MAC) != 0)
	{
		out |= PO_OPP_FLAG_CAN_HIT_MAC;
	}
	if((flags & PO_BANK1_WINDOW_FLAG_MAJOR_TELL) != 0)
	{
		out |= PO_OPP_FLAG_MAJOR_TELL;
	}
	if((flags & PO_BANK1_WINDOW_FLAG_BODY_OPEN) != 0)
	{
		out |= PO_OPP_FLAG_BODY_OPEN;
	}
	if((flags & PO_BANK1_WINDOW_FLAG_HEAD_OPEN) != 0)
	{
		out |= PO_OPP_FLAG_HEAD_OPEN;
	}
	if((flags & PO_BANK1_WINDOW_FLAG_COUNTER_STAR) != 0)
	{
		out |= PO_OPP_FLAG_COUNTER_STAR;
	}
	return out;
}

static u8 OppActionFromBank1Window(u8 action)
{
	switch(action)
	{
	case PO_BANK1_WINDOW_ACTION_TELL:
		return PO_OPP_TELL;
	case PO_BANK1_WINDOW_ACTION_JAB_LEFT:
		return PO_OPP_JAB_LEFT;
	case PO_BANK1_WINDOW_ACTION_JAB_RIGHT:
		return PO_OPP_JAB_RIGHT;
	case PO_BANK1_WINDOW_ACTION_HOOK_LEFT:
		return PO_OPP_HOOK_LEFT;
	case PO_BANK1_WINDOW_ACTION_HOOK_RIGHT:
		return PO_OPP_HOOK_RIGHT;
	case PO_BANK1_WINDOW_ACTION_UPPERCUT:
		return PO_OPP_UPPERCUT;
	case PO_BANK1_WINDOW_ACTION_SPECIAL:
		return PO_OPP_SPECIAL;
	case PO_BANK1_WINDOW_ACTION_IDLE:
	default:
		return PO_OPP_IDLE;
	}
}

static u8 OppFlagsFromBank2Window(u8 flags)
{
	u8 out;

	out = PO_OPP_FLAG_BANK0_PROFILE | PO_OPP_FLAG_ROM_DERIVED;
	if((flags & PO_BANK2_WINDOW_FLAG_CAN_BE_HIT) != 0)
	{
		out |= PO_OPP_FLAG_CAN_BE_HIT;
	}
	if((flags & PO_BANK2_WINDOW_FLAG_CAN_HIT_MAC) != 0)
	{
		out |= PO_OPP_FLAG_CAN_HIT_MAC;
	}
	if((flags & PO_BANK2_WINDOW_FLAG_MAJOR_TELL) != 0)
	{
		out |= PO_OPP_FLAG_MAJOR_TELL;
	}
	if((flags & PO_BANK2_WINDOW_FLAG_BODY_OPEN) != 0)
	{
		out |= PO_OPP_FLAG_BODY_OPEN;
	}
	if((flags & PO_BANK2_WINDOW_FLAG_HEAD_OPEN) != 0)
	{
		out |= PO_OPP_FLAG_HEAD_OPEN;
	}
	if((flags & PO_BANK2_WINDOW_FLAG_COUNTER_STAR) != 0)
	{
		out |= PO_OPP_FLAG_COUNTER_STAR;
	}
	return out;
}

static u8 OppActionFromBank2Window(u8 action)
{
	switch(action)
	{
	case PO_BANK2_WINDOW_ACTION_TELL:
		return PO_OPP_TELL;
	case PO_BANK2_WINDOW_ACTION_JAB_LEFT:
		return PO_OPP_JAB_LEFT;
	case PO_BANK2_WINDOW_ACTION_JAB_RIGHT:
		return PO_OPP_JAB_RIGHT;
	case PO_BANK2_WINDOW_ACTION_HOOK_LEFT:
		return PO_OPP_HOOK_LEFT;
	case PO_BANK2_WINDOW_ACTION_HOOK_RIGHT:
		return PO_OPP_HOOK_RIGHT;
	case PO_BANK2_WINDOW_ACTION_UPPERCUT:
		return PO_OPP_UPPERCUT;
	case PO_BANK2_WINDOW_ACTION_SPECIAL:
		return PO_OPP_SPECIAL;
	case PO_BANK2_WINDOW_ACTION_IDLE:
	default:
		return PO_OPP_IDLE;
	}
}

static u8 OppFlagsFromBank3Window(u8 flags)
{
	u8 out;

	out = PO_OPP_FLAG_BANK0_PROFILE | PO_OPP_FLAG_ROM_DERIVED;
	if((flags & PO_BANK3_WINDOW_FLAG_CAN_BE_HIT) != 0)
	{
		out |= PO_OPP_FLAG_CAN_BE_HIT;
	}
	if((flags & PO_BANK3_WINDOW_FLAG_CAN_HIT_MAC) != 0)
	{
		out |= PO_OPP_FLAG_CAN_HIT_MAC;
	}
	if((flags & PO_BANK3_WINDOW_FLAG_MAJOR_TELL) != 0)
	{
		out |= PO_OPP_FLAG_MAJOR_TELL;
	}
	if((flags & PO_BANK3_WINDOW_FLAG_BODY_OPEN) != 0)
	{
		out |= PO_OPP_FLAG_BODY_OPEN;
	}
	if((flags & PO_BANK3_WINDOW_FLAG_HEAD_OPEN) != 0)
	{
		out |= PO_OPP_FLAG_HEAD_OPEN;
	}
	if((flags & PO_BANK3_WINDOW_FLAG_COUNTER_STAR) != 0)
	{
		out |= PO_OPP_FLAG_COUNTER_STAR;
	}
	return out;
}

static u8 OppActionFromBank3Window(u8 action)
{
	switch(action)
	{
	case PO_BANK3_WINDOW_ACTION_TELL:
		return PO_OPP_TELL;
	case PO_BANK3_WINDOW_ACTION_JAB_LEFT:
		return PO_OPP_JAB_LEFT;
	case PO_BANK3_WINDOW_ACTION_JAB_RIGHT:
		return PO_OPP_JAB_RIGHT;
	case PO_BANK3_WINDOW_ACTION_HOOK_LEFT:
		return PO_OPP_HOOK_LEFT;
	case PO_BANK3_WINDOW_ACTION_HOOK_RIGHT:
		return PO_OPP_HOOK_RIGHT;
	case PO_BANK3_WINDOW_ACTION_UPPERCUT:
		return PO_OPP_UPPERCUT;
	case PO_BANK3_WINDOW_ACTION_SPECIAL:
		return PO_OPP_SPECIAL;
	case PO_BANK3_WINDOW_ACTION_IDLE:
	default:
		return PO_OPP_IDLE;
	}
}


static u8 OppFlagsFromBank4Window(u8 flags)
{
	u8 out;

	out = PO_OPP_FLAG_BANK0_PROFILE | PO_OPP_FLAG_ROM_DERIVED;
	if((flags & PO_BANK4_WINDOW_FLAG_CAN_BE_HIT) != 0)
	{
		out |= PO_OPP_FLAG_CAN_BE_HIT;
	}
	if((flags & PO_BANK4_WINDOW_FLAG_CAN_HIT_MAC) != 0)
	{
		out |= PO_OPP_FLAG_CAN_HIT_MAC;
	}
	if((flags & PO_BANK4_WINDOW_FLAG_MAJOR_TELL) != 0)
	{
		out |= PO_OPP_FLAG_MAJOR_TELL;
	}
	if((flags & PO_BANK4_WINDOW_FLAG_BODY_OPEN) != 0)
	{
		out |= PO_OPP_FLAG_BODY_OPEN;
	}
	if((flags & PO_BANK4_WINDOW_FLAG_HEAD_OPEN) != 0)
	{
		out |= PO_OPP_FLAG_HEAD_OPEN;
	}
	if((flags & PO_BANK4_WINDOW_FLAG_COUNTER_STAR) != 0)
	{
		out |= PO_OPP_FLAG_COUNTER_STAR;
	}
	return out;
}

static u8 OppActionFromBank4Window(u8 action)
{
	switch(action)
	{
	case PO_BANK4_WINDOW_ACTION_TELL:
		return PO_OPP_TELL;
	case PO_BANK4_WINDOW_ACTION_JAB_LEFT:
		return PO_OPP_JAB_LEFT;
	case PO_BANK4_WINDOW_ACTION_JAB_RIGHT:
		return PO_OPP_JAB_RIGHT;
	case PO_BANK4_WINDOW_ACTION_HOOK_LEFT:
		return PO_OPP_HOOK_LEFT;
	case PO_BANK4_WINDOW_ACTION_HOOK_RIGHT:
		return PO_OPP_HOOK_RIGHT;
	case PO_BANK4_WINDOW_ACTION_UPPERCUT:
		return PO_OPP_UPPERCUT;
	case PO_BANK4_WINDOW_ACTION_SPECIAL:
		return PO_OPP_SPECIAL;
	case PO_BANK4_WINDOW_ACTION_IDLE:
	default:
		return PO_OPP_IDLE;
	}
}

static u8 OppFlagsFromBank5Window(u8 flags)
{
	u8 out;

	out = PO_OPP_FLAG_BANK0_PROFILE | PO_OPP_FLAG_ROM_DERIVED;
	if((flags & PO_BANK5_WINDOW_FLAG_CAN_BE_HIT) != 0)
	{
		out |= PO_OPP_FLAG_CAN_BE_HIT;
	}
	if((flags & PO_BANK5_WINDOW_FLAG_CAN_HIT_MAC) != 0)
	{
		out |= PO_OPP_FLAG_CAN_HIT_MAC;
	}
	if((flags & PO_BANK5_WINDOW_FLAG_MAJOR_TELL) != 0)
	{
		out |= PO_OPP_FLAG_MAJOR_TELL;
	}
	if((flags & PO_BANK5_WINDOW_FLAG_BODY_OPEN) != 0)
	{
		out |= PO_OPP_FLAG_BODY_OPEN;
	}
	if((flags & PO_BANK5_WINDOW_FLAG_HEAD_OPEN) != 0)
	{
		out |= PO_OPP_FLAG_HEAD_OPEN;
	}
	if((flags & PO_BANK5_WINDOW_FLAG_COUNTER_STAR) != 0)
	{
		out |= PO_OPP_FLAG_COUNTER_STAR;
	}
	return out;
}

static u8 OppActionFromBank5Window(u8 action)
{
	switch(action)
	{
	case PO_BANK5_WINDOW_ACTION_TELL:
		return PO_OPP_TELL;
	case PO_BANK5_WINDOW_ACTION_JAB_LEFT:
		return PO_OPP_JAB_LEFT;
	case PO_BANK5_WINDOW_ACTION_JAB_RIGHT:
		return PO_OPP_JAB_RIGHT;
	case PO_BANK5_WINDOW_ACTION_HOOK_LEFT:
		return PO_OPP_HOOK_LEFT;
	case PO_BANK5_WINDOW_ACTION_HOOK_RIGHT:
		return PO_OPP_HOOK_RIGHT;
	case PO_BANK5_WINDOW_ACTION_UPPERCUT:
		return PO_OPP_UPPERCUT;
	case PO_BANK5_WINDOW_ACTION_SPECIAL:
		return PO_OPP_SPECIAL;
	case PO_BANK5_WINDOW_ACTION_IDLE:
	default:
		return PO_OPP_IDLE;
	}
}

void PO_OpponentApplyFrameCommandWindows(PunchOutCore *po)
{
	PO_Bank2WindowState state;
	PO_Bank3WindowState bank3_state;
	PO_Bank4WindowState bank4_state;
	PO_Bank5WindowState bank5_state;
	PO_Bank1WindowState bank1_state;
	PO_OpponentEvent event;
	u8 old_attack;
	u8 new_attack;
	u8 frame_code;

	frame_code = PO_RamRead8(po, PO_RAM_PATTERN_FRAME_CODE);

	if(PO_Bank1Window_IsActive(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		PO_Bank1Window_Classify(po->opponent_body_bank, po->opponent_matchup, frame_code,
			po->bank1_contact_vm.belly_open_timer, po->bank0_pattern_vm.last_class, &bank1_state);

		po->dbg_bank1_window_class = bank1_state.window_class;
		po->dbg_bank1_window_source = bank1_state.source;
		po->dbg_bank1_window_flags = bank1_state.flags;
		po->dbg_bank1_window_confidence = bank1_state.confidence;
		po->dbg_bank1_window_code = bank1_state.frame_code;
		po->dbg_bank1_belly_timer = bank1_state.belly_timer;

		if(bank1_state.confidence != 0)
		{
			event.action = OppActionFromBank1Window(bank1_state.action);
			event.duration = bank1_state.duration != 0 ? bank1_state.duration : 1;
			event.flags = OppFlagsFromBank1Window(bank1_state.flags);
			event.next_index = PO_OPP_EVENT_NEXT_AUTO;

			old_attack = (po->opponent_event_flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0 ? 1 : 0;
			new_attack = (event.flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0 ? 1 : 0;
			if(new_attack != 0 && (old_attack == 0 || po->opponent_action != event.action))
			{
				po->opponent_attack_connected = 0;
			}

			po->opponent_action = event.action;
			po->opponent_action_timer = event.duration;
			po->opponent_event_flags = event.flags;
			po->opponent_phase = PhaseFromEvent(&event);
		}
	}
	else
	{
		po->dbg_bank1_window_class = 0;
		po->dbg_bank1_window_source = 0;
		po->dbg_bank1_window_flags = 0;
		po->dbg_bank1_window_confidence = 0;
		po->dbg_bank1_window_code = 0;
	}

	if(PO_Bank5FrameCommandsHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		PO_Bank5Window_Classify(po->opponent_body_bank, po->opponent_matchup, frame_code,
			&po->bank0_framecmd_vm, &bank5_state);

		po->dbg_bank5_window_class = bank5_state.window_class;
		po->dbg_bank5_window_source = bank5_state.source;
		po->dbg_bank5_window_flags = bank5_state.flags;
		po->dbg_bank5_window_effects = bank5_state.side_effects;
		po->dbg_bank5_window_confidence = bank5_state.confidence;
		po->dbg_bank5_window_code = bank5_state.frame_code;

		po->dbg_bank4_window_class = 0;
		po->dbg_bank4_window_source = 0;
		po->dbg_bank4_window_flags = 0;
		po->dbg_bank4_window_effects = 0;
		po->dbg_bank4_window_confidence = 0;
		po->dbg_bank4_window_code = 0;
		po->dbg_bank3_window_class = 0;
		po->dbg_bank3_window_source = 0;
		po->dbg_bank3_window_flags = 0;
		po->dbg_bank3_window_effects = 0;
		po->dbg_bank3_window_confidence = 0;
		po->dbg_bank3_window_code = 0;
		po->dbg_bank2_window_class = 0;
		po->dbg_bank2_window_source = 0;
		po->dbg_bank2_window_flags = 0;
		po->dbg_bank2_window_effects = 0;
		po->dbg_bank2_window_confidence = 0;
		po->dbg_bank2_window_code = 0;

		if(bank5_state.confidence != 0)
		{
			event.action = OppActionFromBank5Window(bank5_state.action);
			event.duration = bank5_state.duration != 0 ? bank5_state.duration : 1;
			event.flags = OppFlagsFromBank5Window(bank5_state.flags);
			event.next_index = PO_OPP_EVENT_NEXT_AUTO;

			old_attack = (po->opponent_event_flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0 ? 1 : 0;
			new_attack = (event.flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0 ? 1 : 0;
			if(new_attack != 0 && (old_attack == 0 || po->opponent_action != event.action))
			{
				po->opponent_attack_connected = 0;
			}

			po->opponent_action = event.action;
			po->opponent_action_timer = event.duration;
			po->opponent_event_flags = event.flags;
			po->opponent_phase = PhaseFromEvent(&event);
		}
		return;
	}

	po->dbg_bank5_window_class = 0;
	po->dbg_bank5_window_source = 0;
	po->dbg_bank5_window_flags = 0;
	po->dbg_bank5_window_effects = 0;
	po->dbg_bank5_window_confidence = 0;
	po->dbg_bank5_window_code = 0;

	if(PO_Bank4FrameCommandsHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		PO_Bank4Window_Classify(po->opponent_body_bank, po->opponent_matchup, frame_code,
			&po->bank0_framecmd_vm, &bank4_state);

		po->dbg_bank4_window_class = bank4_state.window_class;
		po->dbg_bank4_window_source = bank4_state.source;
		po->dbg_bank4_window_flags = bank4_state.flags;
		po->dbg_bank4_window_effects = bank4_state.side_effects;
		po->dbg_bank4_window_confidence = bank4_state.confidence;
		po->dbg_bank4_window_code = bank4_state.frame_code;

		po->dbg_bank3_window_class = 0;
		po->dbg_bank3_window_source = 0;
		po->dbg_bank3_window_flags = 0;
		po->dbg_bank3_window_effects = 0;
		po->dbg_bank3_window_confidence = 0;
		po->dbg_bank3_window_code = 0;
		po->dbg_bank2_window_class = 0;
		po->dbg_bank2_window_source = 0;
		po->dbg_bank2_window_flags = 0;
		po->dbg_bank2_window_effects = 0;
		po->dbg_bank2_window_confidence = 0;
		po->dbg_bank2_window_code = 0;

		if(bank4_state.confidence != 0)
		{
			event.action = OppActionFromBank4Window(bank4_state.action);
			event.duration = bank4_state.duration != 0 ? bank4_state.duration : 1;
			event.flags = OppFlagsFromBank4Window(bank4_state.flags);
			event.next_index = PO_OPP_EVENT_NEXT_AUTO;

			old_attack = (po->opponent_event_flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0 ? 1 : 0;
			new_attack = (event.flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0 ? 1 : 0;
			if(new_attack != 0 && (old_attack == 0 || po->opponent_action != event.action))
			{
				po->opponent_attack_connected = 0;
			}

			po->opponent_action = event.action;
			po->opponent_action_timer = event.duration;
			po->opponent_event_flags = event.flags;
			po->opponent_phase = PhaseFromEvent(&event);
		}
		return;
	}

	po->dbg_bank4_window_class = 0;
	po->dbg_bank4_window_source = 0;
	po->dbg_bank4_window_flags = 0;
	po->dbg_bank4_window_effects = 0;
	po->dbg_bank4_window_confidence = 0;
	po->dbg_bank4_window_code = 0;

	if(PO_Bank3FrameCommandsHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
	{
		PO_Bank3Window_Classify(po->opponent_body_bank, po->opponent_matchup, frame_code,
			&po->bank0_framecmd_vm, &bank3_state);

		po->dbg_bank3_window_class = bank3_state.window_class;
		po->dbg_bank3_window_source = bank3_state.source;
		po->dbg_bank3_window_flags = bank3_state.flags;
		po->dbg_bank3_window_effects = bank3_state.side_effects;
		po->dbg_bank3_window_confidence = bank3_state.confidence;
		po->dbg_bank3_window_code = bank3_state.frame_code;

		po->dbg_bank2_window_class = 0;
		po->dbg_bank2_window_source = 0;
		po->dbg_bank2_window_flags = 0;
		po->dbg_bank2_window_effects = 0;
		po->dbg_bank2_window_confidence = 0;
		po->dbg_bank2_window_code = 0;

		if(bank3_state.confidence != 0)
		{
			event.action = OppActionFromBank3Window(bank3_state.action);
			event.duration = bank3_state.duration != 0 ? bank3_state.duration : 1;
			event.flags = OppFlagsFromBank3Window(bank3_state.flags);
			event.next_index = PO_OPP_EVENT_NEXT_AUTO;

			old_attack = (po->opponent_event_flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0 ? 1 : 0;
			new_attack = (event.flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0 ? 1 : 0;
			if(new_attack != 0 && (old_attack == 0 || po->opponent_action != event.action))
			{
				po->opponent_attack_connected = 0;
			}

			po->opponent_action = event.action;
			po->opponent_action_timer = event.duration;
			po->opponent_event_flags = event.flags;
			po->opponent_phase = PhaseFromEvent(&event);
		}
		return;
	}

	po->dbg_bank3_window_class = 0;
	po->dbg_bank3_window_source = 0;
	po->dbg_bank3_window_flags = 0;
	po->dbg_bank3_window_effects = 0;
	po->dbg_bank3_window_confidence = 0;
	po->dbg_bank3_window_code = 0;

	if(PO_Bank2FrameCommandsHasData(po->opponent_body_bank, po->opponent_matchup) == 0)
	{
		po->dbg_bank2_window_class = 0;
		po->dbg_bank2_window_source = 0;
		po->dbg_bank2_window_flags = 0;
		po->dbg_bank2_window_effects = 0;
		po->dbg_bank2_window_confidence = 0;
		po->dbg_bank2_window_code = 0;
		return;
	}

	PO_Bank2Window_Classify(po->opponent_matchup, frame_code, &po->bank0_framecmd_vm, &state);

	po->dbg_bank2_window_class = state.window_class;
	po->dbg_bank2_window_source = state.source;
	po->dbg_bank2_window_flags = state.flags;
	po->dbg_bank2_window_effects = state.side_effects;
	po->dbg_bank2_window_confidence = state.confidence;
	po->dbg_bank2_window_code = state.frame_code;

	if(state.confidence == 0)
	{
		return;
	}

	event.action = OppActionFromBank2Window(state.action);
	event.duration = state.duration != 0 ? state.duration : 1;
	event.flags = OppFlagsFromBank2Window(state.flags);
	event.next_index = PO_OPP_EVENT_NEXT_AUTO;

	old_attack = (po->opponent_event_flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0 ? 1 : 0;
	new_attack = (event.flags & PO_OPP_FLAG_CAN_HIT_MAC) != 0 ? 1 : 0;

	if(new_attack != 0 && (old_attack == 0 || po->opponent_action != event.action))
	{
		po->opponent_attack_connected = 0;
	}

	po->opponent_action = event.action;
	po->opponent_action_timer = event.duration;
	po->opponent_event_flags = event.flags;
	po->opponent_phase = PhaseFromEvent(&event);
}

void PO_OpponentStart(PunchOutCore *po)
{
	PO_OpponentProfileInfo profile;

	PO_OpponentProfile_GetInfo(po->opponent_body_bank, po->opponent_matchup, po->canonical_match, &profile);
	po->opponent_profile_id = profile.profile_id;
	po->opponent_profile_script = profile.script_id;
	po->opponent_profile_flags = profile.flags;
	po->opponent_profile_level = profile.decoded_level;
	po->opponent_profile_difficulty = profile.difficulty;

	po->opponent_action = PO_OPP_IDLE;
	po->opponent_action_timer = 1;
	po->opponent_script_index = 0;
	po->opponent_event_flags = 0;
	po->opponent_attack_connected = 0;
	po->opponent_phase = PO_OPP_PHASE_IDLE;
	ClearRomCommandDebug(po);
	if(DecodedSchedulerHasData(po) != 0)
	{
		DecodedSchedulerCopyInitialRam(po);
		PO_ActionSetVM_ResetForBank(&po->bank0_action_vm, po->opponent_body_bank, po->opponent_matchup);
		PO_PatternVM_ResetForBank(&po->bank0_pattern_vm, po->opponent_body_bank, po->opponent_matchup);
		PO_ControlVM_Reset(&po->bank0_control_vm);
#if !defined(PO_ATLAS_RENDERER) || !PO_ATLAS_RENDERER
		PO_ContactVM_Reset(&po->bank0_contact_vm);
#endif
		PO_FramePathVM_Reset(&po->bank0_framepath_vm);
		PO_FrameCommandVM_Reset(&po->bank0_framecmd_vm);
		PO_RamWrite8(po, 0xB0, 135);
		PO_RamWrite8(po, 0xB1, 182);
		PO_ControlVM_RequestInitial(&po->bank0_control_vm, po->ram, PO_RAM_SIZE);
		ApplyActionSetSelectIfNeeded(po);
        /* RequestInitial selects a pattern with $90=1. Re-arm the neutral
         * frame script afterwards, so its zero timer cannot wrap to 255. */
        PO_RamWrite8(po,0x90,0x81);
	}
	else
	{
		PO_ActionSetVM_Clear(&po->bank0_action_vm);
		PO_PatternVM_Clear(&po->bank0_pattern_vm);
		PO_ControlVM_Clear(&po->bank0_control_vm);
#if !defined(PO_ATLAS_RENDERER) || !PO_ATLAS_RENDERER
		PO_ContactVM_Clear(&po->bank0_contact_vm);
#endif
		PO_FramePathVM_Clear(&po->bank0_framepath_vm);
		PO_FrameCommandVM_Clear(&po->bank0_framecmd_vm);
	}

}

static void OpponentFrameBank0(PunchOutCore *po)
{
	PO_OpponentEvent event;

	if(po->opponent_action_timer != 0)
	{
		po->opponent_action_timer--;
	}

	if(po->opponent_phase == PO_OPP_PHASE_STUN || po->opponent_phase == PO_OPP_PHASE_KNOCKDOWN)
	{
		if(PO_RamRead8(po,0x90)==0x81)
		{
			/* The script, not a fixed stun timer, releases the reaction.
             * The reaction moves relative to the fight anchor.
             * Restore it on completion so repeated hits cannot walk the
             * opponent sideways into the clamp. */
            PO_RamWrite8(po,0xB0,135);
            PO_RamWrite8(po,0xB1,182);
			PO_RamWrite8(po,0x90,0x81);
			po->opponent_action = PO_OPP_IDLE;
			po->opponent_phase = PO_OPP_PHASE_IDLE;
			po->opponent_event_flags = PO_OPP_FLAG_BANK0_PROFILE | PO_OPP_FLAG_ROM_DERIVED |
				PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN;
			ApplyActionSetSelectIfNeeded(po);
		}
		return;
	}

	if(ReadBank0PatternFrame(po, &event) == 0)
	{
		return;
	}

	po->opponent_action = event.action;
	po->opponent_action_timer = event.duration;
	po->opponent_event_flags = event.flags;
	po->opponent_attack_connected = 0;
	po->opponent_phase = PhaseFromEvent(&event);
	po->opponent_script_index++;
}

void PO_OpponentFrame(PunchOutCore *po)
{
#if PO_ROM_OPP_PATTERN
    /* $B10A runs before React in Core; $B196 follows it exactly once. */
    u8 error=PO_NativeOpponent_Pattern(po->ram,PO_RAM_SIZE,po,PO_MacMotionRead);
    if(error)PO_RamWrite8(po,0xCF,error);
    return;
#endif

	PO_OpponentEvent event;

	if(DecodedSchedulerHasData(po) != 0)
	{
		OpponentFrameBank0(po);
		return;
	}

	if(po->opponent_action_timer != 0)
	{
		po->opponent_action_timer--;
	}

	if(po->opponent_action_timer == 0)
	{
		ReadOpponentEvent(po, po->opponent_script_index, &event);

		po->opponent_action = event.action;
		po->opponent_action_timer = event.duration;
		po->opponent_event_flags = event.flags;
		po->opponent_attack_connected = 0;
		po->opponent_phase = PhaseFromEvent(&event);

		if(event.next_index == PO_OPP_EVENT_NEXT_AUTO)
		{
			po->opponent_script_index++;
		}
		else
		{
			po->opponent_script_index = event.next_index;
		}
	}
}

u8 PO_OpponentCurrentFlags(PunchOutCore *po)
{
	return po->opponent_event_flags;
}
