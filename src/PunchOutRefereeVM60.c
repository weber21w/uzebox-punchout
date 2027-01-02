#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutRefereeVM.h"
#define refill (*(const u8 (*)[14][128])0x6aac)

#include "PunchOutGameplayRam.h"
#include "PunchOutRamMap.h"
#include "PunchOutGetupInput.h"

/* Referee addresses are constants. Resolve their packed offsets here so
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

#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
static u16 ReadScoreTens(u8 *ram, u16 ram_size)
{
	u16 v;

	v = RamRead8(ram, ram_size, PO_RAMMAP_SCORE_HUNDRED_THOUSANDS);
	v = (u16)(v * 10 + RamRead8(ram, ram_size, PO_RAMMAP_SCORE_TEN_THOUSANDS));
	v = (u16)(v * 10 + RamRead8(ram, ram_size, PO_RAMMAP_SCORE_THOUSANDS));
	v = (u16)(v * 10 + RamRead8(ram, ram_size, PO_RAMMAP_SCORE_HUNDREDS));
	v = (u16)(v * 10 + RamRead8(ram, ram_size, PO_RAMMAP_SCORE_TENS));
	return v;
}
#endif

static void SetOpponentGetupHealth(u8 *ram, u16 ram_size, u8 health)
{
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_GETUP_HEALTH, health);
}

static void SetMacGetupEnergy(u8 *ram, u16 ram_size, u8 energy)
{
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_GETUP_ENERGY, energy);
}

void PO_RefereeVM_Init(PO_RefereeVM *vm)
{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_result = PO_REFEREE_RESULT_NONE;
	vm->owner = PO_REFEREE_OWNER_NONE;
#endif
	vm->last_rule = PO_REFEREE_RULE_NONE;
	vm->count_target = 0;
	vm->getup_health = 0;
	vm->getup_meter = 0;
	vm->getup_needed = 0;
	vm->decision_score_hi = 0;
	vm->decision_score_lo = 0;
}

/* Refill rows advance across the whole fight; TKO counts reset each round.
 * ROM $B31E/$B439: threshold/star exceptions, RNG alternatives and HP*8. */
static const u8 *RefillRow(u8 *ram,u16 size,u8 opponent){
    u8 kd=RamRead8(ram,size,opponent?0x3D1:0x3D0);
    if(kd) --kd;
    if(kd>5)kd=5;
    return refill[RamRead8(ram,size,1)]+(opponent?72+kd*8:kd*12);
}
static u8 RefillRandom(u8 *ram,u16 size,u8 carry){
    return PO_GameplayRam_Random(ram,size,carry);
}
void PO_RefereeVM_StartOpponentKnockdown(PO_RefereeVM *vm,u8 *ram,u16 size){
    PO_RefereeVM_Init(vm);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
    vm->owner=PO_REFEREE_OWNER_OPPONENT;
#endif
    /* NES $8481/$B385: clear prior special-knockdown flag, then set $03CB
     * to 1 (instant star-KO / no star dodge), 7 (forced star guard), or 9
     * (Bald Bull 2 normal-punch KO immunity) from the refill high nibble. */
    RamWrite8(ram,size,0x3CB,0);
    u8 kd=RamRead8(ram,size,0x3CA)+1;
    RamWrite8(ram,size,0x3CA,kd);
    vm->count_target=10;vm->last_rule=PO_REFEREE_RULE_OPP_COUNT_OUT;
    if(kd>=3){vm->count_target=1;vm->last_rule=PO_REFEREE_RULE_OPP_TKO_3KD;}
    else if(RamRead8(ram,size,2)!=1 && RamRead8(ram,size,0xBA)!=255){
        const u8 *row=RefillRow(ram,size,1);
        u8 threshold=PO_TableByte(row),index=1,carry=0;
        if(!threshold){carry=RamRead8(ram,size,0x50)>=13;if(RamRead8(ram,size,0x50)!=13)index=0;}
        else if((threshold&128) && (RamRead8(ram,size,6)!=1 || RamRead8(ram,size,0x302)<2))index=0;
        else {threshold&=127;carry=threshold>=RamRead8(ram,size,0x391);if(threshold>RamRead8(ram,size,0x391))index=0;}
        if(!index){index=RefillRandom(ram,size,carry)&7;if(index>=6)index&=1;index+=2;}
        u8 value=PO_TableByte(row+index);
        if(value){
            u8 target=value>>4;
            vm->getup_health=(value&15)*8;
            if(target==1 || target==7 || target==9)RamWrite8(ram,size,0x3CB,target);
            if(!target){
                index=RefillRandom(ram,size,(value>>3)&1)>>5;
                target=PO_TableByte(refill[RamRead8(ram,size,1)]+120+index)-0x99;
            }
            vm->count_target=target;
            vm->last_rule=PO_REFEREE_RULE_OPP_KD_1;
        }
    }
    SetOpponentGetupHealth(ram,size,vm->getup_health);
}
void PO_RefereeVM_StartMacKnockdown(PO_RefereeVM *vm,u8 *ram,u16 size,u8 round){
    PO_RefereeVM_Init(vm);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
    vm->owner=PO_REFEREE_OWNER_MAC;
#endif
    vm->last_rule=PO_REFEREE_RULE_MAC_MASH_GETUP;vm->count_target=10;
    const u8 *row=RefillRow(ram,size,0);
    vm->getup_needed=PO_TableByte(row+2);
    if(RamRead8(ram,size,0x3B1)<PO_TableByte(row+1) || RamRead8(ram,size,0x3DC+round)>=3)vm->getup_needed=255;
    /* During Mac count, reuse pose/remaining/decay/period and native count
     * fields; no additional persistent SRAM is needed. */
    vm->getup_meter=vm->getup_needed;
    vm->count_target=vm->getup_needed=PO_TableByte(row);
    vm->getup_health=0x43;
}

