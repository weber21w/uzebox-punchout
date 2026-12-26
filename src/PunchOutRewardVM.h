#pragma once

#include <uzebox.h>

#define PO_REWARD_EVENT_NONE                 0
#define PO_REWARD_EVENT_NORMAL_PUNCH_START   1
#define PO_REWARD_EVENT_STAR_PUNCH_START     2
#define PO_REWARD_EVENT_MAC_BODY_HIT         3
#define PO_REWARD_EVENT_MAC_HEAD_HIT         4
#define PO_REWARD_EVENT_MAC_COUNTER_HIT      5
#define PO_REWARD_EVENT_MAC_STAR_HIT         6
#define PO_REWARD_EVENT_OPPONENT_HIT_MAC     7

#define PO_REWARD_RESULT_NONE                0
#define PO_REWARD_RESULT_OK                  1
#define PO_REWARD_RESULT_NO_HEARTS           2
#define PO_REWARD_RESULT_NO_STARS            3
#define PO_REWARD_RESULT_STAR_AWARDED        4
#define PO_REWARD_RESULT_HEALTH_ZERO         5

#define PO_REWARD_PUNCH_NORMAL               0
#define PO_REWARD_PUNCH_STAR                 1

#define PO_REWARD_HIT_BODY                   0
#define PO_REWARD_HIT_HEAD                   1
#define PO_REWARD_HIT_COUNTER                2
#define PO_REWARD_HIT_STAR                   3

#define PO_REWARD_SCORE_CODE_NONE            0
#define PO_REWARD_SCORE_CODE_NORMAL          1
#define PO_REWARD_SCORE_CODE_COUNTER         2
#define PO_REWARD_SCORE_CODE_STAR            3

#define PO_REWARD_FLAG_STAR_AWARDED          0x01
#define PO_REWARD_FLAG_HEART_SPENT           0x02
#define PO_REWARD_FLAG_STAR_SPENT            0x04
#define PO_REWARD_FLAG_HEALTH_ZERO           0x80

typedef struct
{
	u8 last_event;
	u8 last_result;
	u8 last_damage;
	u8 last_score_code;
	u8 last_flags;
	u8 last_hearts;
	u8 last_stars;
	u8 last_landed;
	u8 last_star_threshold;
	u8 last_health;
} PO_RewardVM;

void PO_RewardVM_Init(PO_RewardVM *vm, u8 *ram, u16 ram_size);
u8 PO_RewardVM_OnMacPunchStart(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 punch_kind);
u8 PO_RewardVM_ApplyMacHit(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 hit_kind);
u8 PO_RewardVM_ApplyMacHitCustom(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 hit_kind, u8 damage, u16 score);
u8 PO_RewardVM_ApplyOpponentHitMac(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 damage);
u8 PO_RewardVM_ApplyOpponentHitMacCost(PO_RewardVM *vm, u8 *ram, u16 ram_size, u8 damage, u8 heart_cost);

void PO_RewardVM_OnMiss(PO_RewardVM *vm,u8 *ram,u16 ram_size);
void PO_RewardVM_OnDodge(PO_RewardVM *vm,u8 *ram,u16 ram_size);
