#include "PunchOutGameplayRam.h"

static inline __attribute__((always_inline)) u8 RamRead8(u8 *ram, u16 ram_size, u16 addr)
{
	if(addr >= ram_size)
	{
		return 0;
	}

#ifdef PO_PACKED_BYTES
    addr=PO_PackedIndex(addr);
    if(addr>=PO_PACKED_BYTES)return 0;
#endif
    /* Constant gameplay addresses fold to direct loads. Keep the general
     * packed mapper for VM addresses selected at runtime elsewhere. */
    u8 *bytes=ram;
	return bytes[addr];
}

static inline __attribute__((always_inline)) void RamWrite8(u8 *ram, u16 ram_size, u16 addr, u8 value)
{
	if(addr >= ram_size)
	{
		return;
	}

#ifdef PO_PACKED_BYTES
    addr=PO_PackedIndex(addr);
    if(addr>=PO_PACKED_BYTES)return;
#endif
    u8 *bytes=ram;
	bytes[addr] = value;
}

/* Three RORs through carry ($9151/$AEF1); callers test the old byte. */
u8 PO_GameplayRam_Random(u8 *ram,u16 size,u8 carry){
    if(size<=0x18)return 0;
    u8 *state=ram+0x18; /* Zero page is identical in full and packed RAM. */
    u8 rng=*state,next=rng;
#ifdef __AVR__
    __asm__("lsr %1\n\tror %0\n\tror %0\n\tror %0" : "+r"(next), "+r"(carry) : : "cc");
#else
    next=(rng>>3)|((rng&3)<<6)|(carry<<5);
#endif
    *state=next;
    return rng;
}

static u8 Clamp99(u8 value)
{
	return value > 99 ? 99 : value;
}

static void WriteTwoDigits(u8 *ram, u16 ram_size, u16 tens_addr, u16 ones_addr, u8 value)
{
	value = Clamp99(value);
	RamWrite8(ram, ram_size, tens_addr, value / 10);
	RamWrite8(ram, ram_size, ones_addr, value % 10);
}

static u8 ReadTwoDigits(u8 *ram, u16 ram_size, u16 tens_addr, u16 ones_addr)
{
	return (RamRead8(ram, ram_size, tens_addr) * 10) + RamRead8(ram, ram_size, ones_addr);
}

static u8 SaturatingSub8(u8 value, u8 damage)
{
	return value > damage ? (u8)(value - damage) : 0;
}

void PO_GameplayRam_SetClock(u8 *ram, u16 ram_size, u8 minute, u8 second, u8 frame)
{
#if PO_ROM_MAC_MOTION
    /* Public setup API accepts remaining time; the ROM stores elapsed time. */
    if(second){minute=2-minute;second=60-second;}
    else minute=3-minute;
#endif
	RamWrite8(ram, ram_size, PO_RAMMAP_CLOCK_ACTIVE, 1);
	RamWrite8(ram, ram_size, PO_RAMMAP_CLOCK_TEMP_STOP, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_CLOCK_MINUTE, minute);
	RamWrite8(ram, ram_size, PO_RAMMAP_CLOCK_TENTHS, second / 10);
	RamWrite8(ram, ram_size, PO_RAMMAP_CLOCK_SECONDS, second % 10);
	RamWrite8(ram, ram_size, PO_RAMMAP_CLOCK_SUB_1, frame);
	RamWrite8(ram, ram_size, PO_RAMMAP_CLOCK_SUB_2, 0);
#if PO_ROM_MAC_MOTION
    RamWrite8(ram,ram_size,0x303,0x2B);
    RamWrite8(ram,ram_size,0x30B,1+minute);
    RamWrite8(ram,ram_size,0x30C,0x2C);
    RamWrite8(ram,ram_size,0x30D,1+second/10);
    RamWrite8(ram,ram_size,0x30E,1+second%10);
#else
	RamWrite8(ram, ram_size, PO_RAMMAP_NEXT_CLOCK_MINUTE, minute);
	RamWrite8(ram, ram_size, PO_RAMMAP_NEXT_CLOCK_TENTHS, second / 10);
	RamWrite8(ram, ram_size, PO_RAMMAP_NEXT_CLOCK_SECOND, second % 10);
#endif
}


