#pragma once

#include <uzebox.h>

#define PO_FIGHT_GFX_RESULT_UNPROVEN  0
#define PO_FIGHT_GFX_RESULT_NO_WRITE  1
#define PO_FIGHT_GFX_RESULT_UPDATED   2
#define PO_FIGHT_GFX_RESULT_UNRESOLVED_SELECTOR 3

#define PO_FIGHT_GFX_FAMILY_FULL      0
#define PO_FIGHT_GFX_FAMILY_RELATIVE  1
#define PO_FIGHT_GFX_FAMILY_OVERLAY   2

#define PO_FIGHT_GFX_CHR_LOW_FE_KEEP  0xFF
#define PO_FIGHT_GFX_CHR_LOW_FE_RESET 0x05

typedef struct
{
	u8 family;
	u8 chr_low_fe_bank_action;
	u8 a0;
	u8 a1;
	u8 b0;
	u8 b1;
	u16 pose_ptr;
} PO_FightGraphicsBinding;

typedef struct
{
	u8 valid;
	u8 last_result;
	u8 source_frame_code;
	u8 family;
	u8 chr_low_fe_bank;
	u8 a0;
	u8 a1;
	u8 b0;
	u8 b1;
	u16 pose_ptr;
} PO_FightGraphicsState;

void PO_FightGraphics_Reset(PO_FightGraphicsState *state);
u8 PO_FightGraphics_LookupFirstDispatch(u8 body_bank, u8 matchup, u8 frame_code,
	PO_FightGraphicsBinding *binding);
u8 PO_FightGraphics_LookupState(u8 body_bank, u8 matchup,
	u8 a0, u8 a1, u8 b0, u8 b1, PO_FightGraphicsBinding *binding);
u8 PO_FightGraphics_ApplyFirstDispatch(PO_FightGraphicsState *state,
	u8 body_bank, u8 matchup, u8 frame_code);
u8 PO_FightGraphics_ApplyState(PO_FightGraphicsState *state,
	u8 body_bank, u8 matchup, u8 source_frame_code,
	u8 a0, u8 a1, u8 b0, u8 b1);
