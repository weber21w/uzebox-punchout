#include "PlayableStorage.h"
#include "PunchOutRewardVM.h"
#include "PunchOutGameplayRam.h"
#include "PunchOutRamMap.h"

static u8 RamRead8(u8 *ram, u16 ram_size, u16 addr)
{
	if(addr >= ram_size)
	{
		return 0;
	}

	return PO_PackedRead(ram, addr);
}

static void RamWrite8(u8 *ram, u16 ram_size, u16 addr, u8 value)
{
	if(addr >= ram_size)
	{
		return;
	}

	PO_PackedWrite(ram, addr, value);
}

static void CaptureCommon(PO_RewardVM *vm, u8 *ram, u16 ram_size)
{
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_hearts = PO_GameplayRam_GetMacHearts(ram, ram_size);
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_stars = PO_GameplayRam_GetMacStars(ram, ram_size);
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_landed = RamRead8(ram, ram_size, PO_RAMMAP_MAC_LANDED_PUNCHES);
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_star_threshold = RamRead8(ram, ram_size, PO_RAMMAP_STAR_PUNCH_THRESHOLD);
#endif

}

static void SetLast(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 event, u8 result)
{
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_event = event;
#endif

	vm->last_result = result;
	CaptureCommon(vm, ram, ram_size);
}

void PO_RewardVM_Init(PO_RewardVM *vm, u8 *ram, u16 ram_size)
{
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_event = PO_REWARD_EVENT_NONE;
#endif

	vm->last_result = PO_REWARD_RESULT_NONE;
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_damage = 0;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_score_code = PO_REWARD_SCORE_CODE_NONE;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags = 0;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_health = 0;
#endif

	CaptureCommon(vm, ram, ram_size);
}

u8 PO_RewardVM_OnMacPunchStart(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 punch_kind)
{
	u8 hearts;
	u8 stars;

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_damage = 0;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_score_code = PO_REWARD_SCORE_CODE_NONE;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags = 0;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_health = PO_GameplayRam_GetOpponentHealth(ram, ram_size);
#endif


	if(punch_kind == PO_REWARD_PUNCH_STAR)
	{
		stars = PO_GameplayRam_GetMacStars(ram, ram_size);
		if(stars == 0)
		{
			SetLast(vm, ram, ram_size, PO_REWARD_EVENT_STAR_PUNCH_START, PO_REWARD_RESULT_NO_STARS);
			return PO_REWARD_RESULT_NO_STARS;
		}

		RamWrite8(ram,ram_size,0x341,0xFF); /* $816B: apply next reward update. */
		stars=RamRead8(ram,ram_size,0x348);
		if(stars)RamWrite8(ram,ram_size,0x348,stars-1); /* $8176: consume response budget. */
		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags = PO_REWARD_FLAG_STAR_SPENT;
#endif

		SetLast(vm, ram, ram_size, PO_REWARD_EVENT_STAR_PUNCH_START, PO_REWARD_RESULT_OK);
		return PO_REWARD_RESULT_OK;
	}

	hearts = PO_GameplayRam_GetMacHearts(ram, ram_size);
	if(hearts == 0)
	{
		PO_GameplayRam_SetMacCanPunch(ram, ram_size, 0);
		SetLast(vm, ram, ram_size, PO_REWARD_EVENT_NORMAL_PUNCH_START, PO_REWARD_RESULT_NO_HEARTS);
		return PO_REWARD_RESULT_NO_HEARTS;
	}

	SetLast(vm, ram, ram_size, PO_REWARD_EVENT_NORMAL_PUNCH_START, PO_REWARD_RESULT_OK);
	return PO_REWARD_RESULT_OK;
}

static u8 EventForMacHitKind(u8 hit_kind)
{
	if(hit_kind == PO_REWARD_HIT_HEAD)
	{
		return PO_REWARD_EVENT_MAC_HEAD_HIT;
	}
	if(hit_kind == PO_REWARD_HIT_COUNTER)
	{
		return PO_REWARD_EVENT_MAC_COUNTER_HIT;
	}
	if(hit_kind == PO_REWARD_HIT_STAR)
	{
		return PO_REWARD_EVENT_MAC_STAR_HIT;
	}
	return PO_REWARD_EVENT_MAC_BODY_HIT;
}

static u8 ScoreCodeForMacHitKind(u8 hit_kind)
{
	if(hit_kind == PO_REWARD_HIT_COUNTER)
	{
		return PO_REWARD_SCORE_CODE_COUNTER;
	}
	if(hit_kind == PO_REWARD_HIT_STAR)
	{
		return PO_REWARD_SCORE_CODE_STAR;
	}
	return PO_REWARD_SCORE_CODE_NORMAL;
}

