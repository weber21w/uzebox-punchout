#include <string.h>
#include <avr/pgmspace.h>
/* Native Mac state IDs read by opponent animation branches. */
static const uint8_t mac_script_states[12] PROGMEM={1,5,3,14,7,10,9,12,11,13,16,67};
static const uint8_t dodge_recovery[14] PROGMEM={224,224,224,240,238,240,224,240,240,240,240,240,240,240};
/* Rev-A profile $5B0/$5B1/$5B4: first star, repeat star, extra-star chance.
 * Public match order, from each opponent header's profile pointer. */
static const uint8_t star_profile[14][3] PROGMEM={
 {20,8,8},{8,2,8},{1,1,8},{1,1,15},{0,0,0},{1,1,12},{2,2,8},
 {4,2,8},{1,2,8},{1,1,15},{1,7,1},{255,4,8},{4,2,6},{255,2,15}};
#include "PunchOutCore.h"
#include "PunchOutNativeVideo.h"
#if PO_NATIVE_VIDEO
#include "PunchOutNativeOAM.h"
#include "PunchOutNativeTiles.h"
#endif
#if PO_ROM_MAC_MOTION
#include "PunchOutMacSequence.h"
#include "PunchOutInput.h"
#include "PunchOutNativeContact.h"
#include "PunchOutNativeRewards.h"
#include "PunchOutNativeFight.h"
#include "PunchOutNativeOpponent.h"
#include "PunchOutNativeCrowd.h"
extern u8 PO_MacMotionRead(void *context,u8 bank,u16 address);
#include "PunchOutGetupInput.h"
#endif
#include "PunchOutCombatData.h"
#include "PunchOutTables.h"
#include "PunchOutOpponents.h"
#include "PunchOutRomFacts.h"
#include "PunchOutBank0FrameCommands.h"
#include "PunchOutBank1FrameCommands.h"
#include "PunchOutBank2FrameCommands.h"
#include "PunchOutBank3FrameCommands.h"
#include "PunchOutBank4FrameCommands.h"
#include "PunchOutBank5FrameCommands.h"
#include "PunchOutBank1WindowVM.h"
#include "PunchOutBank3WindowVM.h"
#include "PunchOutBank4WindowVM.h"
#include "PunchOutBank5WindowVM.h"
#include "PunchOutGameplayRam.h"
#include "PunchOutRoundFlow.h"

static void ResetFightRam(PunchOutCore *po)
{
	memset(po->ram, 0, PO_RAM_SIZE);
}

static u8 IsBank0ControlActive(PunchOutCore *po)
{
	return po->bank0_control_vm.enabled != 0 ? 1 : 0;
}

static void DecayVisualFxTimers(PunchOutCore *po)
{
	if(po->screen_flash != 0)
	{
		po->screen_flash--;
	}

	if(po->camera_shake != 0)
	{
		po->camera_shake--;
	}
}

static void ApplyMacHitVisualFx(PunchOutCore *po)
{
	if(po->screen_flash < 3)
	{
		po->screen_flash = 3;
	}
}

static void ApplyOpponentHitVisualFx(PunchOutCore *po)
{
	if(po->camera_shake < 5)
	{
		po->camera_shake = 5;
	}
}

static void ApplyMacHitFx(PunchOutCore *po)
{
	po->sound_id = PO_CONTACT_FX_CODE_MAC_HIT;
	ApplyMacHitVisualFx(po);
}

static void ApplyOpponentHitFx(PunchOutCore *po)
{
	po->sound_id = PO_CONTACT_FX_CODE_OPPONENT_HIT;
	ApplyOpponentHitVisualFx(po);
}

