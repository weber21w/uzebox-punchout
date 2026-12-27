#include "PlayableStorage.h"
#include "PunchOutRoundFlow.h"
#include "PunchOutGameplayRam.h"
#include "PunchOutRamMap.h"
#include "PunchOutRefereeVM.h"

/* Round-flow addresses are constants. Resolve their packed offsets here so
 * each access needs only a load/store instead of the general RAM mapper. */
static inline __attribute__((always_inline)) u8 RamRead8(u8 *ram,u16 ram_size,u16 addr)
{
    if(addr>=ram_size)return 0;
#ifdef PO_PACKED_BYTES
    addr=PO_PackedIndex(addr);
    if(addr>=PO_PACKED_BYTES)return 0;
#endif
    u8 *bytes=ram;
    return bytes[addr];
}

static inline __attribute__((always_inline)) void RamWrite8(u8 *ram,u16 ram_size,u16 addr,u8 value)
{
    if(addr>=ram_size)return;
#ifdef PO_PACKED_BYTES
    addr=PO_PackedIndex(addr);
    if(addr>=PO_PACKED_BYTES)return;
#endif
    u8 *bytes=ram;
    bytes[addr]=value;
}

static void SetClockActive(u8 *ram, u16 ram_size, u8 active)
{
	RamWrite8(ram, ram_size, PO_RAMMAP_CLOCK_ACTIVE, active != 0 ? 1 : 0);
}

void PO_RoundFlow_Init(PO_RoundFlow *rf, u8 *ram, u16 ram_size, u8 round)
{
    /* StartRound initializes the shared round fields below. */
    rf->winner=PO_ROUND_FLOW_WIN_NONE;
	PO_RefereeVM_Init(&rf->referee_vm);
	PO_RoundFlow_StartRound(rf, ram, ram_size, round);
}

void PO_RoundFlow_StartRound(PO_RoundFlow *rf, u8 *ram, u16 ram_size, u8 round)
{
	rf->phase = PO_ROUND_FLOW_PHASE_FIGHT;
	rf->last_result = PO_ROUND_FLOW_RESULT_NONE;
	rf->winner = PO_ROUND_FLOW_WIN_NONE;
	rf->round = round;
	RamWrite8(ram,ram_size,0x3CA,0);
	rf->count = 0;
	rf->timer = 0;
	rf->hold_frames = 0;
	rf->lock_normal_logic = 0;

	RamWrite8(ram, ram_size, PO_RAMMAP_ROUND, round);
	RamWrite8(ram, ram_size, PO_RAMMAP_ROUND_ONE_FLAG, round == 1 ? 4 : 5);
	RamWrite8(ram, ram_size, PO_RAMMAP_INITIALIZE_FIGHT, 0xFF);
	RamWrite8(ram, ram_size, PO_RAMMAP_FIGHT_START_SEQUENCE, 1);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_KNOCKED_DOWN, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_CLOCK_TEMP_STOP, 0);
	/* NES $B5AD..$B605: enforce per-opponent/per-round HeartTable minimum
	 * (Rounds 1, 2 & 3), clear exhaustion, and load the four HeartRecover digits. */
	{
#ifdef PO_PACKED_BYTES
		const u8 *ht=ram+(0x5A3-0x2D0)+(u8)(round*3);
		u8 *hr=ram+(0x32D-0x200);
#else
		const u8 *ht=ram+0x5A3+(u8)(round*3);
		u8 *hr=ram+0x32D;
#endif
		u8 bcd=ht[0],min_hearts=(u8)((bcd>>4)*10+(bcd&15));
		if(PO_GameplayRam_GetMacHearts(ram,ram_size)<min_hearts)
			PO_GameplayRam_SetMacHearts(ram,ram_size,min_hearts);
		PO_GameplayRam_SetMacCanPunch(ram,ram_size,1);
		u8 r0=ht[1],r1=ht[2];
		hr[0]=r0>>4;hr[1]=r0&15;hr[2]=r1>>4;hr[3]=r1&15;
	}
	PO_GameplayRam_SetClock(ram, ram_size, 3, 0, 0);
	SetClockActive(ram, ram_size, 1);
}