void PO_GameplayRam_ReadClock(u8 *ram, u16 ram_size, u8 *minute, u8 *second, u8 *frame)
{
#if PO_ROM_MAC_MOTION
    u8 m=RamRead8(ram,ram_size,PO_RAMMAP_CLOCK_MINUTE);
    u8 s=ReadTwoDigits(ram,ram_size,PO_RAMMAP_CLOCK_TENTHS,PO_RAMMAP_CLOCK_SECONDS);
#if PO_ROM_MAC_MOTION
    m=3-m;
    if(s){--m;s=60-s;}
#endif
    if(minute)*minute=m;
    if(second)*second=s;
    if(frame)*frame=RamRead8(ram,ram_size,PO_RAMMAP_CLOCK_SUB_1);
#else
	if(minute != 0)
	{
		*minute = RamRead8(ram, ram_size, PO_RAMMAP_CLOCK_MINUTE);
	}
	if(second != 0)
	{
		*second = (u8)((RamRead8(ram, ram_size, PO_RAMMAP_CLOCK_TENTHS) * 10) +
			RamRead8(ram, ram_size, PO_RAMMAP_CLOCK_SECONDS));
	}
	if(frame != 0)
	{
		*frame = RamRead8(ram, ram_size, PO_RAMMAP_CLOCK_SUB_1);
	}
#endif
}

u8 PO_GameplayRam_TickClock(u8 *ram, u16 ram_size)
{
    u8 minute,second,frame;
    if(!RamRead8(ram,ram_size,PO_RAMMAP_CLOCK_ACTIVE) ||
       RamRead8(ram,ram_size,PO_RAMMAP_CLOCK_TEMP_STOP)) return 0;
    PO_GameplayRam_ReadClock(ram,ram_size,&minute,&second,&frame);
    if(!minute && !second) return 1;
    /* $8780: profile clock rate is a 16-bit fraction of 100*256 per second.
     * Keep the countdown adapter, but retain the original fractional phase. */
    u16 rate=0x5D8+2*RamRead8(ram,ram_size,PO_RAMMAP_ROUND);
    u16 fraction=((u16)frame<<8)|RamRead8(ram,ram_size,PO_RAMMAP_CLOCK_SUB_2);
    fraction+=((u16)RamRead8(ram,ram_size,rate)<<8)|RamRead8(ram,ram_size,rate+1);
    if(fraction>=25600u) {
        fraction-=25600u;
        if(second) --second;
        else {second=59;--minute;}
        PO_GameplayRam_SetClock(ram,ram_size,minute,second,0);
    }
    RamWrite8(ram,ram_size,PO_RAMMAP_CLOCK_SUB_1,fraction>>8);
    RamWrite8(ram,ram_size,PO_RAMMAP_CLOCK_SUB_2,fraction);
    return !minute && !second;
}


void PO_GameplayRam_SetMacCanPunch(u8 *ram, u16 ram_size, u8 can_punch)
{
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_CAN_PUNCH, can_punch != 0 ? 1 : 0);
}

void PO_GameplayRam_SetMacHearts(u8 *ram, u16 ram_size, u8 hearts)
{
	hearts = Clamp99(hearts);
	if(ram_size>=0x325) {
        u8 *digits=ram,*zero=ram;
#ifdef PO_PACKED_BYTES
        digits+=0x120;
#else
        digits+=0x320;
#endif
        u8 tens=hearts/10,ones=hearts%10;
        zero[0xBC]=hearts!=0;
        digits[1]=digits[3]=tens;
        digits[2]=digits[4]=ones;
        return;
    }
	RamWrite8(ram,ram_size,PO_RAMMAP_MAC_CAN_PUNCH,hearts!=0);
	WriteTwoDigits(ram, ram_size, PO_RAMMAP_NEXT_HEARTS_TENS, PO_RAMMAP_NEXT_HEARTS_ONES, hearts);
	WriteTwoDigits(ram, ram_size, PO_RAMMAP_HEARTS_TENS, PO_RAMMAP_HEARTS_ONES, hearts);
}

