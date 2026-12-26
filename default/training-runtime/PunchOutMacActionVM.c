#include "PlayableStorage.h"
#include "PunchOutMacActionVM.h"
#include "PunchOutGameplayRam.h"
#include "PunchOutRamMap.h"

u8 po_lag_comp;

static void RamWrite8(u8 *ram, u16 ram_size, u16 addr, u8 value)
{
	if(addr >= ram_size)
	{
		return;
	}

	PO_PackedWrite(ram, addr, value);
}

static u8 EventForAction(u8 action)
{
	if(action == PO_MACACTION_DODGE_LEFT)
	{
		return PO_MACACTION_EVENT_DODGE_LEFT;
	}
	if(action == PO_MACACTION_DODGE_RIGHT)
	{
		return PO_MACACTION_EVENT_DODGE_RIGHT;
	}
	if(action == PO_MACACTION_DUCK)
	{
		return PO_MACACTION_EVENT_DUCK;
	}
	if(action == PO_MACACTION_LEFT_BODY)
	{
		return PO_MACACTION_EVENT_LEFT_BODY;
	}
	if(action == PO_MACACTION_RIGHT_BODY)
	{
		return PO_MACACTION_EVENT_RIGHT_BODY;
	}
	if(action == PO_MACACTION_LEFT_HEAD)
	{
		return PO_MACACTION_EVENT_LEFT_HEAD;
	}
	if(action == PO_MACACTION_RIGHT_HEAD)
	{
		return PO_MACACTION_EVENT_RIGHT_HEAD;
	}
	if(action == PO_MACACTION_STAR_PUNCH)
	{
		return PO_MACACTION_EVENT_STAR_PUNCH;
	}
	if(action == PO_MACACTION_HITSTUN)
	{
		return PO_MACACTION_EVENT_HITSTUN;
	}
	if(action == PO_MACACTION_KNOCKDOWN)
	{
		return PO_MACACTION_EVENT_KNOCKDOWN;
	}

	return PO_MACACTION_EVENT_NONE;
}

static void CaptureFlags(PO_MacActionVM *vm)
{
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags = 0;
#endif

	if(vm->last_can_punch != 0)
	{
		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags |= PO_MACACTION_FLAG_CAN_PUNCH;
#endif

	}
	if(vm->last_active_window != PO_MACACTION_WINDOW_NONE)
	{
		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags |= PO_MACACTION_FLAG_ACTIVE_WINDOW;
#endif

	}
	if(vm->punch_connected != 0)
	{
		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags |= PO_MACACTION_FLAG_CONNECTED;
#endif

	}
}

/* Normal punch windups match the ROM contact fields: left body 9,
 * right body 11, either head 10. The existing active window starts at 12. */
static void StartAction(PO_MacActionVM *vm, u8 action, u8 duration)
{
	vm->action = action;
	vm->timer = duration;
	if(action >= PO_MACACTION_LEFT_BODY && action <= PO_MACACTION_STAR_PUNCH)
		vm->timer -= po_lag_comp > 9 ? 9 : po_lag_comp;
	vm->punch_connected = 0;
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_event = EventForAction(action);
#endif

	vm->last_result = PO_MACACTION_RESULT_STARTED;
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_active_window = PO_MACACTION_WINDOW_NONE;
#endif

	CaptureFlags(vm);
}

void PO_MacActionVM_Init(PO_MacActionVM *vm, u8 *ram, u16 ram_size)
{
	vm->action = PO_MACACTION_NEUTRAL;
	vm->timer = 0;
	vm->punch_connected = 0;
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_event = PO_MACACTION_EVENT_NONE;
#endif

	vm->last_result = PO_MACACTION_RESULT_NONE;
	vm->last_punch_kind = PO_REWARD_PUNCH_NORMAL;
	vm->last_can_punch = 0;
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_active_window = PO_MACACTION_WINDOW_NONE;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags = 0;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_input_now = 0;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_input_pressed = 0;
#endif

	PO_MacActionVM_UpdateCanPunch(vm, ram, ram_size, 1);
}

void PO_MacActionVM_UpdateCanPunch(PO_MacActionVM *vm, u8 *ram, u16 ram_size, u8 fight_active)
{
	u8 can_punch;

	can_punch = 0;
	if(fight_active != 0 && (vm->action == PO_MACACTION_NEUTRAL || (vm->action==PO_MACACTION_BLOCK && vm->timer<=14)) && PO_GameplayRam_GetMacHearts(ram, ram_size) != 0)
	{
		can_punch = 1;
	}

	vm->last_can_punch = can_punch;
	/* $BC describes exhaustion, not whether this animation accepts input.
	 * Heart updates own that byte; last_can_punch is the adapter's gate. */
	CaptureFlags(vm);
}