void PO_RoundFlow_StartOpponentKnockdown(PO_RoundFlow *rf, u8 *ram, u16 ram_size)
{
	rf->phase = PO_ROUND_FLOW_PHASE_OPPONENT_COUNT;
	rf->last_result = PO_ROUND_FLOW_RESULT_NONE;
	rf->count = 0;
	rf->timer = 232;
	rf->hold_frames = 0;
	rf->lock_normal_logic = 1;
	PO_RefereeVM_StartOpponentKnockdown(&rf->referee_vm, ram, ram_size);
    /* $9DB2 waits for the fall stream ($BB=1), then runs the count gesture. */
    if(rf->referee_vm.getup_health)rf->timer=145;
	/* $05 is the animation handshake, not the cumulative knockdown count. */
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_KNOCKED_DOWN, 1);
	SetClockActive(ram, ram_size, 0);
}

void PO_RoundFlow_StartMacKnockdown(PO_RoundFlow *rf, u8 *ram, u16 ram_size)
{
	rf->phase = PO_ROUND_FLOW_PHASE_MAC_COUNT;
	rf->last_result = PO_ROUND_FLOW_RESULT_NONE;
	rf->count = 0;
	/* Retain the existing refill/count policy; track the original gesture
     * separately so a completed get-up waits for the correct handoff. */
	rf->timer = 232;
	rf->hold_frames = 0;
	rf->lock_normal_logic = 1;
	PO_RefereeVM_StartMacKnockdown(&rf->referee_vm, ram, ram_size, rf->round);
    rf->referee_vm.getup_gesture_timer=255;
    /* $83EB/$8421 keep the running clock enabled but hold its counter. */
    RamWrite8(ram,ram_size,0x301,RamRead8(ram,ram_size,0x301)|1);
    RamWrite8(ram,ram_size,5,2);
    RamWrite8(ram,ram_size,0xBB,128);
    RamWrite8(ram,ram_size,0xBC,1);
}

static u8 AdvanceCount(PO_RoundFlow *rf)
{
	if(rf->timer != 0)
	{
		rf->timer--;
		return 0;
	}
	rf->timer = PO_ROUND_FLOW_COUNT_FRAMES;
	if(rf->count < 10)
	{
		rf->count++;
	}
	return 1;
}

/* Both recovery paths share the same bookkeeping. Keep one copy in flash. */
static __attribute__((noinline)) u8 FinishGetup(PO_RoundFlow *rf, u8 *ram, u16 ram_size, u8 result)
{
    rf->hold_frames=0;
    SetClockActive(ram,ram_size,1);
    rf->phase=PO_ROUND_FLOW_PHASE_FIGHT;
    rf->count=rf->timer=rf->lock_normal_logic=0;
    return rf->last_result=result;
}