void PO_GameplayRam_SetMacStars(u8 *ram, u16 ram_size, u8 stars)
{
	if(stars > PO_GAMEPLAY_MAX_STARS)
	{
		stars = PO_GAMEPLAY_MAX_STARS;
	}
	if(ram_size>=0x34B) {
        u8 *digits=ram;
#ifdef PO_PACKED_BYTES
        digits+=0x140;
#else
        digits+=0x340;
#endif
        digits[0]=1;digits[2]=stars;digits[10]=0x40+stars;
        return;
    }

	RamWrite8(ram, ram_size, PO_RAMMAP_STAR_CAPABLE, 1);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_STARS, stars);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_STARS_PLUS_40, (u8)(0x40 + stars));
}

void PO_GameplayRam_SetMacEnergy(u8 *ram, u16 ram_size, u8 energy)
{
	if(energy > PO_GAMEPLAY_MAC_MAX_ENERGY)
	{
		energy = PO_GAMEPLAY_MAC_MAX_ENERGY;
	}

	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_HEALTH_INIT, 1);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_NEXT_ENERGY, energy);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_CURRENT_ENERGY, energy);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_ENERGY_BAR, energy);
}

void PO_GameplayRam_SetOpponentHealth(u8 *ram, u16 ram_size, u8 health)
{
	if(health > PO_GAMEPLAY_OPPONENT_MAX_HEALTH)
	{
		health = PO_GAMEPLAY_OPPONENT_MAX_HEALTH;
	}

	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_NEXT_HEALTH, health);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_CURRENT_HEALTH, health);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_HEALTH_BAR, health);
}

void PO_GameplayRam_InitFight(u8 *ram, u16 ram_size, u8 round, u8 mac_energy, u8 hearts, u8 stars, u8 opponent_health)
{
	PO_GameplayRam_SetClock(ram, ram_size, 3, 0, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_ROUND_ONE_FLAG, round == 1 ? 4 : 5);
	PO_GameplayRam_SetMacEnergy(ram, ram_size, mac_energy);
	PO_GameplayRam_SetMacHearts(ram, ram_size, hearts);
	PO_GameplayRam_SetMacStars(ram, ram_size, stars);
	PO_GameplayRam_SetOpponentHealth(ram, ram_size, opponent_health);
	PO_GameplayRam_SetMacCanPunch(ram, ram_size, 1);

	RamWrite8(ram, ram_size, PO_RAMMAP_HEART_LOSS_INIT, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_PINK_REMAINING, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_GET_STAR_TIMER, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_GET_STAR_INIT, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_STAR_PUNCH_THRESHOLD, 0x14);
	RamWrite8(ram, ram_size, PO_RAMMAP_UPPERCUT_DODGE_THRESHOLD, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_STOP_GET_STAR_ANIMATION, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_ENERGY_LOSS_INIT, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_GETUP_ENERGY, 0x30);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_HEALTH_LOSS_INIT, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_DAMAGE_COUNTER, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_GETUP_HEALTH, 0x30);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_LANDED_PUNCHES, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_KNOCKDOWNS_FIGHT, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_KNOCKDOWNS_FIGHT, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_WHO_HIT_LAST, PO_HIT_LAST_NONE);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_KNOCKDOWNS_ROUND1, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_KNOCKDOWNS_ROUND2, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_KNOCKDOWNS_ROUND3, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_CHANGE_ALLOWED, 1);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_INIT, 1);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_SPRITE_CHANGE_INIT, 1);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_HUNDRED_THOUSANDS, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_TEN_THOUSANDS, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_THOUSANDS, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_HUNDREDS, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_TENS, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_ONES, 0);
}

u8 PO_GameplayRam_GetMacEnergy(u8 *ram, u16 ram_size)
{
	return RamRead8(ram, ram_size, PO_RAMMAP_MAC_CURRENT_ENERGY);
}

u8 PO_GameplayRam_GetOpponentHealth(u8 *ram, u16 ram_size)
{
	return RamRead8(ram, ram_size, PO_RAMMAP_OPPONENT_CURRENT_HEALTH);
}

u8 PO_GameplayRam_GetMacHearts(u8 *ram, u16 ram_size)
{
	return ReadTwoDigits(ram, ram_size, PO_RAMMAP_HEARTS_TENS, PO_RAMMAP_HEARTS_ONES);
}

u8 PO_GameplayRam_GetMacStars(u8 *ram, u16 ram_size)
{
	return RamRead8(ram, ram_size, PO_RAMMAP_MAC_STARS);
}