/* Original $B001 D-pad group. Two identical nonzero polls arm a press;
 * two released polls rearm it. Changing direction cannot rearm a held group. */
static void PollGroup(u8 *ram,u16 ram_size,u8 address,u8 value)
{
    /* Zero-page bytes have identical native and packed offsets. */
    u8 *group=ram+address;
    u8 history=group[1];
    if(value!=group[0])history&=0x7F;
    else if(!value)history&=0x7E;
    else if(!(history&1))history|=0x81;
    group[0]=value;
    group[1]=history;
}
void PO_MacActionVM_PollDirection(u8 *ram,u16 ram_size,u8 buttons)
{
    PollGroup(ram,ram_size,0xD2,buttons&15);
    PollGroup(ram,ram_size,0xD4,buttons&128);
    PollGroup(ram,ram_size,0xD6,buttons&64);
    PollGroup(ram,ram_size,0xD8,buttons&16);
    /* $AFEF: guard discards button events while retaining D-pad history. */
    u8 *zero=ram;
    if((zero[0x50]&127)==7){zero[0xD5]&=127;zero[0xD7]&=127;zero[0xD9]&=127;}
}

u8 PO_MacActionVM_FrameInput(PO_MacActionVM *vm, u8 *ram, u16 ram_size, u8 input_now, u8 input_pressed, PO_RewardVM *reward_vm, u8 fight_active)
{
	u8 reward_result;

    /* Original pending events survive recovery, but a consumed button
     * needs two released polls before another press can arm it. */
    u8 punch_mask=PO_MACACTION_INPUT_A|PO_MACACTION_INPUT_B|PO_MACACTION_INPUT_START;
    u8 *poll=ram+0xD2; /* Zero page retains its packed offsets. */
    input_pressed=(input_pressed&~punch_mask)|(poll[3]&128)|((poll[5]&128)>>1)|((poll[7]&128)>>3);
    input_pressed=(input_pressed&~7)|((poll[1]&0x80)?(poll[0]&7):0);
	PO_MacActionVM_UpdateCanPunch(vm, ram, ram_size, fight_active);

	if(fight_active == 0)
	{
		vm->last_result = PO_MACACTION_RESULT_LOCKED;
		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_event = PO_MACACTION_EVENT_NONE;
#endif

		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags |= PO_MACACTION_FLAG_LOCKED;
#endif

		return vm->last_result;
	}

    /* $8417: guard watches the qualified D-pad release, not just Down.
     * A second Down can duck only after E4 has observed a full release. */
    if(vm->action==PO_MACACTION_BLOCK && vm->timer<=13){
        u8 *zero=ram,history=poll[1]&0x81;
        if(vm->timer==3)zero[0x6A]=128;
        else if(vm->timer<3)vm->timer=history?3:1;
        else if(!zero[0x6A]){if(!history)zero[0x6A]=1;}
        else if(input_pressed&PO_MACACTION_INPUT_DOWN){
            poll[1]&=0x7F;
            StartAction(vm,PO_MACACTION_DUCK,26);
        }
    }
    if(vm->action==PO_MACACTION_DODGE_LEFT || vm->action==PO_MACACTION_DODGE_RIGHT){
        u8 right=vm->action==PO_MACACTION_DODGE_RIGHT;
        /* E0/E1 consume a new opposite-direction or Up event during the
         * seven-update return window, then use the shorter return branch. */
        if((u8)(vm->timer-14-right)<7 && (poll[1]&128) && (poll[0]&(9+right))){
            poll[1]&=127;
            vm->timer=6+2*right;
            u8 *zero=ram;zero[0x53]=97-right;
        }
    }
	if(vm->timer != 0)
	{
		vm->timer--;
		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_active_window = PO_MacActionVM_PunchIsActive(vm) != 0 ?
			(vm->action == PO_MACACTION_STAR_PUNCH ? PO_MACACTION_WINDOW_STAR :
			((vm->action == PO_MACACTION_LEFT_HEAD || vm->action == PO_MACACTION_RIGHT_HEAD) ? PO_MACACTION_WINDOW_HEAD : PO_MACACTION_WINDOW_BODY)) :
			PO_MACACTION_WINDOW_NONE;
#endif


		if(vm->timer == 0)
		{
            if((PO_PackedRead(ram, 0x51))==0x81 && ((vm->action>=PO_MACACTION_LEFT_BODY && vm->action<=PO_MACACTION_STAR_PUNCH) || vm->action==PO_MACACTION_HITSTUN)){
                RamWrite8(ram,ram_size,0x51,0x83);
                return PO_MACACTION_RESULT_LOCKED;
            }
            u8 *zero=ram;
            if(vm->action<=PO_MACACTION_BLOCK || vm->punch_connected)zero[0x50]=0x82-(zero[0xBC]!=0);
			vm->action = PO_MACACTION_NEUTRAL;
			vm->punch_connected = 0;
			
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_event = PO_MACACTION_EVENT_TIMER_DONE;
#endif

			vm->last_result = PO_MACACTION_RESULT_ENDED;
			
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_active_window = PO_MACACTION_WINDOW_NONE;
#endif

			PO_MacActionVM_UpdateCanPunch(vm, ram, ram_size, fight_active);
            /* FF returns after posting neutral ($81). Its initialization
             * and buffered input dispatch belong to subsequent updates. */
            if(zero[0x50]&0x80)return vm->last_result;
            goto ready_input;
		}

		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_event = EventForAction(vm->action);
#endif

		vm->last_result = PO_MACACTION_RESULT_TICK;
		CaptureFlags(vm);
		return vm->last_result;
	}

ready_input:
    if((PO_PackedRead(ram, 0x51))==0x83 && ((vm->action>=PO_MACACTION_LEFT_BODY && vm->action<=PO_MACACTION_STAR_PUNCH) || vm->action==PO_MACACTION_HITSTUN))
        return PO_MACACTION_RESULT_LOCKED;
    u8 *zero=ram;
    /* $8134/$81C8: consume A, then B, then Start before trying directions.
     * Exhausted Mac consumes that event too, but cannot start a punch. */
    if(!vm->last_can_punch && (input_pressed&punch_mask)){
        u8 address=(input_pressed&PO_MACACTION_INPUT_A)?3:(input_pressed&PO_MACACTION_INPUT_B)?5:7;
        poll[address]&=127;
        zero[0x53]=10;zero[0x6B]=0;
        vm->last_result=PO_MACACTION_RESULT_LOCKED;
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
        vm->last_event=PO_MACACTION_EVENT_NONE;vm->last_flags|=PO_MACACTION_FLAG_LOCKED;
#endif
        return vm->last_result;
    }
    u8 action=PO_MACACTION_NEUTRAL,duration=0;
    if(input_pressed & (PO_MACACTION_INPUT_A|PO_MACACTION_INPUT_B)) {
        /* $8134 consumes A before B when both groups are pending. */
        u8 right=!!(input_pressed & PO_MACACTION_INPUT_A);
        action=PO_MACACTION_LEFT_BODY+right;
        duration=right?23:21;
        if(input_now & PO_MACACTION_INPUT_UP){action+=2;duration=22;}
    } else if((input_pressed & PO_MACACTION_INPUT_START) && PO_GameplayRam_GetMacStars(ram,ram_size)) {
        action=PO_MACACTION_STAR_PUNCH;duration=77;
    }
    if(duration) {
        u8 address=action==PO_MACACTION_STAR_PUNCH?7:(input_pressed&PO_MACACTION_INPUT_A)?3:5;
        poll[address]&=0x7F;
        /* $8160/$8180: only a head punch preserves held-direction input. */
        zero[0x6B]=action==PO_MACACTION_LEFT_HEAD || action==PO_MACACTION_RIGHT_HEAD;
        vm->last_punch_kind=action==PO_MACACTION_STAR_PUNCH?PO_REWARD_PUNCH_STAR:PO_REWARD_PUNCH_NORMAL;
        reward_result=PO_RewardVM_OnMacPunchStart(reward_vm,ram,ram_size,vm->last_punch_kind);
        if(reward_result!=PO_REWARD_RESULT_OK){
            vm->last_result=action==PO_MACACTION_STAR_PUNCH?PO_MACACTION_RESULT_NO_STARS:PO_MACACTION_RESULT_NO_HEARTS;
            return vm->last_result;
        }
    }else if((poll[1]&128) || zero[0x6B]){
        /* $8187/$81B4: a new D-pad event or the one-shot head-punch latch.
         * Up alone (or release) clears the latch without consuming D3. */
        zero[0x6B]=0;
        if(poll[0] & (PO_MACACTION_INPUT_LEFT|PO_MACACTION_INPUT_RIGHT)){
            u8 right=!!(poll[0]&PO_MACACTION_INPUT_RIGHT);
            action=PO_MACACTION_DODGE_LEFT+right;
            duration=34+right+!zero[0xBC];
        }else if(poll[0]&PO_MACACTION_INPUT_DOWN){
            action=PO_MACACTION_BLOCK;duration=16;zero[0x6A]=0;
        }
        if(action)poll[1]&=127;
    }
    if(action){
        zero[0x51]=128;zero[0x53]=0;
        StartAction(vm,action,duration);
        PO_MacActionVM_UpdateCanPunch(vm,ram,ram_size,fight_active);
        return vm->last_result;
    }

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_event = PO_MACACTION_EVENT_NONE;
#endif

	vm->last_result = PO_MACACTION_RESULT_NONE;
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_active_window = PO_MACACTION_WINDOW_NONE;
#endif

	CaptureFlags(vm);
	return vm->last_result;
}