/* Both falls join the original $9D16 center/walk-in sequence. */
static u8 HandleGetup(PO_RoundFlow *rf,u8 *ram,u16 ram_size,u8 mac)
{
    u8 *zero=ram; /* Zero page is unchanged in the packed RAM layout. */
    if(rf->hold_frames==252){
        if(rf->timer){if(!--rf->timer)zero[0x51]=0x83;}
        else if(zero[0x91]==0x83)goto done;
    }else if(rf->hold_frames==253){
        if(mac){
            if(--rf->timer==53 && rf->referee_vm.decision_score_hi)zero[0xF0]=16;
            if(!rf->timer){rf->hold_frames=254;rf->timer=28;}
        }else if(zero[0xBB]==0){
            rf->hold_frames=254;rf->timer=28;
        }
    }else if(rf->hold_frames==254){
        if(--rf->timer==27)zero[0xF0]=13;
        if(rf->timer==19){
            if(mac)PO_GameplayRam_SetMacAfterGetup(ram,ram_size);
            else PO_GameplayRam_SetOpponentAfterGetup(ram,ram_size);
        }
        if(!rf->timer){
            zero[0xBB]=1;rf->hold_frames=255;rf->timer=46;
            if(mac)zero[0x52]=255; /* $9F82 waits for opponent F8. */
        }
    }else{
        if(mac && zero[0x52]!=1)return PO_ROUND_FLOW_RESULT_NONE;
        if(rf->timer && --rf->timer<2){
            if(rf->timer)zero[5]=0;
            else if(mac){
                RamWrite8(ram,ram_size,0x301,0);rf->hold_frames=252;rf->timer=2;
            }else SetClockActive(ram,ram_size,1);
        }
        if(!mac && zero[0x91]==0x83)goto done;
    }
    return PO_ROUND_FLOW_RESULT_NONE;
done:
    zero[5]=0;
    return FinishGetup(rf,ram,ram_size,mac?PO_ROUND_FLOW_RESULT_MAC_GETUP:PO_ROUND_FLOW_RESULT_OPPONENT_GETUP);
}

static u8 HandleOpponentCount(PO_RoundFlow *rf, u8 *ram, u16 ram_size)
{
	u8 referee_result;
    /* Count-out stream: ten 39-update counts, then finish the last gesture. */
    if(rf->referee_vm.last_rule==PO_REFEREE_RULE_OPP_COUNT_OUT && rf->count==10){
        if(rf->timer){--rf->timer;return PO_ROUND_FLOW_RESULT_NONE;}
        goto celebrate;
    }
    if(rf->hold_frames<252)++rf->hold_frames;
    /* The original referee settles for 55 extra updates before count one. */
    if(rf->hold_frames==193 && rf->referee_vm.last_rule==PO_REFEREE_RULE_OPP_COUNT_OUT)
        rf->timer+=55;
    if(!rf->count && rf->referee_vm.getup_health && RamRead8(ram,ram_size,0xBB)!=1)
        return PO_ROUND_FLOW_RESULT_NONE;
	if(AdvanceCount(rf) == 0)
	{
        if(rf->referee_vm.getup_health && rf->timer==15)ram[0xF0]=16;
		return PO_ROUND_FLOW_RESULT_NONE;
	}

    /* Subsequent native opponent count gestures are 39 updates apart. */
    rf->timer=38;
    if(rf->referee_vm.last_rule==PO_REFEREE_RULE_OPP_COUNT_OUT){
        RamWrite8(ram,ram_size,0xF0,16);
        if(rf->count==10){rf->timer=25;return PO_ROUND_FLOW_RESULT_NONE;}
    }
	referee_result = PO_RefereeVM_FrameOpponentCount(&rf->referee_vm, ram, ram_size, rf->count);
	if(referee_result == PO_REFEREE_RESULT_OPPONENT_TKO)
	{
    celebrate:
		rf->phase = PO_ROUND_FLOW_PHASE_VICTORY;
        rf->winner = PO_ROUND_FLOW_WIN_MAC;
        rf->hold_frames=rf->timer=0;
        return PO_ROUND_FLOW_RESULT_NONE;
	}

	if(referee_result == PO_REFEREE_RESULT_OPPONENT_GETUP)
	{
        RamWrite8(ram,ram_size,0xBB,3);rf->hold_frames=253;
        return PO_ROUND_FLOW_RESULT_NONE;
	}

	return PO_ROUND_FLOW_RESULT_NONE;
}

