#include <avr/pgmspace.h>
#include "PunchOutRefereeVM.h"
static const u8 refill[14][128] PROGMEM={
 {17,0,7,37,57,37,57,37,57,37,57,37,16,0,7,18,38,18,38,18,38,18,38,18,15,0,8,2,51,2,51,2,51,2,51,2,14,0,9,1,50,1,50,1,50,1,50,1,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,224,28,10,10,10,10,10,10,96,28,6,6,6,6,6,6,0,28,5,5,5,5,5,5,0,28,1,1,1,1,1,1,0,28,1,0,1,0,1,0,0,0,0,0,0,0,0,0,155,156,157,158,159,161,156,157},
 {14,0,7,35,55,35,55,35,55,35,55,35,13,0,8,34,53,34,53,34,53,34,53,34,12,0,8,17,51,17,51,17,51,17,51,17,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,96,22,8,9,8,9,8,9,96,2,6,5,6,5,6,5,0,0,4,1,4,2,4,3,0,0,1,0,1,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,155,156,157,158,159,161,156,157},
 {14,0,7,35,38,35,38,35,38,35,38,35,12,0,7,19,53,19,53,19,53,19,53,19,11,0,8,17,50,17,50,17,50,17,50,17,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,96,28,8,8,7,7,7,7,97,0,7,7,7,6,6,6,0,28,5,5,4,4,4,4,0,28,1,0,0,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,155,155,155,158,158,161,161,155},
 {16,0,7,37,37,37,37,37,37,58,58,58,15,0,7,19,19,19,19,19,19,55,55,55,14,0,10,68,68,68,68,68,68,20,20,20,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,224,2,11,9,11,11,10,10,224,0,10,8,10,10,9,9,96,3,7,5,7,7,6,6,96,1,6,4,6,6,5,5,96,1,5,3,5,5,2,0,96,0,0,2,4,0,3,3,155,156,158,158,159,161,156,156},
 {16,0,7,42,42,42,42,42,42,60,60,60,15,0,7,10,10,10,10,10,10,44,44,44,14,0,9,124,124,124,124,124,124,124,124,124,1,1,127,0,0,0,0,0,0,0,0,0,1,1,127,0,0,0,0,0,0,0,0,0,1,1,127,0,0,0,0,0,0,0,0,0,224,0,0,0,0,0,0,0,224,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,16,16,64,8,8,32,32,4,16,16,64,8,8,32,32,4,192,255,0,13,0,255,32,13,0,0,0,0,0,0,0,0},
 {14,0,7,8,8,8,8,8,8,10,10,10,14,2,8,7,7,7,7,7,7,9,9,9,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,224,28,11,11,11,11,10,10,224,28,10,10,10,10,9,9,97,0,10,10,9,9,9,9,97,0,8,8,8,7,7,7,97,0,6,6,6,6,5,5,97,0,2,2,2,2,1,1,155,156,157,158,158,161,156,157},
 {14,0,7,53,53,53,53,53,53,55,55,55,14,0,8,4,4,4,4,4,4,6,6,6,1,0,127,0,0,0,0,0,0,0,0,0,14,0,7,54,54,54,54,54,54,54,4,58,11,0,8,4,4,4,4,4,4,4,2,39,7,0,9,4,4,4,4,4,4,4,2,38,97,0,11,11,11,11,11,11,97,0,10,10,10,10,9,9,97,0,10,10,10,10,9,9,97,0,9,9,9,9,9,9,97,0,8,8,8,8,8,8,0,28,7,7,7,7,7,7,155,156,157,158,159,161,156,157},
 {14,0,7,53,53,53,53,53,53,53,5,57,9,0,8,52,52,52,52,52,53,53,5,56,8,0,16,50,50,50,50,50,50,50,2,53,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,97,0,8,8,7,7,7,7,96,28,7,7,7,6,6,6,0,28,5,5,4,4,4,4,0,28,1,0,0,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,155,156,157,158,159,161,156,157},
 {16,0,7,38,38,38,38,38,38,38,4,58,14,0,7,35,35,35,35,35,35,35,3,55,1,0,127,0,0,0,0,0,0,0,0,0,97,0,11,11,11,11,11,11,97,0,10,10,10,10,10,10,97,0,9,9,9,9,9,9,97,0,5,5,5,1,1,1,97,0,2,1,97,0,11,11,11,11,11,11,97,0,10,10,10,10,10,10,97,0,9,9,9,9,9,9,97,0,5,5,5,1,1,1,97,0,2,1,0,2,0,0,97,0,0,0,0,0,0,0,155,156,157,158,159,161,156,157},
 {14,0,7,54,54,54,54,54,54,54,4,58,11,0,8,4,4,4,4,4,4,4,2,39,7,0,9,4,4,4,4,4,4,4,2,38,1,0,127,0,0,0,0,0,0,0,0,0,97,0,11,11,11,11,11,11,97,0,10,10,10,10,9,9,97,0,10,10,10,10,9,9,97,0,155,155,155,155,155,155,97,0,152,152,152,152,152,152,97,0,150,148,148,150,150,150,97,0,145,145,145,145,145,145,97,0,0,145,145,145,145,145,97,0,0,0,0,0,0,0,155,156,157,158,159,161,156,157},
 {15,0,7,54,38,54,38,54,38,54,22,58,14,0,12,98,97,98,97,98,97,98,66,54,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,1,0,127,0,0,0,0,0,0,0,0,0,97,0,10,9,8,10,9,10,96,7,10,9,5,10,9,10,96,6,10,10,4,9,9,9,96,5,9,9,9,9,4,9,96,0,5,0,5,5,5,5,0,0,0,0,0,0,0,0,155,156,157,158,159,161,156,157},
 {14,0,7,56,56,56,56,56,56,56,8,60,7,0,9,56,56,56,56,56,56,8,60,60,1,0,127,0,0,0,0,0,0,0,0,0,97,0,11,11,11,11,11,11,97,0,8,8,10,10,8,8,97,0,6,5,5,5,6,6,97,0,4,4,4,4,4,4,97,0,4,4,97,0,11,11,11,11,11,11,97,0,8,8,10,10,8,8,97,0,6,5,5,5,6,6,97,0,4,4,4,4,4,4,97,0,4,4,4,4,4,4,97,0,0,0,1,1,1,1,155,156,157,158,159,161,155,156},
 {14,0,7,56,56,56,56,56,56,56,8,60,7,0,9,38,38,38,38,38,38,38,6,44,1,0,127,0,0,0,0,0,0,0,0,0,96,7,10,10,10,10,10,10,96,6,9,9,9,9,9,9,96,5,7,7,7,7,7,7,96,0,4,4,4,4,4,4,96,0,2,2,96,7,10,10,10,10,10,10,96,6,9,9,9,9,9,9,96,5,7,7,7,7,7,7,96,0,4,4,4,4,4,4,96,0,2,2,2,2,2,2,96,0,1,1,1,0,0,1,155,156,157,158,159,161,156,157},
 {14,0,7,42,42,42,42,42,42,42,8,60,8,0,8,24,24,24,24,24,24,24,5,60,7,0,12,20,20,20,20,20,20,20,2,56,1,255,127,0,0,0,0,0,0,0,0,0,1,255,127,0,0,0,0,0,0,0,0,0,1,255,127,0,0,0,0,0,0,0,0,0,96,7,11,9,11,11,10,10,96,5,10,8,10,10,9,9,96,28,7,5,7,7,6,6,96,2,6,4,6,6,5,5,0,28,5,3,5,5,4,4,96,0,4,2,4,4,1,0,155,156,157,158,159,161,156,157}
};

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
	vm->last_result = PO_REFEREE_RESULT_NONE;
	vm->last_rule = PO_REFEREE_RULE_NONE;
	vm->owner = PO_REFEREE_OWNER_NONE;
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
    PO_RefereeVM_Init(vm);vm->owner=PO_REFEREE_OWNER_OPPONENT;