u8 PO_RefereeVM_FrameOpponentCount(PO_RefereeVM *vm, u8 *ram, u16 ram_size, u8 count)
{
	(void)ram;
	(void)ram_size;
	u8 res = PO_REFEREE_RESULT_NONE;

	if((vm->last_rule == PO_REFEREE_RULE_OPP_TKO_3KD || vm->last_rule == PO_REFEREE_RULE_OPP_COUNT_OUT) && count>=vm->count_target)
		res = PO_REFEREE_RESULT_OPPONENT_TKO;
	else if(count >= vm->count_target && vm->getup_health)
		res = PO_REFEREE_RESULT_OPPONENT_GETUP;

#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->owner = PO_REFEREE_OWNER_OPPONENT;
	vm->last_result = res;
#endif
	return res;
}

u8 PO_RefereeVM_FrameMacCount(PO_RefereeVM *vm, u8 *ram, u16 ram_size, u8 count, u8 input_pressed)
{
	(void)input_pressed;

#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_result = PO_REFEREE_RESULT_NONE;
#endif
	/* StartMacKnockdown already owns this VM until the count finishes. */

	/* $B457 consumes the two-poll button latches, not the first raw edge.
     * Retain bit zero so a held button cannot count repeatedly. */
    u8 *zero=ram;
    /* $9E4C opens $CF three updates before the first number. The five
     * referee draw slots in each 35-update gesture own the shared queue. */
    u8 gesture=vm->getup_gesture_timer;
    if(!gesture && vm->decision_score_hi<10)++vm->decision_score_hi;
    count=vm->decision_score_hi;
    u8 gate=zero[0xCF],busy=zero[0x60];
    zero[0xCF]=count || gesture<=3;
    zero[0x60]=count && (gesture==0 || gesture==34 || (gesture>=20 && gesture<=22));
    PO_GetupInput state={vm->getup_meter,vm->getup_needed,vm->getup_health};
    u8 event=PO_GetupInput_Frame(&state,zero,vm->count_target);
    zero[0xCF]=gate;zero[0x60]=busy;
    vm->getup_meter=state.remaining;vm->getup_needed=state.decay;vm->getup_health=state.pose;
	if(event&PO_GETUP_INPUT_REFILL)
	{
        u8 value=PO_TableByte(RefillRow(ram,ram_size,0)+2+count);
        vm->getup_health=(value&15)*8;
        SetMacGetupEnergy(ram,ram_size,vm->getup_health);
        u8 hearts=((value>>4)&3)*3;
        PO_GameplayRam_SetMacHearts(ram,ram_size,hearts?hearts:1);
        /* NES $B521: bit 7 sets Mac 1-hit fragile flag ($03C5); bit 6 grants $03CB=1. */
        RamWrite8(ram,ram_size,0x3C5,value>>7);
        if(value&64)RamWrite8(ram,ram_size,0x3CB,1);
		vm->last_rule = PO_REFEREE_RULE_MAC_MASH_GETUP;
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_REFEREE_RESULT_MAC_GETUP;
#endif
		return PO_REFEREE_RESULT_MAC_GETUP;
	}

	if(count >= 10)
	{
		vm->last_rule = PO_REFEREE_RULE_MAC_COUNT_OUT;
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_REFEREE_RESULT_MAC_KO;
#endif
		return PO_REFEREE_RESULT_MAC_KO;
	}

	return PO_REFEREE_RESULT_NONE;
}

u8 PO_RefereeVM_DecideFightAfterRound3(PO_RefereeVM *vm, u8 *ram, u16 ram_size)
{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
    vm->owner = PO_REFEREE_OWNER_NONE;
    u16 score_tens = ReadScoreTens(ram, ram_size);
    vm->decision_score_hi = (u8)(score_tens >> 8);
    vm->decision_score_lo = (u8)score_tens;
#endif

    /* ROM $AAC1 compares the four highest decimal score digits against the
     * threshold in the active fight profile. Equality wins the decision. */
    u8 won = 0;
    if (ram_size >= 0x5CC)
    {
        won = 1;
        for (u8 digit = 0; digit < 4; ++digit)
        {
            u8 score = RamRead8(ram, ram_size, PO_RAMMAP_SCORE_HUNDRED_THOUSANDS + digit);
            u8 threshold = RamRead8(ram, ram_size, 0x5C8 + digit);
            if (score != threshold)
            {
                won = score > threshold;
                break;
            }
        }
    }

    vm->last_rule = won ? PO_REFEREE_RULE_DECISION_SCORE : PO_REFEREE_RULE_DECISION_DEFAULT;
    u8 res = won ? PO_REFEREE_RESULT_MAC_DECISION : PO_REFEREE_RESULT_OPP_DECISION;
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
    vm->last_result = res;
#endif
    return res;
}