u8 PO_GameplayRam_GetMacKnockdowns(u8 *ram, u16 ram_size)
{
	return RamRead8(ram, ram_size, PO_RAMMAP_MAC_KNOCKDOWNS_FIGHT);
}

u8 PO_GameplayRam_GetOpponentKnockdowns(u8 *ram, u16 ram_size)
{
	return RamRead8(ram, ram_size, PO_RAMMAP_OPPONENT_KNOCKDOWNS_FIGHT);
}

u8 PO_GameplayRam_DamageMac(u8 *ram, u16 ram_size, u8 damage)
{
	u8 current;
	u8 next;

	current = PO_GameplayRam_GetMacEnergy(ram, ram_size);
	next = SaturatingSub8(current, damage);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_NEXT_ENERGY, next);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_CURRENT_ENERGY, next);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_ENERGY_BAR, next);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_ENERGY_LOSS_INIT, 0x80);
	return next;
}

u8 PO_GameplayRam_DamageOpponent(u8 *ram, u16 ram_size, u8 damage, u8 landed_countable_punch)
{
	u8 current;
	u8 next;
	u8 counter;

	current = PO_GameplayRam_GetOpponentHealth(ram, ram_size);
	next = SaturatingSub8(current, damage);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_NEXT_HEALTH, next);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_CURRENT_HEALTH, next);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_HEALTH_BAR, next);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_HEALTH_LOSS_INIT, 0x80);

	counter = RamRead8(ram, ram_size, PO_RAMMAP_OPPONENT_DAMAGE_COUNTER);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_DAMAGE_COUNTER, (u8)(counter + damage));

	if(landed_countable_punch != 0 && next != 0)
	{
		RamWrite8(ram, ram_size, PO_RAMMAP_MAC_LANDED_PUNCHES, (u8)(RamRead8(ram, ram_size, PO_RAMMAP_MAC_LANDED_PUNCHES) + 1));
	}

	return next;
}

u8 PO_GameplayRam_AddMacStar(u8 *ram, u16 ram_size)
{
	u8 stars;

	stars = PO_GameplayRam_GetMacStars(ram, ram_size);
	if(stars < PO_GAMEPLAY_MAX_STARS)
	{
		stars++;
	}
	PO_GameplayRam_SetMacStars(ram, ram_size, stars);
	RamWrite8(ram, ram_size, PO_RAMMAP_GET_STAR_TIMER, 0x14);
	RamWrite8(ram, ram_size, PO_RAMMAP_GET_STAR_INIT, 1);
	return stars;
}

u8 PO_GameplayRam_SpendMacStar(u8 *ram, u16 ram_size)
{
	u8 stars;

	stars = PO_GameplayRam_GetMacStars(ram, ram_size);
	if(stars != 0)
	{
		stars--;
	}
	PO_GameplayRam_SetMacStars(ram, ram_size, stars);
	return stars;
}

void PO_GameplayRam_RecordMacKnockdown(u8 *ram, u16 ram_size, u8 round)
{
	u8 total;
	u16 round_addr;

	total = (u8)(RamRead8(ram, ram_size, PO_RAMMAP_MAC_KNOCKDOWNS_FIGHT) + 1);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_KNOCKDOWNS_FIGHT, total);

	round_addr = PO_RAMMAP_MAC_KNOCKDOWNS_ROUND1;
	if(round == 2)
	{
		round_addr = PO_RAMMAP_MAC_KNOCKDOWNS_ROUND2;
	}
	else if(round >= 3)
	{
		round_addr = PO_RAMMAP_MAC_KNOCKDOWNS_ROUND3;
	}

	RamWrite8(ram, ram_size, round_addr, (u8)(RamRead8(ram, ram_size, round_addr) + 1));
	RamWrite8(ram, ram_size, PO_RAMMAP_WHO_HIT_LAST, PO_HIT_LAST_MAC);
}

void PO_GameplayRam_RecordOpponentKnockdown(u8 *ram, u16 ram_size, u8 getup_health)
{
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_KNOCKDOWNS_FIGHT, (u8)(RamRead8(ram, ram_size, PO_RAMMAP_OPPONENT_KNOCKDOWNS_FIGHT) + 1));
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_GETUP_HEALTH, getup_health);
	RamWrite8(ram, ram_size, PO_RAMMAP_WHO_HIT_LAST, PO_HIT_LAST_OPPONENT);
}