#if PO_ROM_MAC_MOTION
    vm->getup_health=RamRead8(ram,size,0x39E);
    vm->count_target=vm->getup_health?RamRead8(ram,size,0xC4)-0x99:10;
    vm->last_rule=vm->getup_health?PO_REFEREE_RULE_OPP_KD_1:PO_REFEREE_RULE_OPP_COUNT_OUT;
    if(RamRead8(ram,size,0x3CA)>=3){vm->count_target=1;vm->last_rule=PO_REFEREE_RULE_OPP_TKO_3KD;}
    return;
#endif
    u8 kd=RamRead8(ram,size,0x3CA)+1;
    RamWrite8(ram,size,0x3CA,kd);
    vm->count_target=10;vm->last_rule=PO_REFEREE_RULE_OPP_COUNT_OUT;
    if(kd>=3){vm->count_target=1;vm->last_rule=PO_REFEREE_RULE_OPP_TKO_3KD;}
    else if(RamRead8(ram,size,2)!=1 && RamRead8(ram,size,0xBA)!=255){
        const u8 *row=RefillRow(ram,size,1);
        u8 threshold=pgm_read_byte(row),index=1,carry=0;
        if(!threshold){carry=RamRead8(ram,size,0x50)>=13;if(RamRead8(ram,size,0x50)!=13)index=0;}
        else if((threshold&128) && (RamRead8(ram,size,6)!=1 || RamRead8(ram,size,0x302)<2))index=0;
        else {threshold&=127;carry=threshold>=RamRead8(ram,size,0x391);if(threshold>RamRead8(ram,size,0x391))index=0;}
        if(!index){index=RefillRandom(ram,size,carry)&7;if(index>=6)index&=1;index+=2;}
        u8 value=pgm_read_byte(row+index);
        if(value){
            vm->getup_health=(value&15)*8;vm->count_target=value>>4;
            if(!vm->count_target){
                index=RefillRandom(ram,size,(value>>3)&1)>>5;
                vm->count_target=pgm_read_byte(refill[RamRead8(ram,size,1)]+120+index)-0x99;
            }
            vm->last_rule=PO_REFEREE_RULE_OPP_KD_1;
        }
    }
    SetOpponentGetupHealth(ram,size,vm->getup_health);
}
void PO_RefereeVM_StartMacKnockdown(PO_RefereeVM *vm,u8 *ram,u16 size,u8 round){
    PO_RefereeVM_Init(vm);vm->owner=PO_REFEREE_OWNER_MAC;
    vm->last_rule=PO_REFEREE_RULE_MAC_MASH_GETUP;vm->count_target=10;
#if PO_ROM_MAC_MOTION
    vm->getup_meter=RamRead8(ram,size,0x3C3);
    vm->count_target=vm->getup_needed=RamRead8(ram,size,0x3C4);
    vm->getup_health=0x43;
    return;
#endif
    const u8 *row=RefillRow(ram,size,0);
    vm->getup_needed=pgm_read_byte(row+2);
    if(RamRead8(ram,size,0x3B1)<pgm_read_byte(row+1) || RamRead8(ram,size,0x3DC+round)>=3)vm->getup_needed=255;
    /* During Mac count, reuse pose/remaining/decay/period and native count
     * fields; no additional persistent SRAM is needed. */
    vm->getup_meter=vm->getup_needed;
    vm->count_target=vm->getup_needed=pgm_read_byte(row);
    vm->getup_health=0x43;
}