void PO_MacActionVM_ForceAction(PO_MacActionVM *vm, u8 action, u8 duration)
{
	StartAction(vm, action, duration);
}

void PO_MacActionVM_MarkPunchConnected(PO_MacActionVM *vm)
{
	vm->punch_connected = 1;
	CaptureFlags(vm);
}

void PO_MacActionVM_ClearPunchConnected(PO_MacActionVM *vm)
{
	vm->punch_connected = 0;
	CaptureFlags(vm);
}

u8 PO_MacActionVM_ActionIsPunch(u8 action)
{
	return (action == PO_MACACTION_LEFT_BODY || action == PO_MACACTION_RIGHT_BODY ||
		action == PO_MACACTION_LEFT_HEAD || action == PO_MACACTION_RIGHT_HEAD ||
		action == PO_MACACTION_STAR_PUNCH) ? 1 : 0;
}

u8 PO_MacActionVM_PunchIsActive(PO_MacActionVM *vm)
{
	if(vm->action == PO_MACACTION_LEFT_BODY || vm->action == PO_MACACTION_RIGHT_BODY ||
		vm->action == PO_MACACTION_LEFT_HEAD || vm->action == PO_MACACTION_RIGHT_HEAD)
	{
		return (vm->timer >= 8 && vm->timer <= 12) ? 1 : 0;
	}

	if(vm->action == PO_MACACTION_STAR_PUNCH)
	{
		return (vm->timer == 34) ? 1 : 0;
	}

	return 0;
}