u8 PO_RewardVM_ApplyMacHitCustom(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 hit_kind, u8 damage, u16 score)
{
	u8 health;
	u8 award;
	u8 threshold;
	u8 result;

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_score_code = ScoreCodeForMacHitKind(hit_kind);
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags = 0;
#endif


	health = PO_GameplayRam_DamageOpponent(ram, ram_size, damage, damage != 0 ? 1 : 0);
	PO_GameplayRam_RecordOpponentHit(ram, ram_size);
	if(score != 0)
	{
		PO_GameplayRam_AddScore(ram, ram_size, score);
	}

    /* $83C4 counts successful normal hits down, not lifetime hits up.
     * Star punches advance the counter but cannot earn another star.
     * Zero wraps as on the 6502 (Hippo's repeat value disables awards). */
    threshold = RamRead8(ram, ram_size, PO_RAMMAP_STAR_PUNCH_THRESHOLD) - 1;
    award = 0;
    if(hit_kind == PO_REWARD_HIT_STAR) {
        if(!threshold) threshold=1;
    } else if(health) {
        if(!threshold) {
            threshold=RamRead8(ram,ram_size,0x5B1);
            award=threshold != 0;
        }
        if(!award && !(RamRead8(ram,ram_size,0x343)&128) && PO_GameplayRam_GetMacStars(ram,ram_size)) {
            u8 chance=RamRead8(ram,ram_size,0x5B4);
            award=chance==15 || chance>(PO_GameplayRam_Random(ram,ram_size,chance>=15)&15);
        }
    }
    RamWrite8(ram,ram_size,PO_RAMMAP_STAR_PUNCH_THRESHOLD,threshold);
    result = PO_REWARD_RESULT_OK;
    if(award) {
        RamWrite8(ram,ram_size,0x343,0x80); /* Queue original star animation. */
        
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags |= PO_REWARD_FLAG_STAR_AWARDED;
#endif

        result = PO_REWARD_RESULT_STAR_AWARDED;
    }

	if(health == 0)
	{
		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags |= PO_REWARD_FLAG_HEALTH_ZERO;
#endif

		result = PO_REWARD_RESULT_HEALTH_ZERO;
	}

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_damage = damage;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_health = health;
#endif

	SetLast(vm, ram, ram_size, EventForMacHitKind(hit_kind), result);
	return health;
}

u8 PO_RewardVM_ApplyMacHit(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 hit_kind)
{
	u8 damage;
	u16 score;

	damage = 1;
	score = 100;
	if(hit_kind == PO_REWARD_HIT_COUNTER)
	{
		damage = 2;
		score = 200;
	}
	else if(hit_kind == PO_REWARD_HIT_STAR)
	{
		damage = 8;
		score = 500;
	}

	return PO_RewardVM_ApplyMacHitCustom(vm, ram, ram_size, hit_kind, damage, score);
}

/* $843E stages decimal subtraction, including its underflow digits. The HUD
 * adapter commits ordinary targets immediately; exhaustion displays zero. */
static void LoseHearts(u8 *ram, u16 ram_size, u8 loss)
{
    if(ram_size<0x329)return;
    /* Page $300 remains contiguous at packed offset $100. Avoid four
     * independent address translations and decimal division on the AVR. */
    u8 *digits=ram;
#ifdef PO_PACKED_BYTES
    digits+=0x120;
#else
    digits+=0x320;
#endif
    u8 tens=digits[3],ones=digits[4];
    if(!(tens|ones))return;
    u8 borrow=ones<loss;
    ones-=loss;
    if(borrow){ones+=10;--tens;}
    digits[1]=tens;digits[2]=ones;
    if((tens&128) || !(tens|ones)) {
        tens=ones=0;
        u8 *zero=ram;zero[0xBC]=0;zero[0x36]=(zero[0x36]&0x80)|4;
        digits[8]=32;
        digits[9]=0;
        digits[10]=RamRead8(ram,ram_size,0x5A4);
    }
    digits[3]=tens;digits[4]=ones;
}

/* $84B9: signed recovery adjustment, capped penalty, and profile-selected
 * refill digits. Use the existing packed page rather than new state. */