void PO_GameplayRam_SetOpponentAfterGetup(u8 *ram, u16 ram_size)
{
	u8 health;

	health = RamRead8(ram, ram_size, PO_RAMMAP_OPPONENT_GETUP_HEALTH);
	if(health == 0)
	{
		health = 0x30;
	}
	PO_GameplayRam_SetOpponentHealth(ram, ram_size, health);
	RamWrite8(ram, ram_size, PO_RAMMAP_OPPONENT_HEALTH_LOSS_INIT, 0);
}

void PO_GameplayRam_SetMacAfterGetup(u8 *ram, u16 ram_size)
{
	u8 energy;

	energy = RamRead8(ram, ram_size, PO_RAMMAP_MAC_GETUP_ENERGY);
	if(energy == 0)
	{
		energy = 0x30;
	}
	PO_GameplayRam_SetMacEnergy(ram, ram_size, energy);
	RamWrite8(ram, ram_size, PO_RAMMAP_MAC_ENERGY_LOSS_INIT, 0);
}

void PO_GameplayRam_RecordOpponentHit(u8 *ram, u16 ram_size)
{
	RamWrite8(ram, ram_size, PO_RAMMAP_WHO_HIT_LAST, PO_HIT_LAST_OPPONENT);
}

void PO_GameplayRam_RecordMacHit(u8 *ram, u16 ram_size)
{
	RamWrite8(ram, ram_size, PO_RAMMAP_WHO_HIT_LAST, PO_HIT_LAST_MAC);
}

void PO_GameplayRam_AddScore(u8 *ram, u16 ram_size, u16 points)
{
	u8 digits[PO_GAMEPLAY_SCORE_DIGITS];
	u8 inc_digits[PO_GAMEPLAY_SCORE_DIGITS];
	u8 i;
	u8 carry;
	u8 add_digit;
	u16 score_tens;

	if(RamRead8(ram, ram_size, PO_RAMMAP_SCORE_CHANGE_ALLOWED) == 0)
	{
		return;
	}

	PO_GameplayRam_ReadScoreDigits(ram, ram_size, digits);
	for(i = 0; i < PO_GAMEPLAY_SCORE_DIGITS; i++)
	{
		inc_digits[i] = 0;
	}

	score_tens = points / 10;
	for(i = 0; i < 5; i++)
	{
		inc_digits[4 - i] = score_tens % 10;
		score_tens /= 10;
	}

	carry = 0;
	for(i = 0; i < 5; i++)
	{
		add_digit = (u8)(inc_digits[4 - i] + carry + digits[4 - i]);
		if(add_digit >= 10)
		{
			add_digit -= 10;
			carry = 1;
		}
		else
		{
			carry = 0;
		}
		digits[4 - i] = add_digit;
	}

	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_HUNDRED_THOUSANDS, digits[0]);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_TEN_THOUSANDS, digits[1]);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_THOUSANDS, digits[2]);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_HUNDREDS, digits[3]);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_TENS, digits[4]);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_ONES, 0);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_SPRITE_CHANGE_INIT, 1);

	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_INC_HUNDRED_THOUSANDS, inc_digits[0]);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_INC_TEN_THOUSANDS, inc_digits[1]);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_INC_THOUSANDS, inc_digits[2]);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_INC_HUNDREDS, inc_digits[3]);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_INC_TENS, inc_digits[4]);
	RamWrite8(ram, ram_size, PO_RAMMAP_SCORE_INC_ONES, 0);
}

void PO_GameplayRam_ReadScoreDigits(u8 *ram, u16 ram_size, u8 *digits)
{
	digits[0] = RamRead8(ram, ram_size, PO_RAMMAP_SCORE_HUNDRED_THOUSANDS);
	digits[1] = RamRead8(ram, ram_size, PO_RAMMAP_SCORE_TEN_THOUSANDS);
	digits[2] = RamRead8(ram, ram_size, PO_RAMMAP_SCORE_THOUSANDS);
	digits[3] = RamRead8(ram, ram_size, PO_RAMMAP_SCORE_HUNDREDS);
	digits[4] = RamRead8(ram, ram_size, PO_RAMMAP_SCORE_TENS);
	digits[5] = RamRead8(ram, ram_size, PO_RAMMAP_SCORE_ONES);
}