u8 PO_MacActionVM_PunchMatchesOpenWindow(PO_MacActionVM *vm, u8 opponent_flags)
{
	if(PO_MacActionVM_ActionIsPunch(vm->action) == 0)
	{
		return 0;
	}

	if(vm->action == PO_MACACTION_LEFT_BODY || vm->action == PO_MACACTION_RIGHT_BODY)
	{
		return (opponent_flags & PO_MACACTION_OPP_FLAG_BODY_OPEN) != 0 ? 1 : 0;
	}

	if(vm->action == PO_MACACTION_LEFT_HEAD || vm->action == PO_MACACTION_RIGHT_HEAD || vm->action == PO_MACACTION_STAR_PUNCH)
	{
		return (opponent_flags & (PO_MACACTION_OPP_FLAG_HEAD_OPEN | PO_MACACTION_OPP_FLAG_MAJOR_TELL)) != 0 ? 1 : 0;
	}

	return 0;
}

u8 PO_MacActionVM_AvoidsOpponentAction(PO_MacActionVM *vm, u8 opponent_action)
{
	if(opponent_action == PO_MACACTION_OPP_JAB_LEFT || opponent_action == PO_MACACTION_OPP_HOOK_LEFT)
	{
		return vm->action == PO_MACACTION_DODGE_RIGHT ? 1 : 0;
	}

	if(opponent_action == PO_MACACTION_OPP_JAB_RIGHT || opponent_action == PO_MACACTION_OPP_HOOK_RIGHT)
	{
		return vm->action == PO_MACACTION_DODGE_LEFT ? 1 : 0;
	}

	if(opponent_action == PO_MACACTION_OPP_UPPERCUT)
	{
		return vm->action == PO_MACACTION_DUCK ? 1 : 0;
	}

	return 0;
}