static void RecoverHearts(u8 *ram,u16 ram_size,u8 adjustment)
{
#if defined(__AVR__) && defined(PO_PACKED_BYTES)
    /* Keep the packed heart page in Z. Avoid compiler-generated Y saves and
     * repeated 16-bit address formation for each mirrored HUD digit. */
    __asm__ __volatile__(
        "movw r30,%A[p]\n\t"
        "subi r30,lo8(-0x120)\n\tsbci r31,hi8(-0x120)\n\t"
        "ldd r18,Z+8\n\tadd r18,%[a]\n\t"
        "breq 1f\n\tsbrc r18,7\n\trjmp 1f\n\t"
        "ldd r19,Z+10\n\tcp r18,r19\n\tbrlo 2f\n\tmov r18,r19\n\trjmp 2f\n\t"
        "1: ldd r19,Z+9\n\tlsl r19\n\tadiw r30,13\n\t"
        "add r30,r19\n\tadc r31,__zero_reg__\n\tld r20,Z+\n\tld r19,Z\n\t"
        "movw r30,%A[p]\n\tsubi r30,lo8(-0x120)\n\tsbci r31,hi8(-0x120)\n\t"
        "std Z+1,r20\n\tstd Z+3,r20\n\tstd Z+2,r19\n\tstd Z+4,r19\n\t"
        "subi %A[p],lo8(-0xBC)\n\tsbci %B[p],hi8(-0xBC)\n\t"
        "ldi r19,1\n\tst X,r19\n\t"
        "subi %A[p],lo8(0x86)\n\tsbci %B[p],hi8(0x86)\n\t"
        "ld r19,X\n\tandi r19,128\n\tori r19,8\n\tst X,r19\n\t"
        "clr r18\n\t2: std Z+8,r18\n\t"
        : [p] "+&x"(ram) : [a] "r"(adjustment)
        : "r18","r19","r20","r30","r31","memory","cc");
#else
    u8 *digits=ram;
#ifdef PO_PACKED_BYTES
    digits+=0x120;
#else
    digits+=0x320;
#endif
    u8 meter=digits[8]+adjustment;
    if(meter && !(meter&128)) {
        if(meter>digits[10])meter=digits[10];
    } else {
        meter=0;
        u8 index=13+2*digits[9];
        digits[1]=digits[3]=digits[index];
        digits[2]=digits[4]=digits[index+1];
        u8 *zero=ram;zero[0xBC]=1;zero[0x36]=(zero[0x36]&128)|8;
    }
    digits[8]=meter;
#endif
}

u8 PO_RewardVM_ApplyOpponentHitMac(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 damage)
{
    return PO_RewardVM_ApplyOpponentHitMacCost(vm,ram,ram_size,damage,3);
}

u8 PO_RewardVM_ApplyOpponentHitMacCost(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 damage, u8 heart_cost)
{
	u8 health;

    u8 *zero=ram;
    if(heart_cost==3 && !zero[0xBC]) {
        RecoverHearts(ram,ram_size,RamRead8(ram,ram_size,0x5A3));
        RamWrite8(ram,ram_size,0x329,1);
    }
	LoseHearts(ram,ram_size,heart_cost); /* Clean hit: three; outgoing-punch trade: one. */
	RamWrite8(ram,ram_size,0x341,255); /* Contact follows this update's HUD commit. */
	health = PO_GameplayRam_DamageMac(ram, ram_size, damage);
	PO_GameplayRam_RecordMacHit(ram, ram_size);
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_damage = damage;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_score_code = PO_REWARD_SCORE_CODE_NONE;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_flags = health == 0 ? PO_REWARD_FLAG_HEALTH_ZERO : 0;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_health = health;
#endif

	SetLast(vm, ram, ram_size, PO_REWARD_EVENT_OPPONENT_HIT_MAC, health == 0 ? PO_REWARD_RESULT_HEALTH_ZERO : PO_REWARD_RESULT_OK);
	return health;
}

/* Exhaustion uses the ROM's 32-point meter and opponent recovery adjustment.
 * The HUD adapter publishes the resulting digits immediately. */
void PO_RewardVM_OnMiss(PO_RewardVM *vm, u8 *ram, u16 ram_size) {
    LoseHearts(ram,ram_size,1);
    CaptureCommon(vm,ram,ram_size);
}
void PO_RewardVM_OnDodge(PO_RewardVM *vm, u8 *ram, u16 ram_size) {
    u8 *zero=ram;
    if(!zero[0xBC]) {
        u8 adjustment=RamRead8(ram,ram_size,zero[0x76]==255?0x5A0:zero[0x50]==14?0x5A2:0x5A1);
        RecoverHearts(ram,ram_size,adjustment);
    }
    CaptureCommon(vm,ram,ram_size);
}