static u8 HandleMacCount(PO_RoundFlow *rf, u8 *ram, u16 ram_size, u8 input_pressed)
{
	u8 referee_result;

	/* $83EB's heart/star reset becomes visible on the following update.
     * Zero hearts during a count must not leave Mac exhausted after rising. */
    if(!rf->hold_frames){
        PO_GameplayRam_SetMacHearts(ram,ram_size,0);
        PO_GameplayRam_SetMacStars(ram,ram_size,0);
        RamWrite8(ram,ram_size,0xBC,1);
    }
	if(rf->hold_frames < 44){
        if(++rf->hold_frames==11)ram[0xF0]=2;
    }
	referee_result = PO_RefereeVM_FrameMacCount(&rf->referee_vm, ram, ram_size, rf->count, input_pressed);
	if(referee_result == PO_REFEREE_RESULT_MAC_GETUP)
	{
		/* Finish the active 35-update count gesture, then $9F95 (34 updates). */
        rf->hold_frames=253;rf->timer=rf->referee_vm.getup_gesture_timer+34;
		return PO_ROUND_FLOW_RESULT_NONE;
	}

    /* $9E4C waits for $BB=0, then count gestures recur every 35 updates.
     * This timer also selects the native refill count and referee queue slots. */
    u8 *gesture=&rf->referee_vm.getup_gesture_timer;
    if(*gesture==255){
        /* Both $9C fall streams first test $BB at fall age 78. The referee
         * then reaches count one 116 updates later ($9E4C/$9F9C). */
        if(rf->timer<=155 && !RamRead8(ram,ram_size,0xBB))*gesture=115;
    }
    else if(*gesture){
        if(--*gesture==19 && rf->referee_vm.decision_score_hi)ram[0xF0]=16;
    }
    else *gesture=34;

	if(AdvanceCount(rf) == 0)
	{
        if(rf->timer==156)ram[0xF0]=1;
		return PO_ROUND_FLOW_RESULT_NONE;
	}

	rf->timer = 34;
	if(rf->count>=10)
	{
		if(rf->referee_vm.decision_score_hi<10)ram[0xF0]=16;
		rf->phase = PO_ROUND_FLOW_PHASE_VICTORY;
		rf->winner = PO_ROUND_FLOW_WIN_OPPONENT;
		rf->hold_frames = rf->timer = 0;
		return PO_ROUND_FLOW_RESULT_NONE;
	}

	return PO_ROUND_FLOW_RESULT_NONE;
}

static u8 StartBetweenRounds(PO_RoundFlow *rf, u8 *ram, u16 ram_size)
{
	rf->phase = PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS;
	rf->timer = PO_ROUND_FLOW_BETWEEN_ROUND_FRAMES;
	rf->count = 0;
	rf->lock_normal_logic = 1;
	RamWrite8(ram, ram_size, PO_RAMMAP_INITIALIZE_FIGHT, 1);
	RamWrite8(ram, ram_size, PO_RAMMAP_FIGHT_START_SEQUENCE, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_CHANGE_ALLOWED, 0);
	SetClockActive(ram, ram_size, 0);
	rf->last_result = PO_ROUND_FLOW_RESULT_CLOCK_EXPIRED;
	return rf->last_result;
}

static u8 HandleBetweenRounds(PO_RoundFlow *rf, u8 *ram, u16 ram_size)
{
	if(rf->timer != 0)
	{
		/* Original Mac $C2: bell at +14, followed by its 64 fields. */
        if(--rf->timer==64)RamWrite8(ram,ram_size,0xF0,12);
		return PO_ROUND_FLOW_RESULT_NONE;
	}

	if(rf->round >= PO_ROUND_FLOW_MAX_ROUNDS)
	{
		u8 referee_result;

		referee_result = PO_RefereeVM_DecideFightAfterRound3(&rf->referee_vm, ram, ram_size);
		rf->phase = PO_ROUND_FLOW_PHASE_FIGHT_OVER;
		if(referee_result == PO_REFEREE_RESULT_MAC_DECISION)
		{
			rf->winner = PO_ROUND_FLOW_WIN_MAC;
			rf->last_result = PO_ROUND_FLOW_RESULT_MAC_DECISION;
		}
		else
		{
			rf->winner = PO_ROUND_FLOW_WIN_OPPONENT;
			rf->last_result = PO_ROUND_FLOW_RESULT_OPP_DECISION;
		}
		return rf->last_result;
	}

	rf->round++;
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_CHANGE_ALLOWED, 1);
	PO_RoundFlow_StartRound(rf, ram, ram_size, rf->round);
	rf->last_result = PO_ROUND_FLOW_RESULT_NEXT_ROUND;
	return rf->last_result;
}