u8 PO_RefereeVM_FrameOpponentCount(PO_RefereeVM *vm, u8 *ram, u16 ram_size, u8 count)
{
	(void)ram;
	(void)ram_size;

	vm->last_result = PO_REFEREE_RESULT_NONE;
	vm->owner = PO_REFEREE_OWNER_OPPONENT;

	if((vm->last_rule == PO_REFEREE_RULE_OPP_TKO_3KD || vm->last_rule == PO_REFEREE_RULE_OPP_COUNT_OUT) && count>=vm->count_target)
	{
		vm->last_result = PO_REFEREE_RESULT_OPPONENT_TKO;
		return vm->last_result;
	}

	if(count >= vm->count_target && vm->getup_health)
	{
		vm->last_result = PO_REFEREE_RESULT_OPPONENT_GETUP;
		return vm->last_result;
	}

	return PO_REFEREE_RESULT_NONE;
}

u8 PO_RefereeVM_FrameMacCount(PO_RefereeVM *vm, u8 *ram, u16 ram_size, u8 count, u8 input_pressed)
{
	(void)input_pressed;

	vm->last_result = PO_REFEREE_RESULT_NONE;
	/* StartMacKnockdown already owns this VM until the count finishes. */

	/* $B457 consumes the two-poll button latches, not the first raw edge.
     * Retain bit zero so a held button cannot count repeatedly. */
    u8 *zero=ram;
    /* $9E4C opens $CF three updates before the first number. The five
     * referee draw slots in each 35-update gesture own the shared queue. */
    u8 gesture=vm->getup_gesture_timer;
    if(!gesture)++vm->decision_score_hi;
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
        u8 value=pgm_read_byte(RefillRow(ram,ram_size,0)+2+count);
        vm->getup_health=(value&15)*8;
        SetMacGetupEnergy(ram,ram_size,vm->getup_health);
        u8 hearts=((value>>4)&3)*3;
        PO_GameplayRam_SetMacHearts(ram,ram_size,hearts?hearts:1);
		vm->last_rule = PO_REFEREE_RULE_MAC_MASH_GETUP;
		vm->last_result = PO_REFEREE_RESULT_MAC_GETUP;
		return vm->last_result;
	}

	if(count >= 10)
	{
		vm->last_rule = PO_REFEREE_RULE_MAC_COUNT_OUT;
		vm->last_result = PO_REFEREE_RESULT_MAC_KO;
		return vm->last_result;
	}

	return PO_REFEREE_RESULT_NONE;
}

u8 PO_RefereeVM_DecideFightAfterRound3(PO_RefereeVM *vm, u8 *ram, u16 ram_size)
{
    vm->owner = PO_REFEREE_OWNER_NONE;
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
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
    vm->last_result = won ? PO_REFEREE_RESULT_MAC_DECISION : PO_REFEREE_RESULT_OPP_DECISION;
    return vm->last_result;
}