static void DefenseRequestFrame(PunchOutCore *po);
#if PO_NATIVE_VIDEO
static void NativeOAMFrame(PunchOutCore *po){
    u8 error=PO_NativeOAM_Update(po->ram,PO_RAM_SIZE,
        PO_NativeVideo_Working(),po,PO_MacMotionRead);
    if(error)po->ram[0xCF]=error;
}
#endif
static void Bank0FramePathFrame(PunchOutCore *po, u8 update_guard)
{
	u8 result;
	u8 frame_code;
	u8 i;
	u8 ran_frame_command;
#if PO_ROM_MAC_MOTION
    u8 start_neutral=0;
#endif

	if(IsBank0ControlActive(po) == 0)
	{
#if PO_NATIVE_VIDEO
        NativeOAMFrame(po);
#endif
		return;
	}

    if(update_guard){
#if PO_ROM_MAC_MOTION
        PO_OpponentSelectPattern(po);
        PO_NativeOpponent_React(po->ram,PO_RAM_SIZE);
#else
        PO_FramePathVM_FrameC291(&po->bank0_framepath_vm, po->ram, PO_RAM_SIZE);
        DefenseRequestFrame(po);
#endif
    }
	/* $C46B: a state request replaces the active animation, even when the
	 * previous stream is still looping. The clear-only path left idle running. */
	if(PO_RamRead8(po, 0x90) & 0x80)
	{
		PO_FrameCommandVM_Reset(&po->bank0_framecmd_vm);
		PO_RamWrite8(po, 0x90, PO_RamRead8(po, 0x90) & 0x7F);
		PO_RamWrite8(po, 0x91, PO_RamRead8(po, 0x91) | 0x80);
		for(i=0x92; i<0x9B; ++i) PO_RamWrite8(po, i, 0);
		for(i=0xB4; i<0xBA; ++i) PO_RamWrite8(po, i, 0);
		PO_RamWrite8(po, 0x92, 1);
		PO_RamWrite8(po, 0x9C, 1);
		PO_RamWrite8(po, 0xAF, 0);
		PO_RamWrite8(po, 0x5A, 0);
#if PO_ROM_MAC_MOTION
        start_neutral=po->ram[0x90]==1;
#endif
	}
#if PO_ROM_MAC_MOTION
#if PO_NATIVE_VIDEO
    if(start_neutral && PO_RamRead8(po,0x5CC))po->ram[0x10]|=0x20;
#endif
    if(start_neutral)result=PO_FramePathVM_StartNeutral(&po->bank0_framepath_vm,po->ram,PO_RAM_SIZE);
    else
#endif
	result = PO_FramePathVM_FrameC4E7(&po->bank0_framepath_vm, po->ram, PO_RAM_SIZE);
	if(result == PO_FRAMEPATH_RESULT_C4E7_TRIGGER)
	{
#if PO_NATIVE_VIDEO
        /* $C51B consumes a guard-height pose before the next frame command.
         * The C4E7 VM has already restored B4..B9; C890 does not read them. */
        if(po->ram[0xA0])NativeOAMFrame(po);
#endif
		frame_code = PO_RamRead8(po, PO_RAM_PATTERN_FRAME_CODE);
		ran_frame_command = 0;
		if(PO_RamRead8(po,0x9A))
		{
			ran_frame_command = 1;
			if(PO_FrameCommandVM_RepeatStep(&po->bank0_framecmd_vm,po->ram,PO_RAM_SIZE) != PO_FRAMECMD_RESULT_COMMAND)
				goto present_frame;
		}
		if(PO_Bank5FrameCommandsHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
		{
			PO_Bank5FrameCommandsRunTrigger(&po->bank0_framecmd_vm, po->opponent_matchup, frame_code, po->ram, PO_RAM_SIZE);
			ran_frame_command = 1;
		}
		else if(PO_Bank4FrameCommandsHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
		{
			PO_Bank4FrameCommandsRunTrigger(&po->bank0_framecmd_vm, po->opponent_matchup, frame_code, po->ram, PO_RAM_SIZE);
			ran_frame_command = 1;
		}
		else if(PO_Bank3FrameCommandsHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
		{
			PO_Bank3FrameCommandsRunTrigger(&po->bank0_framecmd_vm, po->opponent_matchup, frame_code, po->ram, PO_RAM_SIZE);
			ran_frame_command = 1;
		}
		else if(PO_Bank2FrameCommandsHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
		{
			PO_Bank2FrameCommandsRunTrigger(&po->bank0_framecmd_vm, po->opponent_matchup, frame_code, po->ram, PO_RAM_SIZE);
			ran_frame_command = 1;
		}
		else if(PO_Bank1FrameCommandsHasData(po->opponent_body_bank, po->opponent_matchup) != 0)
		{
			PO_Bank1FrameCommandsRunTrigger(&po->bank0_framecmd_vm, po->opponent_matchup, frame_code, po->ram, PO_RAM_SIZE);
			ran_frame_command = 1;
		}
		else if(po->opponent_body_bank == 0x00 && PO_Bank0FrameCommandsHasData(po->opponent_matchup) != 0)
		{
			PO_Bank0FrameCommandsRunTrigger(&po->bank0_framecmd_vm, po->opponent_matchup, frame_code, po->ram, PO_RAM_SIZE);
			ran_frame_command = 1;
		}
present_frame:
		if(ran_frame_command != 0)
		{
			/* A trigger may execute graphics followed by a non-graphics command.
			 * Present the live registers, not a canned first-dispatch snapshot. */
			PO_FightGraphics_ApplyState(&po->fight_graphics,
				po->opponent_body_bank, po->opponent_matchup, frame_code,
				PO_RamRead8(po, 0xA0), PO_RamRead8(po, 0xA1),
				PO_RamRead8(po, 0xB0), PO_RamRead8(po, 0xB1));
#if PO_ROM_MAC_MOTION && !PO_NATIVE_VIDEO
            if(po->ram[0xA0]){po->ram[0xA0]=0;po->ram[0x17]=1;}
#endif
		}
	}
#if PO_NATIVE_VIDEO
    /* $A6AE follows C4E7 even when no frame command was dispatched. */
    NativeOAMFrame(po);
#endif
	po->bank0_pattern_vm.delay_39 = PO_RamRead8(po, PO_RAM_OPP_ACTION_TIMER);
	po->bank0_pattern_vm.frame_code_90 = PO_RamRead8(po, PO_RAM_PATTERN_FRAME_CODE);
}

u8 PO_RamRead8(PunchOutCore *po, u16 addr)
{
	if(addr >= PO_RAM_SIZE)
	{
		return 0;
	}

	return po->ram[addr];
}

void PO_RamWrite8(PunchOutCore *po, u16 addr, u8 value)
{
	if(addr >= PO_RAM_SIZE)
	{
		return;
	}

	po->ram[addr] = value;
}

#if PO_ROM_MAC_MOTION
static void MacMotionMirrors(PunchOutCore *po);
#endif
static void SyncMacMirrors(PunchOutCore *po);

/* $85E9 permutations live in SPI; full-byte lookup saves decoder flash. */
/* Exact ROM bit permutations, without three resident lookup pages. */
static u8 RngFrameBits(u8 v){
#ifdef __AVR__
    u8 out;
    __asm__(
        "bst %1,0\n\tbld %0,7\n\t"
        "bst %1,1\n\tbld %0,0\n\t"
        "bst %1,2\n\tbld %0,6\n\t"
        "bst %1,3\n\tbld %0,1\n\t"
        "bst %1,4\n\tbld %0,5\n\t"
        "bst %1,5\n\tbld %0,2\n\t"
        "bst %1,6\n\tbld %0,4\n\t"
        "bst %1,7\n\tbld %0,3\n\t"
        : "=&r"(out) : "r"(v) : "cc");
    return out;
#else
    return (u8)(((v & 1) << 7) | ((v & 2) >> 1) | ((v & 4) << 4) | ((v & 8) >> 2) | ((v & 16) << 1) | ((v & 32) >> 3) | ((v & 64) >> 2) | ((v & 128) >> 4));
#endif
}

static u8 RngStateBits(u8 v){
#ifdef __AVR__
    u8 out;
    __asm__(
        "bst %1,0\n\tbld %0,0\n\t"
        "bst %1,1\n\tbld %0,2\n\t"
        "bst %1,2\n\tbld %0,4\n\t"
        "bst %1,3\n\tbld %0,6\n\t"
        "bst %1,4\n\tbld %0,1\n\t"
        "bst %1,5\n\tbld %0,3\n\t"
        "bst %1,6\n\tbld %0,5\n\t"
        "bst %1,7\n\tbld %0,7\n\t"
        : "=&r"(out) : "r"(v) : "cc");
    return out;
#else
    return (u8)(((v & 1) << 0) | ((v & 2) << 1) | ((v & 4) << 2) | ((v & 8) << 3) | ((v & 16) >> 3) | ((v & 32) >> 2) | ((v & 64) >> 1) | ((v & 128) << 0));
#endif
}

static u8 RngInputBits(u8 v){
#ifdef __AVR__
    u8 out;
    __asm__(
        "bst %1,0\n\tbld %0,0\n\t"
        "bst %1,1\n\tbld %0,7\n\t"
        "bst %1,2\n\tbld %0,1\n\t"
        "bst %1,3\n\tbld %0,5\n\t"
        "bst %1,4\n\tbld %0,2\n\t"
        "bst %1,5\n\tbld %0,6\n\t"
        "bst %1,6\n\tbld %0,3\n\t"
        "bst %1,7\n\tbld %0,4\n\t"
        : "=&r"(out) : "r"(v) : "cc");
    return out;
#else
    return (u8)(((v & 1) << 0) | ((v & 2) << 6) | ((v & 4) >> 1) | ((v & 8) << 2) | ((v & 16) >> 2) | ((v & 32) << 1) | ((v & 64) >> 3) | ((v & 128) >> 3));
#endif
}

static u8 NextRng(PunchOutCore *po) {
    u8 *zp=po->ram; /* Fixed zero-page RNG bytes in both RAM layouts. */
    u8 state=zp[0x19]+RngInputBits(po->input_prev);
    zp[0x19]=state;
    po->rng=RngStateBits(state)+RngFrameBits((u8)(po->fight_frame+1));
    zp[0x18]=po->rng;
    return po->rng;
}

static void SyncNamedStateToRam(PunchOutCore *po)
{
    /* PO_StartMatch already publishes the immutable match/bank selection.
     * Only the round and action mirrors can change during a fight. */
    u8 *zero=po->ram;zero[6]=po->round;
	/* $19 is the original RNG accumulator; controller state lives in input_now. */
	PO_MacActionVM_UpdateCanPunch(&po->mac_vm, po->ram, PO_RAM_SIZE,
		po->round_flow.phase == PO_ROUND_FLOW_PHASE_FIGHT ? 1 : 0);
	SyncMacMirrors(po);
}

static void SyncGameplayFieldsFromRam(PunchOutCore *po)
{
    /* These fields all belong to the retained, contiguous gameplay page.
     * Translate its base once instead of calling the general RAM mapper
     * for every digit on every synchronization. */
    u8 *page=po->ram;
#ifdef PO_PACKED_BYTES
    page+=0x100;
#else
    page+=0x300;
#endif
    u8 *zero=po->ram;
    po->round=zero[6];
    po->clock_min=page[2];
    po->clock_sec=page[4]*10+page[5];
#if PO_ROM_MAC_MOTION
    /* Keep the UI countdown; all native gameplay RAM remains elapsed time. */
    po->clock_min=3-po->clock_min;
    if(po->clock_sec){--po->clock_min;po->clock_sec=60-po->clock_sec;}
#endif
    po->clock_frame=page[6];
    po->mac_stamina=page[0x92];
    po->mac_hearts=page[0x23]*10+page[0x24];
    po->mac_stars=page[0x42];
    po->mac_knockdowns=page[0xD0];
    po->opponent_stamina=page[0x99];
    po->opponent_knockdowns=page[0xD1];
    memcpy(po->score_digits,page+0xE8,6);
}

static void SyncMacMirrors(PunchOutCore *po)
{
    u8 *zero=po->ram; /* Zero-page offsets are unchanged by RAM packing. */
	u8 script=zero[0x50];
	po->mac_action = po->mac_vm.action;
	po->mac_action_timer = po->mac_vm.timer;
	po->mac_punch_connected = po->mac_vm.punch_connected;
#if PO_ROM_MAC_MOTION
    MacMotionMirrors(po);return;
#endif
	if(!((po->round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT || po->round_flow.phase==PO_ROUND_FLOW_PHASE_VICTORY ||
          (po->round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT_OVER && po->round_flow.count==10 && po->round_flow.winner==PO_ROUND_FLOW_WIN_MAC)) && (script&0x40))) {
        if(po->mac_action==PO_MAC_NEUTRAL) {
            if((u8)(script-0x81)<2)return;
            zero[0x50]=2-(zero[0xBC]!=0);
        /* Hurt and fatal-fall actions retain the selected native hit script. */
        } else if(po->mac_action<PO_MAC_HITSTUN)
            zero[0x50]=pgm_read_byte(mac_script_states+po->mac_action);
    }
}

static void StartMacAction(PunchOutCore *po, u8 action, u8 duration)
{
#if !PO_ROM_MAC_MOTION
	PO_MacActionVM_ForceAction(&po->mac_vm, action, duration);
#endif
	SyncMacMirrors(po);
}

static u8 GuardRoll(PunchOutCore *po,u8 threshold,u8 mask)
{
    if(threshold==mask)return 1;
    return threshold>(PO_GameplayRam_Random(po->ram,PO_RAM_SIZE,0)&mask);
}

/* $C319..$C3BE: react to the punch windup using the active defense row. */
static void DefenseRequestFrame(PunchOutCore *po)
{
    if(!PO_RamRead8(po,0x99))return;
    PO_RamWrite8(po,0x99,0);
    u8 slot=PO_RamRead8(po,0x74);
    u8 delay=PO_RamRead8(po,0x4FD),body=slot&2;
    if(delay) {
        if(!(delay&0x80))PO_RamWrite8(po,0x4FD,PO_RamRead8(po,
            delay>=PO_RamRead8(po,0x5B9)?0x5BA:0x5BB));
        return;
    }
    if(PO_RamRead8(po,0x97) || PO_RamRead8(po,0x4A))return;
    u8 special=PO_RamRead8(po,0x3CB);
    if(slot&4){
        /* $C321-$C347: uppercuts use the earned response budget; special
         * knockdown windows can suppress or force the avoidance request. */
        if(!PO_RamRead8(po,0x348) || special==7)PO_RamWrite8(po,0x90,0x83);
        else if(special!=1)PO_RamWrite8(po,0x90,0x89);
        return;
    }
    if(special==7)return;
    u8 ready=!(PO_RamRead8(po,0xAC)&0x80) && (PO_RamRead8(po,0x90)&0x7F)==1 &&
        (PO_RamRead8(po,0x4FF)&0x7F)==(body?0:1);
    if(!ready && !GuardRoll(po,PO_RamRead8(po,body?0x587:0x586),255))return;
    u8 response=PO_RamRead8(po,0x588);
    if(body || response&0x80) {
        if(GuardRoll(po,(body?PO_RamRead8(po,0x589):response)&0x7F,127))PO_RamWrite8(po,0xAB,1);
        PO_RamWrite8(po,0x90,0x89+slot);
    } else {
        if(GuardRoll(po,response,127))PO_RamWrite8(po,0xAB,0x80);
        PO_RamWrite8(po,0x90,0x83+(slot&1));
    }
}

static u8 MacPunchSlot(PunchOutCore *po);
static void MacFrameLegacy(PunchOutCore *po)
{
    /* The native script handshake owns recovery. Keep polling punch input
     * during opponent reactions so a held follow-up survives that handoff. */
    u8 pressed=po->input_pressed,previous=po->mac_action;
    /* $81 initializes neutral before input dispatch on the next update.
     * The polled RAM groups retain pending punches through this handoff. */
    u8 *zero=po->ram,script=zero[0x50];
    if(po->mac_action==PO_MAC_HITSTUN){
        /* E3 $68 checks occur at the end of the hurt poses, not on contact.
         * Mode 2 skips both final holds on the odd-side scripts; mode 1
         * skips the final long hold on either side. */
        u8 tail=po->mac_vm.timer-((script&0x7E)==0x10?20:14);
        if(tail==zero[0x68] && (tail==1 || (tail==2 && (script&1))))po->mac_vm.timer=1;
        if(script&128)zero[0x59]=0; /* $82E1: new reaction script. */
        if(script==0x88)zero[0xF0]=4; /* Recoil's EC $10 cue follows contact. */
        zero[0x50]=script&0x7F;
    }
    if((u8)(script-0x81)<2){
        zero[0x50]=script&0x7F;zero[0x51]=zero[0x59]=0;
        zero[0x76]=zero[0x77]=0;
        SyncMacMirrors(po);
        return;
    }
	PO_MacActionVM_FrameInput(&po->mac_vm, po->ram, PO_RAM_SIZE, po->input_now, pressed, &po->reward_vm,
		po->round_flow.phase == PO_ROUND_FLOW_PHASE_FIGHT ? 1 : 0);
	SyncMacMirrors(po);
    /* Bank $0B FD ($85C1): extension selects the incoming hurt script.
     * Contact 4 is a landed normal punch; its return has no retracting FD cues. */
    u8 contact_pose=po->mac_vm.punch_connected,t=po->mac_action_timer;
    u8 cue=255,gap=2,retracted=0;
    if(po->mac_vm.last_result==PO_MACACTION_RESULT_STARTED){
        zero[0x59]=0;
        /* $8319 latches the combo path before a windup can open a new combo. */
        zero[0x5B]=zero[0x4A] && zero[0x4B];
    }
    if((u8)(po->mac_action-PO_MAC_LEFT_HEAD)<2){
        if(!contact_pose){cue=t-14;retracted=4;}
        else if(contact_pose==1)cue=t-9-!(zero[0x51]&1);
    }else if(po->mac_action==PO_MAC_STAR_PUNCH){
        gap=3;
        if(!contact_pose){cue=t-42;retracted=4;}
        else if(contact_pose==2)cue=t-14;
    }
    if(cue==gap)zero[0x59]=2;
    else if(!cue)zero[0x59]=retracted;
    /* $F7 defense changes are narrower than the full dodge animation. */
    if(po->mac_action>=PO_MAC_DODGE_LEFT && po->mac_action<=PO_MAC_BLOCK){
        u8 defense=0,timer=po->mac_action_timer;
        if(po->mac_action<=PO_MAC_DODGE_RIGHT){
            u8 right=po->mac_action==PO_MAC_DODGE_RIGHT;
            if(zero[0x53]>=96){
                if(timer>2+2*right)defense=255;
            }else{
                timer-=right;
                if((u8)(timer-11)<18)defense=255;
                else if(timer>=6+right && timer<=10)defense=128;
            }
        }else if(po->mac_action==PO_MAC_DUCK){
            if(timer>=2)defense=128;
        }else if(timer<=14)defense=8;
        zero[0x76]=zero[0x77]=defense;
    }
    /* E6 pauses landed uppercuts for timers 32..2, and combo punches
     * during their final return poses. Evasions skip that clock command. */
    u8 contact=po->mac_vm.punch_connected;
    if(contact==3 || (contact && PO_RamRead8(po,0x51)==0x80 &&
       po->mac_action>=PO_MAC_LEFT_BODY && po->mac_action<=PO_MAC_RIGHT_HEAD)){
        u8 limit=contact==3?32:po->mac_action>=PO_MAC_LEFT_HEAD?7:3;
        PO_RamWrite8(po,0x301,(PO_RamRead8(po,0x301)&0xFE) |
            ((u8)(po->mac_action_timer-2)<limit-1));
    }
    /* E5 posts the defense request during windup; $C2F7 consumes it on
     * the following update, not when the punch is first selected. */
    if((po->mac_action>=PO_MAC_LEFT_BODY && po->mac_action<=PO_MAC_RIGHT_HEAD &&
       !po->mac_vm.punch_connected &&
       (po->mac_action_timer==(po->mac_action==PO_MAC_RIGHT_BODY?18:17) ||
        ((previous==PO_MAC_NEUTRAL || previous==PO_MAC_BLOCK) &&
         po->mac_action_timer<(po->mac_action==PO_MAC_RIGHT_BODY?18:17)))) ||
    /* The uppercut E5 cue is 34 updates into its 77-update script;
     * native guard dispatch consumes that request on the next update. */
       (po->mac_action==PO_MAC_STAR_PUNCH && po->mac_action_timer==43)){
        PO_RamWrite8(po,0x74,po->mac_action==PO_MAC_STAR_PUNCH?4:MacPunchSlot(po));
        PO_RamWrite8(po,0x99,1);
    }
}

#if PO_ROM_MAC_MOTION
#include "PunchOutMacMotion.inc"
#else
#define MacFrame MacFrameLegacy
#endif

static u8 MacPunchIsActive(PunchOutCore *po)
{
#if PO_ROM_MAC_MOTION
    return (po->ram[0x58]&128)!=0; /* Original F0 contact request. */
#else
	return PO_MacActionVM_PunchIsActive(&po->mac_vm);
#endif
}

/* The ROM gives both lateral dodges the same two incoming defenses.
 * Hand/head/body vulnerability is supplied by the live $B6..$B9 script. */
static u8 MacAvoidsCurrentOpponentAction(PunchOutCore *po)
{
    u8 *zero=po->ram;
    return (zero[0x76]&128)!=0;
}
static u8 MacPunchSlot(PunchOutCore *po)
{
    switch(po->mac_action) {
    case PO_MAC_LEFT_BODY: return 3;
    case PO_MAC_RIGHT_BODY: return 2;
    case PO_MAC_LEFT_HEAD: return 1;
    default: return 0;
    }
}
static u8 MacPunchDamage(PunchOutCore *po)
{
    u8 strength=po->mac_action == PO_MAC_STAR_PUNCH ? 15 : po->mac_action == PO_MAC_LEFT_BODY ? 4 : 5;
    u8 defense=PO_RamRead8(po,0xB6+MacPunchSlot(po));
    return defense < strength ? strength-defense : 0;
}

/* ROM $5C2 thresholds: remaining opening time selects combo length. */


/* $8974: the star is usable one update after its twenty-field animation.
 * Opponent scripts supply $344 when the award can start. */
/* Normal ring-crowd script $8CD8: address choices consume RNG even when
 * their visual tile writes are handled separately. One command per update,
 * including draw commands; $88 chooses the original short/long pause. */
static const u8 crowd_pauses[4] PROGMEM={55,88,40,54};
static void CrowdFrame(PunchOutCore *po){
#if PO_ROM_MAC_MOTION
    u8 error=PO_NativeCrowd_Frame(po->ram,PO_RAM_SIZE,po,PO_MacMotionRead);
    if(error)po->ram[0xCF]=error;
    return;
#endif
    u8 *state=po->ram+0x42; /* Zero-page bytes retain their packed offsets. */
    u8 timer=state[0],pc=state[1];
    if(timer>1)--timer;
    else {
        /* $8CD8 alternates random address / draw, with a pause every
         * sixteen bytes; $0F,$00 loops. Tile identities do not affect RNG. */
        pc&=63;timer=1;
        if(!(pc&1)){
            u8 rng=PO_GameplayRam_Random(po->ram,PO_RAM_SIZE,0);
            if((pc&15)==14){
                u8 delays=pgm_read_byte(crowd_pauses+(pc>>4));
                timer=(rng&15)<8 ? delays&15 : delays>>4;
                ++pc;
            }
        }
        ++pc;
    }
    state[0]=timer;state[1]=pc;
}

static void StarAwardFrame(PunchOutCore *po)
{
    u8 pending=PO_RamRead8(po,0x343);
    if(PO_RamRead8(po,0x341)){
        u8 stars=PO_GameplayRam_GetMacStars(po->ram,PO_RAM_SIZE)+PO_RamRead8(po,0x341);
        if(stars&128)stars=0;
        else if(stars>=3){
            stars=3;
            /* $8967: reaching the cap replenishes an empty response budget. */
            if(!PO_RamRead8(po,0x348))PO_RamWrite8(po,0x348,PO_RamRead8(po,0x5B3));
        }
        PO_GameplayRam_SetMacStars(po->ram,PO_RAM_SIZE,stars);
        PO_RamWrite8(po,0x341,0);
    }
    if(pending&0x80){
        if(PO_RamRead8(po,0x344))PO_RamWrite8(po,0x343,20);
    }else if(pending){
        --pending;
        PO_RamWrite8(po,0x343,pending);
        if(pending==16)PO_RamWrite8(po,0xF1,3);
        if(!pending){PO_RamWrite8(po,0x344,0);PO_RamWrite8(po,0x341,1);}
    }
}

static void StartMacContactRecovery(PunchOutCore *po,u8 script);
static void ApplyMacPunchHit(PunchOutCore *po, u8 hit_kind, u8 control_reason)
{
	u8 opponent_health;
    PO_RamWrite8(po,0x344,0); /* New contact invalidates the previous star origin. */
    u8 hippo=po->opponent_body_bank==1;
    u8 star=po->mac_action==PO_MAC_STAR_PUNCH;
    u8 combo=0;
    if(star){u8 *zero=po->ram;zero[0x4A]=zero[0x4B]=zero[0x4C]=0;} /* $825D. */
    /* $9A3E/$9A7A: any live opening uses the free combo return,
     * including its first hit before $4B has been initialized. */
    u8 combo_return=!star && PO_RamRead8(po,0x4A);
    /* Hippo uses the same ROM contact path: the mouth punch deals normal
     * damage, then the opponent script opens the belly combo window. */
    u8 damage=combo_return && PO_RamRead8(po,0x5B)?PO_RamRead8(po,0x5C5):PO_RamRead8(po,0xBA)?po->opponent_stamina:MacPunchDamage(po);
    if(star){
        if(PO_RamRead8(po,0x3CB)==1)damage=po->opponent_stamina;
        else if(!PO_RamRead8(po,0xBA))damage+=PO_RamRead8(po,0x5D3); /* $836F. */
    }
    opponent_health = PO_RewardVM_ApplyMacHitCustom(&po->reward_vm, po->ram, PO_RAM_SIZE,
        hit_kind, damage, hit_kind == PO_REWARD_HIT_STAR ? 500 : 100);
    /* $81E0/$8382: a landed punch restores the opponent windup delay. */
    if(opponent_health || (combo_return && PO_RamRead8(po,0x5B)))
        PO_RamWrite8(po,0x581,PO_RamRead8(po,0x580));
	SyncGameplayFieldsFromRam(po);

#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
    PO_MacActionVM_MarkPunchConnected(&po->mac_vm);
#endif
#if PO_ROM_MAC_MOTION
    po->ram[0x58]=3;
#endif
    po->mac_vm.punch_connected=4-star;
    if(star){
        StartMacContactRecovery(po,13); /* $83B2: retain Mac's star script and wait for both fighters. */
    }
    /* ROM normal-punch result 3: finish the hit recovery, then wait for FF. */
    if(po->mac_action>=PO_MAC_LEFT_BODY && po->mac_action<=PO_MAC_RIGHT_HEAD){
        po->mac_vm.timer=combo_return?(po->mac_action==PO_MAC_LEFT_BODY?10:po->mac_action==PO_MAC_RIGHT_BODY?9:14):
            po->mac_action==PO_MAC_LEFT_BODY?17:po->mac_action==PO_MAC_RIGHT_BODY?19:21;
        PO_RamWrite8(po,0x51,combo_return?0x80:0x81);
        if(!combo_return)PO_RamWrite8(po,0x91,0x81); /* $8550 paired wait. */
    }
	SyncMacMirrors(po);

    if(!star && PO_RamRead8(po,0x4A) && opponent_health) {
        u8 remaining=PO_RamRead8(po,0x4B);
        if(remaining && PO_RamRead8(po,0x5B)) {
            --remaining;
            /* Don I's ROM $9583: FE FE FD FF 02 accepts any opening,
             * then alternates hands at the same height. $5C4 bounds the
             * sequence (96 initially), rather than the short stun count. */
            if(po->current_match==3 && PO_RamRead8(po,0x4C)) {
                if(!remaining)remaining=1;
                u8 budget=PO_RamRead8(po,0x5C4);
                if(budget) --budget;
                PO_RamWrite8(po,0x5C4,budget);
                if(!budget || (PO_RamRead8(po,0x3B0)^1)!=MacPunchSlot(po))
                    PO_RamWrite8(po,0x4C,0);
            }
        }
        else if(!remaining) {
            u8 index=0;
            while(PO_RamRead8(po,0x4A)>PO_CombatDataByte(po->current_match,index))index+=2;
            remaining=PO_CombatDataByte(po->current_match,index+1);
            if(po->current_match==3)PO_RamWrite8(po,0x4C,PO_RamRead8(po,0x5C4)!=0);
        }
        PO_RamWrite8(po,0x3B0,MacPunchSlot(po));
        PO_RamWrite8(po,0x4B,remaining);
        PO_RamWrite8(po,0x4A,remaining?32:0);
        combo=remaining!=0;
    }
	/* Original contact reaction: $8D + hand/height slot ($B809). */
	PO_RamWrite8(po,0x90,star && !PO_RamRead8(po,0xBA)?0x82:
        (opponent_health && combo?0x91:0x8D)+MacPunchSlot(po));
	po->opponent_action = opponent_health == 0 ? PO_OPP_KNOCKDOWN : PO_OPP_STUN;
	po->opponent_action_timer = opponent_health == 0 || hippo ? 90 : 18;
	po->opponent_event_flags = 0;
	po->opponent_phase = opponent_health == 0 ? PO_OPP_PHASE_KNOCKDOWN : PO_OPP_PHASE_STUN;
	ApplyMacHitFx(po);
    StartMacContactRecovery(po,0); /* $8540 clears contact strengths/defenses after every hit. */

	if(opponent_health == 0)
	{
        /* Finish the fatal punch before $B590 requests Mac's retreat. */
        if(po->mac_action==PO_MAC_STAR_PUNCH)po->mac_vm.timer=33;
        PO_RamWrite8(po,0x51,0x81);
        PO_RamWrite8(po,0x91,PO_RamRead8(po,0x91)|1);
		PO_GameplayRam_RecordOpponentKnockdown(po->ram, PO_RAM_SIZE, 0x30);
		PO_RoundFlow_StartOpponentKnockdown(&po->round_flow, po->ram, PO_RAM_SIZE);
		SyncGameplayFieldsFromRam(po);
		PO_RamWrite8(po, PO_RAM_OPP_KNOCKED_DOWN, 1);
        PO_RamWrite8(po,0xBA,0);
	}
}

static void StartMacContactRecovery(PunchOutCore *po,u8 script)
{
    u8 *zero=po->ram;
    /* Script zero performs $8540 alone; $80 evasion skips $8550. */
    if(script){
        zero[0x50]=script;
        zero[0x51]=zero[0x91]=0x81;
    }
#ifdef __AVR__
    /* The optimizer expands the C loop into ten four-byte STS instructions.
     * Keep the two zero-page regions compact; this runs only on contact. */
    u8 *cursor=zero+0x74,count;
    __asm__ __volatile__(
        "st Z+,__zero_reg__\n\tst Z+,__zero_reg__\n\t"
        "st Z+,__zero_reg__\n\tst Z+,__zero_reg__\n\t"
        "adiw r30,60\n\tldi %1,6\n\t"
        "1: st Z+,__zero_reg__\n\tdec %1\n\tbrne 1b"
        : "+z"(cursor),"=&d"(count) : : "cc","memory");
#else
    for(u8 i=1;i<=4;++i)zero[0x73+i]=zero[0xB3+i]=0;
    zero[0xB8]=zero[0xB9]=0;
#endif
}

#if PO_ROM_MAC_MOTION
#include "PunchOutMacContact.inc"
#else
static void FightHitRules(PunchOutCore *po)
{
	u8 flags;
	u8 event;
	u8 mac_locked;
    u8 blocked=0,trade=0;
    u8 *zero=po->ram;

	flags = 0;
    u8 punch_damage=MacPunchDamage(po);
    if(punch_damage && po->opponent_phase != PO_OPP_PHASE_KNOCKDOWN)
        flags |= PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN | PO_OPP_FLAG_HEAD_OPEN;
	/* $98 is the animation's contact handshake. A state classification is
	 * not a strike: tells, idle loops and recovery must never damage Mac. */
	flags &= ~PO_OPP_FLAG_CAN_HIT_MAC;
	if(PO_RamRead8(po, 0x98) & 0x80)
	{
		if(PO_RamRead8(po, 0xB5)) flags |= PO_OPP_FLAG_CAN_HIT_MAC;
		po->opponent_attack_connected = 0;
	}
	mac_locked = ((po->mac_action == PO_MAC_HITSTUN && (zero[0x50]&127)!=8) || po->mac_action == PO_MAC_KNOCKDOWN) ? 1 : 0;
	event = PO_FightContactVM_Frame(&po->fight_contact_vm,
		po->mac_action,
		po->opponent_action,
		flags,
		MacPunchIsActive(po),
		1,
		po->mac_punch_connected,
		MacAvoidsCurrentOpponentAction(po),
		mac_locked,
		po->opponent_attack_connected,
		po->opponent_stamina);

    /* $82A7: an outgoing punch can trade with the opponent's live strength,
     * even without a new $98 strike request. Combo follow-ups bypass it. */
    u8 defense=zero[0x76+(zero[0xB4]&1)];
    if(event==PO_FIGHTCONTACT_EVENT_MAC_HIT_OPPONENT &&
       (po->mac_action==PO_MAC_STAR_PUNCH || !zero[0x4A] || !zero[0x5B]) &&
       !(defense&128) && zero[0xB5]>defense){
        trade=punch_damage;
        zero[0x90]=0x8D+(zero[0x74]&3);
        if(po->mac_action==PO_MAC_STAR_PUNCH)zero[0x4A]=zero[0x4B]=zero[0x4C]=0;
        PO_RamWrite8(po,0x344,0);
        event=PO_FIGHTCONTACT_EVENT_OPPONENT_HIT_MAC;
    }
	if(event == PO_FIGHTCONTACT_EVENT_MAC_HIT_OPPONENT)
	{
		ApplyMacPunchHit(po, po->fight_contact_vm.last_hit_kind, po->fight_contact_vm.last_control_reason);
	}
	else if(event == PO_FIGHTCONTACT_EVENT_OPPONENT_WHIFF)
	{
		po->opponent_attack_connected = 1;
        PO_RewardVM_OnDodge(&po->reward_vm, po->ram, PO_RAM_SIZE);
        SyncGameplayFieldsFromRam(po);

	}
	else if(event == PO_FIGHTCONTACT_EVENT_OPPONENT_HIT_MAC)
	{
		/* $8150: guard defense is 8; stronger attacks break through. */
        u8 defense=zero[0x76+(zero[0xB4]&1)];
        /* $849F also runs for a fatal block ($80EF). Choose the punch's
         * side/height before contact recovery clears its source bytes. */
        u8 reaction=zero[0x5A]&128?zero[0x5A]:((zero[0xB4]&1)|0x90)+zero[0x59];
        u8 health,duration=39;
        /* Bank $0B hurt scripts: $92 returns in 31 updates, $93..$95
         * in 35; $90/$91 use 39. Guard recoil still owns its 11 updates. */
        if((u8)(reaction-0x92)<4)duration=reaction==0x92?31:35;
        blocked=defense==8 && zero[0xB5]<=8;
        if(blocked) {
            PO_RewardVM_OnMiss(&po->reward_vm,po->ram,PO_RAM_SIZE);
            PO_RamWrite8(po,0x3D2,0x82);
            health=PO_GameplayRam_DamageMac(po->ram,PO_RAM_SIZE,zero[0xBC]?2:4);
            duration=11;
            if(health)reaction=0x88;
        } else {
            /* $8131: clean hits shorten subsequent windups, to the profile floor.
             * Preserve the ROM's eight-bit subtraction before its unsigned clamp. */
            if(!trade){
            u8 delay=PO_RamRead8(po,0x581)-PO_RamRead8(po,0x582);
            u8 floor=PO_RamRead8(po,0x583);
            PO_RamWrite8(po,0x581,delay<floor?floor:delay);
            }
            /* $815D: clean-hit strength includes the opponent profile bonus. */
            u8 damage=zero[0xB5]+PO_RamRead8(po,0x5AF)-defense;
            health=PO_RewardVM_ApplyOpponentHitMacCost(&po->reward_vm,po->ram,PO_RAM_SIZE,damage,trade?1:3);
            if(trade){
                trade=128|PO_GameplayRam_DamageOpponent(po->ram,PO_RAM_SIZE,trade,0);
                PO_RamWrite8(po,0x3D2,health?0x81:0);
            }
            /* $852B replenishes four opponent HP only on an unblocked hit. */
            if(!trade && po->opponent_stamina<=PO_RamRead8(po,0x5D7))
                PO_GameplayRam_SetOpponentHealth(po->ram,PO_RAM_SIZE,po->opponent_stamina+4);
            po->opponent_attack_connected=1;
            ApplyOpponentHitFx(po);
        }
        /* Knockdown timing belongs to round_flow; its action timer is unused. */
        StartMacAction(po,health?PO_MAC_HITSTUN:PO_MAC_KNOCKDOWN,duration);
        StartMacContactRecovery(po,reaction);
        if(!health){
            blocked=0;
            PO_GameplayRam_RecordMacKnockdown(po->ram,PO_RAM_SIZE,po->round);
            PO_RoundFlow_StartMacKnockdown(&po->round_flow,po->ram,PO_RAM_SIZE);
        }
        else if(trade==128){
            PO_GameplayRam_RecordOpponentKnockdown(po->ram,PO_RAM_SIZE,0x30);
            PO_RoundFlow_StartOpponentKnockdown(&po->round_flow,po->ram,PO_RAM_SIZE);
        }
        SyncGameplayFieldsFromRam(po);
	}
    if(MacPunchIsActive(po) && !po->mac_punch_connected) {
        uint8_t slot=MacPunchSlot(po),defense=PO_RamRead8(po,0xB6+slot),guard=defense==8;
        PO_RamWrite8(po,0xF0,6);
        /* $08 means a glove block; $80+ is an evasion, not a block.
         * Dispatch the original hand/height reaction, holding AI briefly
         * so it cannot overwrite the requested animation. */
        if(guard) {
            /* $829B/$829E: a glove block cancels the pending star origin
             * and restarts guard-height tracking without the old delay. */
            PO_RamWrite8(po,0x343,0);
            PO_RamWrite8(po,0x4FD,0);
            PO_RamWrite8(po,0x90,0x85+slot);
            PO_RamWrite8(po,0x91,0x81); /* $8550 cancels any old FF signal. */
            po->opponent_action=PO_OPP_STUN;
            po->opponent_phase=PO_OPP_PHASE_STUN;
            po->opponent_action_timer=12;
            PO_RamWrite8(po,0xF0,4);
        }
        /* $8288: insufficient strength against a positive defense below
         * eight is a harmless miss. Only glove blocks/evasions cost a heart. */
        if(guard || (defense&0x80))PO_RewardVM_OnMiss(&po->reward_vm,po->ram,PO_RAM_SIZE);
#if PO_ROM_MAC_MOTION
        po->ram[0x58]=guard?1:2;
        po->ram[0xBB]=(guard || (defense&128 && defense!=128));
#endif
        PO_MacActionVM_MarkPunchConnected(&po->mac_vm);
        if(po->mac_action>=PO_MAC_LEFT_BODY && po->mac_action<=PO_MAC_RIGHT_HEAD){
            /* Result 1 recoils until both scripts finish. Result 2 misses
             * into Mac's own neutral return. These are not hit recoveries. */
            po->mac_vm.timer=guard?(po->mac_action==PO_MAC_LEFT_BODY?19:po->mac_action==PO_MAC_RIGHT_BODY?18:25):
                po->mac_action==PO_MAC_LEFT_BODY?21:po->mac_action==PO_MAC_RIGHT_BODY?20:29;
            PO_RamWrite8(po,0x51,guard?0x81:0x80);
        }
        else if(po->mac_action==PO_MAC_STAR_PUNCH && (defense&128)){
            po->mac_vm.timer=37; /* $9C2E evasion return is three updates longer than a hit. */
            StartMacContactRecovery(po,defense==128?0:13); /* $827B skips the paired wait for $80. */
            po->mac_vm.punch_connected=2; /* Consumed contact, with the distinct evasion artwork. */
        }
#if PO_ROM_MAC_MOTION
        if(guard || (defense&128))StartMacContactRecovery(po,0);
#endif
        SyncMacMirrors(po);
        SyncGameplayFieldsFromRam(po);
    }
	if(PO_RamRead8(po, 0x98) & 0x80)
	{
        /* $8150: dodge=4, ordinary miss=2, landed=3. F0 uses separate
         * branch-list entries for these outcomes; $BD keeps the result. */
        u8 outcome=blocked?1:event == PO_FIGHTCONTACT_EVENT_OPPONENT_HIT_MAC ? 3 :
            event == PO_FIGHTCONTACT_EVENT_OPPONENT_WHIFF && PO_RamRead8(po,0x76)==255 ? 4 : 2;
        PO_RamWrite8(po,0x98,outcome);
        PO_RamWrite8(po,0xBD,outcome);
        if(event==PO_FIGHTCONTACT_EVENT_OPPONENT_WHIFF) {
            PO_RamWrite8(po,0xB4,0);
            PO_RamWrite8(po,0xB5,0);
        }
	}

}



#endif
static void ApplyRoundFlowResult(PunchOutCore *po, u8 result)
{
    if(result==PO_ROUND_FLOW_RESULT_OPPONENT_GETUP || result==PO_ROUND_FLOW_RESULT_MAC_GETUP){
        /* Replace the interrupted pattern as well as its displayed pose.
         * $B4D1 selects set 7 after Mac rises; an opponent restart selects
         * post-knockdown set 1 ($B12B), preserving clock/profile progress. */
        PO_RamWrite8(po,0x36,result==PO_ROUND_FLOW_RESULT_MAC_GETUP?2:1);
        PO_RamWrite8(po,0x37,0x80);
        PO_RamWrite8(po,0xBA,0);
    }
	if(result == PO_ROUND_FLOW_RESULT_OPPONENT_GETUP)
	{
        PO_RamWrite8(po,0xBA,0);
		PO_RamWrite8(po,0x90,0x81);
		po->opponent_action = PO_OPP_IDLE;
		po->opponent_action_timer = 0;
		po->opponent_attack_connected = 0;
		po->opponent_phase = PO_OPP_PHASE_IDLE;
		po->opponent_event_flags = 0;
		po->screen_flash = 2;
		return;
	}

	if(result == PO_ROUND_FLOW_RESULT_MAC_GETUP)
	{
		PO_RamWrite8(po,0x90,0x81);
        StartMacAction(po,PO_MAC_NEUTRAL,0);
		po->camera_shake = 2;
        PO_RamWrite8(po,0x50,0x81);PO_RamWrite8(po,0x51,0x80);PO_RamWrite8(po,0x91,0);
		return;
	}

	if(result == PO_ROUND_FLOW_RESULT_NEXT_ROUND)
	{
		po->round = po->round_flow.round;
        StartMacAction(po,PO_MAC_NEUTRAL,0);
		PO_RamWrite8(po,0x90,0x81);
		po->opponent_action = PO_OPP_IDLE;
		po->opponent_action_timer = 0;
		po->opponent_attack_connected = 0;
		po->opponent_phase = PO_OPP_PHASE_IDLE;
		po->opponent_event_flags = 0;
		PO_GameplayRam_SetMacCanPunch(po->ram, PO_RAM_SIZE, 1);
		return;
	}

	if(result == PO_ROUND_FLOW_RESULT_OPPONENT_TKO ||
		result == PO_ROUND_FLOW_RESULT_MAC_KO ||
		result == PO_ROUND_FLOW_RESULT_DECISION ||
			result == PO_ROUND_FLOW_RESULT_MAC_DECISION ||
			result == PO_ROUND_FLOW_RESULT_OPP_DECISION)
	{
		PO_RamWrite8(po, PO_RAM_INIT_FIGHT, 1);
		PO_RamWrite8(po, PO_RAM_FIGHT_START_SEQ, 0);
		PO_GameplayRam_SetMacCanPunch(po->ram, PO_RAM_SIZE, 0);
	}
}

static void CaptureDebugRam(PunchOutCore *po)
{
#if PO_DIAGNOSTICS
	po->dbg_reward_event = po->reward_vm.last_event;
	po->dbg_reward_result = po->reward_vm.last_result;
	po->dbg_reward_damage = po->reward_vm.last_damage;
	po->dbg_reward_score_code = po->reward_vm.last_score_code;
	po->dbg_reward_flags = po->reward_vm.last_flags;
	po->dbg_reward_landed = po->reward_vm.last_landed;
	po->dbg_reward_threshold = po->reward_vm.last_star_threshold;
	po->dbg_reward_health = po->reward_vm.last_health;

	po->dbg_mac_event = po->mac_vm.last_event;
	po->dbg_mac_result = po->mac_vm.last_result;
	po->dbg_mac_can_punch = po->mac_vm.last_can_punch;
	po->dbg_mac_active_window = po->mac_vm.last_active_window;
	po->dbg_mac_flags = po->mac_vm.last_flags;
	po->dbg_mac_punch_kind = po->mac_vm.last_punch_kind;

	po->dbg_fight_contact_event = po->fight_contact_vm.last_event;
	po->dbg_fight_contact_result = po->fight_contact_vm.last_result;
	po->dbg_fight_contact_flags = po->fight_contact_vm.last_flags;
	po->dbg_fight_contact_hit_kind = po->fight_contact_vm.last_hit_kind;
	po->dbg_fight_contact_control = po->fight_contact_vm.last_control_reason;
	po->dbg_fight_contact_opp_flags = po->fight_contact_vm.last_opponent_flags;

	po->dbg_round_phase = po->round_flow.phase;
	po->dbg_round_result = po->round_flow.last_result;
	po->dbg_round_count = po->round_flow.count;
	po->dbg_round_timer = po->round_flow.timer;
	po->dbg_round_winner = po->round_flow.winner;
	po->dbg_referee_result = po->round_flow.referee_vm.last_result;
	po->dbg_referee_rule = po->round_flow.referee_vm.last_rule;
	po->dbg_referee_owner = po->round_flow.referee_vm.owner;
	po->dbg_referee_target = po->round_flow.referee_vm.count_target;
	po->dbg_referee_meter = po->round_flow.referee_vm.getup_meter;
	po->dbg_referee_needed = po->round_flow.referee_vm.getup_needed;
	po->dbg_referee_health = po->round_flow.referee_vm.getup_health;

	po->dbg_control_reason = po->bank0_control_vm.last_reason;
	po->dbg_control_flags36 = po->bank0_control_vm.last_flags36;
	po->dbg_control_request37 = po->bank0_control_vm.last_request37;
	po->dbg_control_selected_hint = po->bank0_control_vm.last_selected_hint;

	po->dbg_contact_reason = po->bank0_contact_vm.last_reason;
	po->dbg_contact_result = po->bank0_contact_vm.last_result;
	po->dbg_contact_byte = po->bank0_contact_vm.last_contact_byte;
	po->dbg_contact_write36 = po->bank0_contact_vm.last_write36;
	po->dbg_contact_0322 = po->bank0_contact_vm.last_0322;
	po->dbg_contact_03c3 = po->bank0_contact_vm.last_03c3;
	po->dbg_contact_70 = po->bank0_contact_vm.last_70;
	po->dbg_contact_fx = po->bank0_contact_vm.last_fx;
	po->dbg_contact_fx_drop = po->bank0_contact_vm.last_fx_drop;
	po->dbg_contact_round_lock_clear = po->bank0_contact_vm.last_round_lock_clear_mask;
	po->dbg_contact_drop_reason = po->bank0_contact_vm.last_drop_reason;
	po->dbg_contact_drop_byte = po->bank0_contact_vm.last_drop_contact_byte;
	po->dbg_contact_drop_hit_kind = po->bank0_contact_vm.last_drop_hit_kind;
	po->dbg_contact_drop_control = po->bank0_contact_vm.last_drop_control_reason;

	po->dbg_framepath_routine = po->bank0_framepath_vm.last_routine;
	po->dbg_framepath_result = po->bank0_framepath_vm.last_result;
	po->dbg_framepath_04fd = po->bank0_framepath_vm.last_04fd;
	po->dbg_framepath_04fe = po->bank0_framepath_vm.last_04fe;
	po->dbg_framepath_04ff = po->bank0_framepath_vm.last_04ff;
	po->dbg_framepath_a0 = po->bank0_framepath_vm.last_a0;
	po->dbg_framepath_a1 = po->bank0_framepath_vm.last_a1;

	po->dbg_framecmd_result = po->bank0_framecmd_vm.last_result;
	po->dbg_framecmd_command = po->bank0_framecmd_vm.last_command;
	po->dbg_framecmd_handler = po->bank0_framecmd_vm.last_handler;
	po->dbg_framecmd_param = po->bank0_framecmd_vm.last_param;
	po->dbg_framecmd_pc = po->bank0_framecmd_vm.last_pc;
	po->dbg_framecmd_92 = po->bank0_framecmd_vm.last_92;
	po->dbg_framecmd_a0 = po->bank0_framecmd_vm.last_a0;
	po->dbg_framecmd_a1 = po->bank0_framecmd_vm.last_a1;
	po->dbg_framecmd_b0 = po->bank0_framecmd_vm.last_b0;
	po->dbg_framecmd_b1 = po->bank0_framecmd_vm.last_b1;
	po->dbg_framecmd_ac = po->bank0_framecmd_vm.last_ac;
	po->dbg_framecmd_50 = po->bank0_framecmd_vm.last_50;
	po->dbg_framecmd_d2 = po->bank0_framecmd_vm.last_d2;
	po->dbg_framecmd_05b8 = po->bank0_framecmd_vm.last_05b8;
	po->dbg_framecmd_05b9 = po->bank0_framecmd_vm.last_05b9;
	po->dbg_framecmd_05ba = po->bank0_framecmd_vm.last_05ba;
	po->dbg_framecmd_05bb = po->bank0_framecmd_vm.last_05bb;
	po->dbg_framecmd_05bc = po->bank0_framecmd_vm.last_05bc;

	po->dbg_bank1_contact_result = po->bank1_contact_vm.last_result;
	po->dbg_bank1_contact_flags = po->bank1_contact_vm.last_flags;
	po->dbg_bank1_contact_damage = po->bank1_contact_vm.last_damage;
	po->dbg_bank1_contact_avoid_rule = po->bank1_contact_vm.last_avoid_rule;
	po->dbg_bank1_contact_final_avoids = po->bank1_contact_vm.last_final_avoids;

	po->dbg_bank2_contact_result = po->bank2_contact_vm.last_result;
	po->dbg_bank2_contact_flags = po->bank2_contact_vm.last_flags;
	po->dbg_bank2_contact_damage = po->bank2_contact_vm.last_damage;
	po->dbg_bank2_contact_avoid_rule = po->bank2_contact_vm.last_avoid_rule;
	po->dbg_bank2_contact_base_avoids = po->bank2_contact_vm.last_base_avoids;
	po->dbg_bank2_contact_final_avoids = po->bank2_contact_vm.last_final_avoids;

	po->dbg_bank3_contact_result = po->bank3_contact_vm.last_result;
	po->dbg_bank3_contact_flags = po->bank3_contact_vm.last_flags;
	po->dbg_bank3_contact_damage = po->bank3_contact_vm.last_damage;
	po->dbg_bank3_contact_avoid_rule = po->bank3_contact_vm.last_avoid_rule;
	po->dbg_bank3_contact_base_avoids = po->bank3_contact_vm.last_base_avoids;
	po->dbg_bank3_contact_final_avoids = po->bank3_contact_vm.last_final_avoids;

	po->dbg_bank4_contact_result = po->bank4_contact_vm.last_result;
	po->dbg_bank4_contact_flags = po->bank4_contact_vm.last_flags;
	po->dbg_bank4_contact_damage = po->bank4_contact_vm.last_damage;
	po->dbg_bank4_contact_avoid_rule = po->bank4_contact_vm.last_avoid_rule;
	po->dbg_bank4_contact_base_avoids = po->bank4_contact_vm.last_base_avoids;
	po->dbg_bank4_contact_final_avoids = po->bank4_contact_vm.last_final_avoids;

	po->dbg_bank5_contact_result = po->bank5_contact_vm.last_result;
	po->dbg_bank5_contact_flags = po->bank5_contact_vm.last_flags;
	po->dbg_bank5_contact_damage = po->bank5_contact_vm.last_damage;
	po->dbg_bank5_contact_avoid_rule = po->bank5_contact_vm.last_avoid_rule;
	po->dbg_bank5_contact_base_avoids = po->bank5_contact_vm.last_base_avoids;
	po->dbg_bank5_contact_final_avoids = po->bank5_contact_vm.last_final_avoids;

	po->dbg_ram35 = PO_RamRead8(po, 0x0035);
	po->dbg_ram36 = PO_RamRead8(po, 0x0036);
	po->dbg_ram37 = PO_RamRead8(po, 0x0037);
	po->dbg_ram39 = PO_RamRead8(po, 0x0039);
	po->dbg_ram3a = PO_RamRead8(po, 0x003A);
	po->dbg_ram90 = PO_RamRead8(po, 0x0090);
	po->dbg_ram92 = PO_RamRead8(po, 0x0092);
	po->dbg_ram3d = PO_RamRead8(po, 0x003D);
	po->dbg_ram0580 = PO_RamRead8(po, 0x0580);
	po->dbg_ram0581 = PO_RamRead8(po, 0x0581);
	po->dbg_ram0582 = PO_RamRead8(po, 0x0582);
	po->dbg_ram0583 = PO_RamRead8(po, 0x0583);
	po->dbg_ram0584 = PO_RamRead8(po, 0x0584);
	po->dbg_ram0585 = PO_RamRead8(po, 0x0585);
	po->dbg_ram0586 = PO_RamRead8(po, 0x0586);
	po->dbg_ram0587 = PO_RamRead8(po, 0x0587);
#endif
	po->dbg_bank1_belly_timer = po->bank1_contact_vm.belly_open_timer;
}

static void FillRenderState(PunchOutCore *po, PunchOutRenderState *rs)
{
	rs->mac_pose = po->mac_action;
	rs->mac_x = 64;
	rs->mac_y = 140;

	rs->opponent_pose = po->opponent_action;
	rs->opponent_x = 64;
	rs->opponent_y = 62;
	rs->fight_graphics_valid = po->fight_graphics.valid;
	rs->fight_graphics_last_result = po->fight_graphics.last_result;
	rs->fight_graphics_source_frame = po->fight_graphics.source_frame_code;
	rs->fight_graphics_family = po->fight_graphics.family;
	rs->fight_graphics_chr_low_fe_bank = po->fight_graphics.chr_low_fe_bank;
	rs->fight_graphics_a0 = po->fight_graphics.a0;
	rs->fight_graphics_a1 = po->fight_graphics.a1;
	rs->fight_graphics_b0 = po->fight_graphics.b0;
	rs->fight_graphics_b1 = po->fight_graphics.b1;
	rs->fight_graphics_pose_ptr = po->fight_graphics.pose_ptr;

	rs->round = po->round;
	rs->timer_min = po->clock_min;
	rs->timer_sec = po->clock_sec;
	rs->timer_frame = po->clock_frame;

	rs->mac_stamina = po->mac_stamina;
	rs->mac_hearts = po->mac_hearts;
	rs->mac_stars = po->mac_stars;
	rs->score_digits[0] = po->score_digits[0];
	rs->score_digits[1] = po->score_digits[1];
	rs->score_digits[2] = po->score_digits[2];
	rs->score_digits[3] = po->score_digits[3];
	rs->score_digits[4] = po->score_digits[4];
	rs->score_digits[5] = po->score_digits[5];
	rs->mac_knockdowns = po->mac_knockdowns;
	rs->opponent_stamina = po->opponent_stamina;
	rs->opponent_knockdowns = po->opponent_knockdowns;

	rs->current_match = po->current_match;
	rs->canonical_match = po->canonical_match;
	rs->match_flags = po->match_flags;
	rs->opponent_body_bank = po->opponent_body_bank;
	rs->opponent_matchup = po->opponent_matchup;

	rs->mac_action = po->mac_action;
	rs->mac_action_timer = po->mac_action_timer;
	rs->opponent_action = po->opponent_action;
	rs->opponent_action_timer = po->opponent_action_timer;
	rs->opponent_script_index = po->opponent_script_index;
	rs->opponent_event_flags = po->opponent_event_flags;
	rs->opponent_phase = po->opponent_phase;
	rs->opponent_profile_id = po->opponent_profile_id;
	rs->opponent_profile_script = po->opponent_profile_script;
	rs->opponent_profile_flags = po->opponent_profile_flags;
	rs->opponent_profile_level = po->opponent_profile_level;
	rs->opponent_profile_difficulty = po->opponent_profile_difficulty;
	rs->opponent_rom_cmd_op = po->opponent_rom_cmd_op;
	rs->opponent_rom_cmd_a = po->opponent_rom_cmd_a;
	rs->opponent_rom_cmd_b = po->opponent_rom_cmd_b;
	rs->opponent_rom_cmd_c = po->opponent_rom_cmd_c;
	rs->opponent_rom_cmd_class = po->opponent_rom_cmd_class;
	rs->opponent_rom_cmd_family = po->opponent_rom_cmd_family;
	rs->opponent_actionset_selected = po->bank0_action_vm.last_selected;
	rs->opponent_actionset_stream = po->bank0_action_vm.last_stream_addr;

#if PO_DIAGNOSTICS
	rs->dbg_reward_event = po->dbg_reward_event;
	rs->dbg_reward_result = po->dbg_reward_result;
	rs->dbg_reward_damage = po->dbg_reward_damage;
	rs->dbg_reward_score_code = po->dbg_reward_score_code;
	rs->dbg_reward_flags = po->dbg_reward_flags;
	rs->dbg_reward_landed = po->dbg_reward_landed;
	rs->dbg_reward_threshold = po->dbg_reward_threshold;
	rs->dbg_reward_health = po->dbg_reward_health;

	rs->dbg_mac_event = po->dbg_mac_event;
	rs->dbg_mac_result = po->dbg_mac_result;
	rs->dbg_mac_can_punch = po->dbg_mac_can_punch;
	rs->dbg_mac_active_window = po->dbg_mac_active_window;
	rs->dbg_mac_flags = po->dbg_mac_flags;
	rs->dbg_mac_punch_kind = po->dbg_mac_punch_kind;

	rs->dbg_fight_contact_event = po->dbg_fight_contact_event;
	rs->dbg_fight_contact_result = po->dbg_fight_contact_result;
	rs->dbg_fight_contact_flags = po->dbg_fight_contact_flags;
	rs->dbg_fight_contact_hit_kind = po->dbg_fight_contact_hit_kind;
	rs->dbg_fight_contact_control = po->dbg_fight_contact_control;
	rs->dbg_fight_contact_opp_flags = po->dbg_fight_contact_opp_flags;

	rs->dbg_round_phase = po->dbg_round_phase;
	rs->dbg_round_result = po->dbg_round_result;
	rs->dbg_round_count = po->dbg_round_count;
	rs->dbg_round_timer = po->dbg_round_timer;
	rs->dbg_round_winner = po->dbg_round_winner;
	rs->dbg_referee_result = po->dbg_referee_result;
	rs->dbg_referee_rule = po->dbg_referee_rule;
	rs->dbg_referee_owner = po->dbg_referee_owner;
	rs->dbg_referee_target = po->dbg_referee_target;
	rs->dbg_referee_meter = po->dbg_referee_meter;
	rs->dbg_referee_needed = po->dbg_referee_needed;
	rs->dbg_referee_health = po->dbg_referee_health;

	rs->dbg_control_reason = po->dbg_control_reason;
	rs->dbg_control_flags36 = po->dbg_control_flags36;
	rs->dbg_control_request37 = po->dbg_control_request37;
	rs->dbg_control_selected_hint = po->dbg_control_selected_hint;

	rs->dbg_contact_reason = po->dbg_contact_reason;
	rs->dbg_contact_result = po->dbg_contact_result;
	rs->dbg_contact_byte = po->dbg_contact_byte;
	rs->dbg_contact_write36 = po->dbg_contact_write36;
	rs->dbg_contact_0322 = po->dbg_contact_0322;
	rs->dbg_contact_03c3 = po->dbg_contact_03c3;
	rs->dbg_contact_70 = po->dbg_contact_70;
	rs->dbg_contact_fx = po->dbg_contact_fx;
	rs->dbg_contact_fx_drop = po->dbg_contact_fx_drop;
	rs->dbg_contact_round_lock_clear = po->dbg_contact_round_lock_clear;
	rs->dbg_contact_drop_reason = po->dbg_contact_drop_reason;
	rs->dbg_contact_drop_byte = po->dbg_contact_drop_byte;
	rs->dbg_contact_drop_hit_kind = po->dbg_contact_drop_hit_kind;
	rs->dbg_contact_drop_control = po->dbg_contact_drop_control;

	rs->dbg_framepath_routine = po->dbg_framepath_routine;
	rs->dbg_framepath_result = po->dbg_framepath_result;
	rs->dbg_framepath_04fd = po->dbg_framepath_04fd;
	rs->dbg_framepath_04fe = po->dbg_framepath_04fe;
	rs->dbg_framepath_04ff = po->dbg_framepath_04ff;
	rs->dbg_framepath_a0 = po->dbg_framepath_a0;
	rs->dbg_framepath_a1 = po->dbg_framepath_a1;

	rs->dbg_framecmd_result = po->dbg_framecmd_result;
	rs->dbg_framecmd_command = po->dbg_framecmd_command;
	rs->dbg_framecmd_handler = po->dbg_framecmd_handler;
	rs->dbg_framecmd_param = po->dbg_framecmd_param;
	rs->dbg_framecmd_pc = po->dbg_framecmd_pc;
	rs->dbg_framecmd_92 = po->dbg_framecmd_92;
	rs->dbg_framecmd_a0 = po->dbg_framecmd_a0;
	rs->dbg_framecmd_a1 = po->dbg_framecmd_a1;
	rs->dbg_framecmd_b0 = po->dbg_framecmd_b0;
	rs->dbg_framecmd_b1 = po->dbg_framecmd_b1;
	rs->dbg_framecmd_ac = po->dbg_framecmd_ac;
	rs->dbg_framecmd_50 = po->dbg_framecmd_50;
	rs->dbg_framecmd_d2 = po->dbg_framecmd_d2;
	rs->dbg_framecmd_05b8 = po->dbg_framecmd_05b8;
	rs->dbg_framecmd_05b9 = po->dbg_framecmd_05b9;
	rs->dbg_framecmd_05ba = po->dbg_framecmd_05ba;
	rs->dbg_framecmd_05bb = po->dbg_framecmd_05bb;
	rs->dbg_framecmd_05bc = po->dbg_framecmd_05bc;
	rs->dbg_bank1_window_class = po->dbg_bank1_window_class;
	rs->dbg_bank1_window_source = po->dbg_bank1_window_source;
	rs->dbg_bank1_window_flags = po->dbg_bank1_window_flags;
	rs->dbg_bank1_window_confidence = po->dbg_bank1_window_confidence;
	rs->dbg_bank1_window_code = po->dbg_bank1_window_code;
	rs->dbg_bank1_belly_timer = po->dbg_bank1_belly_timer;
	rs->dbg_bank1_contact_result = po->dbg_bank1_contact_result;
	rs->dbg_bank1_contact_flags = po->dbg_bank1_contact_flags;
	rs->dbg_bank1_contact_damage = po->dbg_bank1_contact_damage;
	rs->dbg_bank1_contact_avoid_rule = po->dbg_bank1_contact_avoid_rule;
	rs->dbg_bank1_contact_final_avoids = po->dbg_bank1_contact_final_avoids;

	rs->dbg_bank2_window_class = po->dbg_bank2_window_class;
	rs->dbg_bank2_window_source = po->dbg_bank2_window_source;
	rs->dbg_bank2_window_flags = po->dbg_bank2_window_flags;
	rs->dbg_bank2_window_effects = po->dbg_bank2_window_effects;
	rs->dbg_bank2_window_confidence = po->dbg_bank2_window_confidence;
	rs->dbg_bank2_window_code = po->dbg_bank2_window_code;
	rs->dbg_bank2_contact_result = po->dbg_bank2_contact_result;
	rs->dbg_bank2_contact_flags = po->dbg_bank2_contact_flags;
	rs->dbg_bank2_contact_damage = po->dbg_bank2_contact_damage;
	rs->dbg_bank2_contact_avoid_rule = po->dbg_bank2_contact_avoid_rule;
	rs->dbg_bank2_contact_base_avoids = po->dbg_bank2_contact_base_avoids;
	rs->dbg_bank2_contact_final_avoids = po->dbg_bank2_contact_final_avoids;

	rs->dbg_bank3_window_class = po->dbg_bank3_window_class;
	rs->dbg_bank3_window_source = po->dbg_bank3_window_source;
	rs->dbg_bank3_window_flags = po->dbg_bank3_window_flags;
	rs->dbg_bank3_window_effects = po->dbg_bank3_window_effects;
	rs->dbg_bank3_window_confidence = po->dbg_bank3_window_confidence;
	rs->dbg_bank3_window_code = po->dbg_bank3_window_code;
	rs->dbg_bank3_contact_result = po->dbg_bank3_contact_result;
	rs->dbg_bank3_contact_flags = po->dbg_bank3_contact_flags;
	rs->dbg_bank3_contact_damage = po->dbg_bank3_contact_damage;
	rs->dbg_bank3_contact_avoid_rule = po->dbg_bank3_contact_avoid_rule;
	rs->dbg_bank3_contact_base_avoids = po->dbg_bank3_contact_base_avoids;
	rs->dbg_bank3_contact_final_avoids = po->dbg_bank3_contact_final_avoids;

	rs->dbg_bank4_window_class = po->dbg_bank4_window_class;
	rs->dbg_bank4_window_source = po->dbg_bank4_window_source;
	rs->dbg_bank4_window_flags = po->dbg_bank4_window_flags;
	rs->dbg_bank4_window_effects = po->dbg_bank4_window_effects;
	rs->dbg_bank4_window_confidence = po->dbg_bank4_window_confidence;
	rs->dbg_bank4_window_code = po->dbg_bank4_window_code;
	rs->dbg_bank4_contact_result = po->dbg_bank4_contact_result;
	rs->dbg_bank4_contact_flags = po->dbg_bank4_contact_flags;
	rs->dbg_bank4_contact_damage = po->dbg_bank4_contact_damage;
	rs->dbg_bank4_contact_avoid_rule = po->dbg_bank4_contact_avoid_rule;
	rs->dbg_bank4_contact_base_avoids = po->dbg_bank4_contact_base_avoids;
	rs->dbg_bank4_contact_final_avoids = po->dbg_bank4_contact_final_avoids;

	rs->dbg_bank5_window_class = po->dbg_bank5_window_class;
	rs->dbg_bank5_window_source = po->dbg_bank5_window_source;
	rs->dbg_bank5_window_flags = po->dbg_bank5_window_flags;
	rs->dbg_bank5_window_effects = po->dbg_bank5_window_effects;
	rs->dbg_bank5_window_confidence = po->dbg_bank5_window_confidence;
	rs->dbg_bank5_window_code = po->dbg_bank5_window_code;
	rs->dbg_bank5_contact_result = po->dbg_bank5_contact_result;
	rs->dbg_bank5_contact_flags = po->dbg_bank5_contact_flags;
	rs->dbg_bank5_contact_damage = po->dbg_bank5_contact_damage;
	rs->dbg_bank5_contact_avoid_rule = po->dbg_bank5_contact_avoid_rule;
	rs->dbg_bank5_contact_base_avoids = po->dbg_bank5_contact_base_avoids;
	rs->dbg_bank5_contact_final_avoids = po->dbg_bank5_contact_final_avoids;

	rs->dbg_ram35 = po->dbg_ram35;
	rs->dbg_ram36 = po->dbg_ram36;
	rs->dbg_ram37 = po->dbg_ram37;
	rs->dbg_ram39 = po->dbg_ram39;
	rs->dbg_ram3a = po->dbg_ram3a;
	rs->dbg_ram90 = po->dbg_ram90;
	rs->dbg_ram92 = po->dbg_ram92;
	rs->dbg_ram3d = po->dbg_ram3d;
	rs->dbg_ram0580 = po->dbg_ram0580;
	rs->dbg_ram0581 = po->dbg_ram0581;
	rs->dbg_ram0582 = po->dbg_ram0582;
	rs->dbg_ram0583 = po->dbg_ram0583;
	rs->dbg_ram0584 = po->dbg_ram0584;
	rs->dbg_ram0585 = po->dbg_ram0585;
	rs->dbg_ram0586 = po->dbg_ram0586;
	rs->dbg_ram0587 = po->dbg_ram0587;

#endif

	rs->opponent_rom_bank = po->opponent_rom_bank;
	rs->opponent_rom_record = po->opponent_rom_record;
	rs->opponent_rom_ptr0 = po->opponent_rom_ptr0;
	rs->opponent_rom_ptr1 = po->opponent_rom_ptr1;
	rs->opponent_rom_ptr2 = po->opponent_rom_ptr2;
	rs->opponent_rom_ptr3 = po->opponent_rom_ptr3;
	rs->opponent_rom_ptr4 = po->opponent_rom_ptr4;

	rs->screen_flash = po->screen_flash;
	rs->camera_shake = po->camera_shake;
	rs->sound_id = po->sound_id;
}

void PO_Init(PunchOutCore *po)
{
	memset(po, 0, sizeof(PunchOutCore));
	po->rng = 0x5D;
	PO_StartMatch(po, PO_MATCH_GLASS_JOE);
}

void PO_StartMatch(PunchOutCore *po, u8 match_id)
{
	PO_OpponentSelect sel;
	PO_MatchSelectInfo match_info;

	match_id = PO_MatchSelect_GetInfo(match_id, &match_info);

	ResetFightRam(po);
	PO_GetOpponentSelect(match_id, &sel);

	po->input_now = 0;
	po->input_prev = 0;
	po->input_pressed = 0;
	po->input_released = 0;

	po->fight_frame = 0;
	po->frame_60 = 0;
	po->current_match = match_id;
    PO_RamWrite8(po,0x42,1); /* Cartridge replaces phase from its entry header. */
	po->canonical_match = match_info.canonical_match;
	po->match_flags = match_info.flags;
	po->opponent_body_bank = sel.body_bank;
	po->opponent_matchup = sel.matchup;
	PO_MatchSelect_ApplyRam(po->ram, PO_RAM_SIZE, match_id, &match_info);
	PO_LoadRomOpponentHeader(po);

	po->round = 1;
	po->clock_min = 3;
	po->clock_sec = 0;
	po->clock_frame = 0;

	po->mac_action = PO_MAC_NEUTRAL;
	po->mac_action_timer = 0;
	po->mac_stamina = 96;
	po->mac_hearts = 20;
	po->mac_stars = 0;
	po->mac_knockdowns = 0;
	po->mac_punch_connected = 0;

	po->opponent_event_flags = 0;
	po->opponent_stamina = 96;
	po->opponent_knockdowns = 0;
	po->opponent_attack_connected = 0;
	po->opponent_phase = PO_OPP_PHASE_IDLE;
	po->screen_flash = 0;
	po->camera_shake = 0;
	po->sound_id = 0;

	PO_GameplayRam_InitFight(po->ram, PO_RAM_SIZE, po->round, 96, 20, 0, 96);
    /* First profile byte ($05A0), in the public match order, from Rev A. */
    {

        PO_RamWrite8(po,0x5A0,pgm_read_byte(dodge_recovery+match_id));
        PO_RamWrite8(po,0x347,pgm_read_byte(&star_profile[match_id][0]));
        PO_RamWrite8(po,0x5B1,pgm_read_byte(&star_profile[match_id][1]));
        PO_RamWrite8(po,0x5B4,pgm_read_byte(&star_profile[match_id][2]));
    }

	PO_RewardVM_Init(&po->reward_vm, po->ram, PO_RAM_SIZE);
	PO_MacActionVM_Init(&po->mac_vm, po->ram, PO_RAM_SIZE);
	PO_FightContactVM_Init(&po->fight_contact_vm);
	PO_Bank1ContactVM_Init(&po->bank1_contact_vm);
	PO_Bank2ContactVM_Init(&po->bank2_contact_vm);
	PO_Bank3ContactVM_Init(&po->bank3_contact_vm);
	PO_Bank4ContactVM_Init(&po->bank4_contact_vm);
	PO_Bank5ContactVM_Init(&po->bank5_contact_vm);
	PO_FightGraphics_Reset(&po->fight_graphics);
	SyncMacMirrors(po);
	PO_RoundFlow_Init(&po->round_flow, po->ram, PO_RAM_SIZE, po->round);
	SyncGameplayFieldsFromRam(po);

	PO_RamWrite8(po, PO_RAM_INIT_FIGHT, 0xFF);
	PO_RamWrite8(po, PO_RAM_OPP_INIT, 1);
	PO_RamWrite8(po, PO_RAM_OPP_PATTERN_INIT, 1);

	PO_OpponentStart(po);
	PO_FightProfileFrame(po);
    /* Original profile initialization publishes both exhaustion refill modes. */
    for(u8 i=0;i<2;++i){
        u8 refill=PO_RamRead8(po,0x5A7+i);
        PO_RamWrite8(po,0x32D+i*2,refill>>4);
        PO_RamWrite8(po,0x32E + i*2,refill&15);
    }
    PO_RamWrite8(po,0x348,PO_RamRead8(po,0x5B2)); /* $AB31: initial uppercut-response budget. */
#if PO_ROM_MAC_MOTION
    /* Displayed neutral pose and scroll left by the entrance's PPU writes. */
    PO_NATIVE_MAC_POSE(po)=84;PO_NATIVE_MAC_SCROLL(po)=176;
    PO_NATIVE_MAC_PATCH(po)=0;
    po->ram[0x15]=176;po->ram[0x61]=84;
    /* Original entrance leaves both retained actor pose accumulators live. */
    po->ram[0x70]=PO_NATIVE_MAC_GETUP(po)=83;
    po->ram[0x71]=PO_NATIVE_MAC_REFEREE(po)=128;
    /* $8807/$88AA/$8924: state left by the original entrance HUD setup. */
    PO_RamWrite8(po,0x320,1);PO_RamWrite8(po,0x390,1);
    PO_RamWrite8(po,0x397,96);PO_RamWrite8(po,0x39E,96);
    /* $B617: combo recognition reads this native sequence pointer. */
    po->ram[0x4E]=PO_RamRead8(po,0x5C0);po->ram[0x4F]=PO_RamRead8(po,0x5C1);
    PO_RamWrite8(po,0x308,PO_RamRead8(po,0x5DA));
    PO_RamWrite8(po,0x309,PO_RamRead8(po,0x5DB));
    po->ram[0]=1; /* Live-fight foreground request state at the handoff. */
    po->ram[0x40]=1;po->ram[0x41]=0x80;
    po->ram[0x44]=0xD8;po->ram[0x45]=0x8C;
#endif
	SyncNamedStateToRam(po);
	/* Both entrance scripts release to a neutral-script initialization. */
	PO_RamWrite8(po,0x50,0x81);
#if PO_NATIVE_VIDEO
    {u8 error=PO_NativeVideo_Handoff(match_id,po->ram,PO_RAM_SIZE);
     if(error)po->ram[0xCF]=error;}
#endif
}

void PO_SetInput(PunchOutCore *po, u8 nes_buttons)
{
	po->input_prev = po->input_now;
	po->input_now = nes_buttons;
	po->input_pressed = po->input_now & (po->input_now ^ po->input_prev);
	po->input_released = po->input_prev & (po->input_now ^ po->input_prev);
}

static void ClearContactStateIfRoundLocked(PunchOutCore *po)
{
#if PO_ROM_MAC_MOTION
    return; /* Native contact/sequence stages own their retained state. */
#endif
	if(IsBank0ControlActive(po) == 0)
	{
		return;
	}

	if(PO_RoundFlow_IsFightActive(&po->round_flow) != 0)
	{
		return;
	}

#if !defined(PO_ATLAS_RENDERER) || !PO_ATLAS_RENDERER
    PO_ContactVM_ClearRoundLockState(&po->bank0_contact_vm, po->ram, PO_RAM_SIZE);
#else
    /* The atlas build never queues the legacy contact VM, but must retain
     * its RAM cleanup at round locks. Its diagnostic sidecars are unused. */
    u8 *zp=po->ram; /* Zero page has the same layout in both RAM models. */
    zp[0xCF]=0;
#if !PO_ROM_MAC_MOTION
    zp[0xD5]&=127;zp[0xD7]&=127;
#endif
    zp[0xC1]=0;PO_RamWrite8(po,0x3C1,0);PO_RamWrite8(po,0x3C3,0);
    PO_RamWrite8(po,0x3C4,0);PO_RamWrite8(po,0x5D2,0);
    u8 code;
#if !PO_ROM_MAC_MOTION
    code=zp[0x70];
    if(zp[0x60] || zp[0x61] || (code>=0x43 && code<=0x49)){
        zp[0x60]=0;zp[0x61]=0;zp[0x70]=0;
    }
#endif
    if(PO_RamRead8(po,0x322)){PO_RamWrite8(po,0x322,0);PO_RamWrite8(po,0x321,0);}
    code=zp[0x36];if(!(code&0x80) && (code&15))zp[0x36]=0;
#endif
}

/* $A800: once-per-bout Select recovery, next-round rows of $05EE. */


void PO_Frame(PunchOutCore *po, PunchOutRenderState *rs)
{
	u8 round_result;

    /* $890D clears an exhaustion target on the update after subtraction. */
    u8 *hearts=po->ram;
#ifdef PO_PACKED_BYTES
    hearts+=0x120;
#else
    hearts+=0x320;
#endif
    if(hearts[1]&128)hearts[1]=hearts[2]=0;

	po->sound_id = 0;
#if !defined(PO_ATLAS_RENDERER) || !PO_ATLAS_RENDERER
    PO_ContactVM_BeginFrame(&po->bank0_contact_vm);
#endif
#if PO_ROM_MAC_MOTION
    /* $A5C3..$A63E: sprite DMA plus a Mac tile write can consume both
     * original NMI slots. Crowd/HUD queues then wait for another field. */
    u8 slots=2,*r=po->ram;
    /* The PPU consumes the PRIOR queue before this field's script runs.
     * Reuse legacy VM diagnostics rather than adding three bytes of RAM. */
    PO_NATIVE_MAC_SCROLL(po)=r[0x15];
    PO_NATIVE_MAC_PATCH(po)=r[0x60] && !(r[0x60]&128);
    if(PO_NATIVE_MAC_PATCH(po)){
        PO_NATIVE_MAC_POSE(po)=r[0x61];
        PO_NATIVE_MAC_GETUP(po)=r[0x70];PO_NATIVE_MAC_REFEREE(po)=r[0x71];
    }
    if(r[0x17]){r[0x17]=0;--slots;}
    if(PO_NATIVE_MAC_PATCH(po)){
#if PO_NATIVE_VIDEO
        u8 error=PO_NativeTiles_Consume(r,PO_RAM_SIZE);
        if(error)r[0xCF]=error;
#else
        r[0x60]=0;
#endif
        --slots;
    }
    if(slots){
        PO_RamWrite8(po,0x4A0,0);
        if(PO_RamRead8(po,0x410)&128)PO_RamWrite8(po,0x410,0);
        switch(po->fight_frame&3){
            case 0: PO_RamWrite8(po,0x325,0);PO_RamWrite8(po,0x349,0);break;
            case 1: PO_RamWrite8(po,0x3F0,0);break;
            case 2: PO_RamWrite8(po,0x30A,0);break;
            case 3: PO_RamWrite8(po,0x394,0);PO_RamWrite8(po,0x39B,0);break;
        }
    }
#if PO_NATIVE_VIDEO
    {u8 error=PO_NativeVideo_Present(r,PO_RAM_SIZE);if(error)r[0xCF]=error;}
#endif
    MacMotionClock(po);
    PO_NativeRewards_ScoreFrame(po->ram,PO_RAM_SIZE);
    PO_NativeRewards_HealthFrame(po->ram,PO_RAM_SIZE);
    PO_NativeRewards_HeartsFrame(po->ram,PO_RAM_SIZE);
    PO_NativeRewards_StarsFrame(po->ram,PO_RAM_SIZE);
    PO_Input_Poll(po->ram,PO_RAM_SIZE,po->input_now);
#else
    PO_MacActionVM_PollDirection(po->ram,PO_RAM_SIZE,po->input_now);
#endif
	DecayVisualFxTimers(po);
	NextRng(po);

	po->fight_frame++;
#if PO_ROM_MAC_MOTION
    po->ram[0x1E]=po->fight_frame;
#endif
	po->frame_60++;
	if(po->frame_60 >= 60)
	{
		po->frame_60 = 0;
	}

    if(po->round_flow.phase==PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS && po->round_flow.timer &&
       po->round<3 && (po->input_now&PO_INPUT_SELECT) && !PO_RamRead8(po,0x3D8)) {
        u8 health=po->mac_stamina+PO_CombatDataByte(po->current_match,18+(po->round-1)*8+(po->rng&7));
        PO_GameplayRam_SetMacEnergy(po->ram,PO_RAM_SIZE,health>95?95:health);
        PO_RamWrite8(po,0x3D8,1);
    }
    /* Opponent stream precedes the referee/Mac get-up handshake ($BB). */
    if(po->round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT)
        Bank0FramePathFrame(po,1);
    else if(po->round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT)
        Bank0FramePathFrame(po,0);
#if PO_ROM_MAC_MOTION
    /* Native clock/sequence stages own the bell, counts and foreground
     * handoff. The legacy round timer would stop Mac's C2 stream early. */
    round_result=PO_ROUND_FLOW_RESULT_NONE;
#else
	round_result = PO_RoundFlow_Frame(&po->round_flow, po->ram, PO_RAM_SIZE, po->input_now, po->input_pressed);
#endif
	ApplyRoundFlowResult(po, round_result);
	SyncGameplayFieldsFromRam(po);

	if(PO_RoundFlow_IsNormalLogicAllowed(&po->round_flow) != 0 && round_result!=PO_ROUND_FLOW_RESULT_MAC_GETUP)
	{
        /* The count path already advanced the opponent this update. Native
         * $B651 requests idle after that pass; dispatch it on the next update. */
        if(round_result != PO_ROUND_FLOW_RESULT_OPPONENT_GETUP){
		/* Original pattern/frame scripts own attack progression and contact branches. */
		/* Hippo's opening ends with the script, not a renewable timer. */
        if(po->opponent_body_bank==1 && PO_RamRead8(po,0x90)==0x81)
            po->bank1_contact_vm.belly_open_timer=0;
#if !PO_ROM_MAC_MOTION
        StarAwardFrame(po);
#endif
		PO_FightProfileFrame(po);
        /* $C291 observes the held direction before Mac dispatches a new punch. */
#if PO_ROM_MAC_MOTION
        PO_OpponentSelectPattern(po);
        PO_NativeOpponent_React(po->ram,PO_RAM_SIZE);
#else
            if(IsBank0ControlActive(po))
            PO_FramePathVM_FrameC291(&po->bank0_framepath_vm,po->ram,PO_RAM_SIZE);
        DefenseRequestFrame(po);
#endif
        /* $A6A8 runs the opponent stream before the bank-$0B Mac stream.
         * Script branches must observe Mac's previous update, not new input. */
		PO_OpponentFrame(po);
		Bank0FramePathFrame(po,0);
        }
        /* The completed count returns through $B651 after Mac's waiting
         * script has reached FF. Request neutral here; dispatch it next tick. */
        if(round_result==PO_ROUND_FLOW_RESULT_OPPONENT_GETUP)PO_RamWrite8(po,0x51,0x83);
        else MacFrame(po);

		CrowdFrame(po);
		FightHitRules(po);

#if !PO_ROM_MAC_MOTION
		/* $B564/$B575: $82 releases Mac alone; $83 releases both.
		 * In either case Mac must first reach his own FF ($51=$83). */
		u8 *zero=po->ram;
		if((!PO_RamRead8(po,0x343) || (PO_RamRead8(po,0x343)&0x80)) &&
           (zero[0x91]&0xFE)==0x82 && zero[0x51]==0x83)
		{
            if(zero[0x91]&1){
			    zero[0x91]=0;
			    zero[0x90]=0x81;
            }
            StartMacAction(po,PO_MAC_NEUTRAL,0);
            zero[0x51]=0x80;zero[0x50]=0x82-(zero[0xBC]!=0); /* $B65A. */
		}

#endif
		ClearContactStateIfRoundLocked(po);
	}
	else
	{
#if !PO_ROM_MAC_MOTION
        CrowdFrame(po);
#endif
		ClearContactStateIfRoundLocked(po);
		if(po->round_flow.phase == PO_ROUND_FLOW_PHASE_OPPONENT_COUNT)
		{
#if PO_ROM_MAC_MOTION
            MacMotionSequence(po);
            if(po->ram[0x51]==0x83 && !(po->ram[0x50]&0x40)){
                po->ram[0x50]=0xC1;po->ram[0x51]=0x81;
            }
#else
            /* Counting locks input, but the connected punch finishes normally. */
            if(po->mac_vm.action>=PO_MAC_LEFT_BODY && po->mac_vm.action<=PO_MAC_HITSTUN){
                if(po->mac_vm.action==PO_MAC_HITSTUN){
                    PO_RamWrite8(po,0x50,PO_RamRead8(po,0x50)&127);StarAwardFrame(po);
                }
                if(po->mac_vm.timer)--po->mac_vm.timer;
                if(!po->mac_vm.timer){
                    StartMacAction(po,PO_MAC_NEUTRAL,0);
                    PO_RamWrite8(po,0x50,0xC1);
                    PO_RamWrite8(po,0x53,po->round_flow.hold_frames);
                }
            }else if(PO_RamRead8(po,0x50)==0xC1)PO_RamWrite8(po,0x50,0x41);
#endif
			po->opponent_action = PO_OPP_KNOCKDOWN;
			po->opponent_phase = PO_OPP_PHASE_KNOCKDOWN;
		}
		else if(po->round_flow.phase == PO_ROUND_FLOW_PHASE_MAC_COUNT)
		{
            /* $B599 keeps the opponent finishing strike until FF. */
#if PO_ROM_MAC_MOTION
            MacMotionSequence(po);
#else
            PO_RamWrite8(po,0x50,PO_RamRead8(po,0x50)&127);
#endif
            if(PO_RamRead8(po,0x91)==0x83){
                PO_RamWrite8(po,0x90,0xC1);PO_RamWrite8(po,0x91,0x81);
            }
            StartMacAction(po,PO_MAC_KNOCKDOWN,1);
		}
#if PO_ROM_MAC_MOTION
        CrowdFrame(po);
#endif
	}

#if PO_ROM_MAC_MOTION
    if(po->ram[5]==2)MacMotionGetupInput(po);
    PO_NativeFight_ActiveGate(po->ram,PO_RAM_SIZE);
    if((po->round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT || po->round_flow.phase==PO_ROUND_FLOW_PHASE_OPPONENT_COUNT) && !po->ram[5]){
        po->round_flow.phase=PO_ROUND_FLOW_PHASE_FIGHT;
        po->round_flow.lock_normal_logic=0;
    }
#endif
	SyncNamedStateToRam(po);
	SyncGameplayFieldsFromRam(po);
	CaptureDebugRam(po);
	if(rs)FillRenderState(po, rs);
}