void PO_RoundFlow_FrameClockHeld(PO_RoundFlow *rf, u8 *ram, u16 ram_size)
{
	rf->last_result = PO_ROUND_FLOW_RESULT_NONE;
	if(rf->phase == PO_ROUND_FLOW_PHASE_FIGHT)
	{
		RamWrite8(ram, ram_size, PO_RAMMAP_CLOCK_TEMP_STOP, 1);
	}
}

u8 PO_RoundFlow_Frame(PO_RoundFlow *rf, u8 *ram, u16 ram_size, u8 input_now, u8 input_pressed)
{
	(void)input_now;
	rf->last_result = PO_ROUND_FLOW_RESULT_NONE;

    /* Clock flags also allow ticking during the opponent's return walk. */
    if(PO_GameplayRam_TickClock(ram, ram_size) != 0)
        return StartBetweenRounds(rf, ram, ram_size);
    if(rf->phase == PO_ROUND_FLOW_PHASE_FIGHT)return PO_ROUND_FLOW_RESULT_NONE;

    if(rf->phase==PO_ROUND_FLOW_PHASE_VICTORY){
        if(!++rf->hold_frames)++rf->timer;
        u16 age=((u16)rf->timer<<8)|rf->hold_frames;
        u8 opp_win=rf->winner==PO_ROUND_FLOW_WIN_OPPONENT;
        u8 counted_out=rf->count==10;
        if(age==(opp_win?45:counted_out?70:45))RamWrite8(ram,ram_size,0xF0,counted_out?14:15);
        if(opp_win && age==46)RamWrite8(ram,ram_size,0xBB,255);
        if(age==(opp_win?71:counted_out?134:109))RamWrite8(ram,ram_size,0xF0,21);
        if(age>=(opp_win?373:counted_out?477:506)){
            rf->phase=PO_ROUND_FLOW_PHASE_FIGHT_OVER;
            return rf->last_result=opp_win?PO_ROUND_FLOW_RESULT_MAC_KO:PO_ROUND_FLOW_RESULT_OPPONENT_TKO;
        }
        return PO_ROUND_FLOW_RESULT_NONE;
    }
	if(rf->phase == PO_ROUND_FLOW_PHASE_OPPONENT_COUNT || rf->phase == PO_ROUND_FLOW_PHASE_MAC_COUNT)
	{
		u8 mac = rf->phase == PO_ROUND_FLOW_PHASE_MAC_COUNT;
		if(rf->hold_frames >= (u8)(253 - mac))return HandleGetup(rf, ram, ram_size, mac);
		return mac ? HandleMacCount(rf, ram, ram_size, input_pressed) : HandleOpponentCount(rf, ram, ram_size);
	}

	if(rf->phase == PO_ROUND_FLOW_PHASE_BETWEEN_ROUNDS)
	{
		return HandleBetweenRounds(rf, ram, ram_size);
	}

	return PO_ROUND_FLOW_RESULT_NONE;
}

u8 PO_RoundFlow_IsFightActive(PO_RoundFlow *rf)
{
	return rf->phase == PO_ROUND_FLOW_PHASE_FIGHT ? 1 : 0;
}

u8 PO_RoundFlow_IsNormalLogicAllowed(PO_RoundFlow *rf)
{
	return rf->lock_normal_logic == 0 ? 1 : 0;
}
