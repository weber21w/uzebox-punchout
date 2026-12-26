#pragma once

#include <uzebox.h>
u8 PO_GameplayRam_Random(u8 *ram,u16 size,u8 carry);
#include "PunchOutRamMap.h"

#define PO_GAMEPLAY_MAC_MAX_ENERGY          0x60
#define PO_GAMEPLAY_OPPONENT_MAX_HEALTH     0x60
#define PO_GAMEPLAY_MAX_STARS               3
#define PO_GAMEPLAY_SCORE_DIGITS            6

void PO_GameplayRam_InitFight(u8 *ram, u16 ram_size, u8 round, u8 mac_energy, u8 hearts, u8 stars, u8 opponent_health);
void PO_GameplayRam_SetClock(u8 *ram, u16 ram_size, u8 minute, u8 second, u8 frame);
void PO_GameplayRam_ReadClock(u8 *ram, u16 ram_size, u8 *minute, u8 *second, u8 *frame);
u8 PO_GameplayRam_TickClock(u8 *ram, u16 ram_size);
void PO_GameplayRam_SetMacCanPunch(u8 *ram, u16 ram_size, u8 can_punch);

u8 PO_GameplayRam_GetMacEnergy(u8 *ram, u16 ram_size);
u8 PO_GameplayRam_GetOpponentHealth(u8 *ram, u16 ram_size);
u8 PO_GameplayRam_GetMacHearts(u8 *ram, u16 ram_size);
u8 PO_GameplayRam_GetMacStars(u8 *ram, u16 ram_size);
u8 PO_GameplayRam_GetMacKnockdowns(u8 *ram, u16 ram_size);
u8 PO_GameplayRam_GetOpponentKnockdowns(u8 *ram, u16 ram_size);

void PO_GameplayRam_SetMacEnergy(u8 *ram, u16 ram_size, u8 energy);
void PO_GameplayRam_SetOpponentHealth(u8 *ram, u16 ram_size, u8 health);
void PO_GameplayRam_SetMacHearts(u8 *ram, u16 ram_size, u8 hearts);
void PO_GameplayRam_SetMacStars(u8 *ram, u16 ram_size, u8 stars);

u8 PO_GameplayRam_DamageMac(u8 *ram, u16 ram_size, u8 damage);
u8 PO_GameplayRam_DamageOpponent(u8 *ram, u16 ram_size, u8 damage, u8 landed_countable_punch);
u8 PO_GameplayRam_AddMacStar(u8 *ram, u16 ram_size);
u8 PO_GameplayRam_SpendMacStar(u8 *ram, u16 ram_size);

void PO_GameplayRam_RecordMacKnockdown(u8 *ram, u16 ram_size, u8 round);
void PO_GameplayRam_RecordOpponentKnockdown(u8 *ram, u16 ram_size, u8 getup_health);
void PO_GameplayRam_SetOpponentAfterGetup(u8 *ram, u16 ram_size);
void PO_GameplayRam_SetMacAfterGetup(u8 *ram, u16 ram_size);
void PO_GameplayRam_RecordOpponentHit(u8 *ram, u16 ram_size);
void PO_GameplayRam_RecordMacHit(u8 *ram, u16 ram_size);

void PO_GameplayRam_AddScore(u8 *ram, u16 ram_size, u16 points);
void PO_GameplayRam_ReadScoreDigits(u8 *ram, u16 ram_size, u8 *digits);
