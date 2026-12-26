#include "PlayableStorage.h"
#include <string.h>
#include <avr/pgmspace.h>
#include "PunchOutFightGraphics.h"

typedef struct
{
	u8 body_bank;
	u8 matchup;
	u8 frame_code;
	u8 a0;
	u8 a1;
	u8 b0;
	u8 b1;
} PO_FightGraphicsEntry;

typedef struct
{
	u16 family_start[3];
	u8 family_count[3];
} PO_FightGraphicsSelectorMap;

typedef struct
{
	u8 body_bank;
	u8 matchup;
	u8 selector_map_id;
	u8 proven_mask[9];
} PO_FightGraphicsProfile;

#define PO_FIGHT_GFX_ENTRY_COUNT 90
#define PO_FIGHT_GFX_SELECTOR_MAP_COUNT 11
#define PO_FIGHT_GFX_SELECTOR_SLOT_COUNT 563
#define PO_FIGHT_GFX_VALID_SELECTOR_COUNT 556
#define PO_FIGHT_GFX_PROFILE_COUNT 15

#define g_fight_graphics_entries (*(const PO_FightGraphicsEntry (*)[PO_FIGHT_GFX_ENTRY_COUNT])0x5b56)

#define g_fight_graphics_pose_ptrs (*(const u16 (*)[PO_FIGHT_GFX_SELECTOR_SLOT_COUNT])0x56f0)

#define g_fight_graphics_chr_low_fe_actions (*(const u8 (*)[PO_FIGHT_GFX_SELECTOR_SLOT_COUNT])0x54bd)

#define g_fight_graphics_selector_maps (*(const PO_FightGraphicsSelectorMap (*)[PO_FIGHT_GFX_SELECTOR_MAP_COUNT])0x545a)

#define g_fight_graphics_profiles (*(const PO_FightGraphicsProfile (*)[PO_FIGHT_GFX_PROFILE_COUNT])0x53a6)

static u8 LookupSelector(u8 body_bank, u8 matchup, u8 a1,
	PO_FightGraphicsBinding *binding)
{
	u8 i;
	u8 map_id;
	u8 family;
	u8 selector_index;
	u8 selector_count;
	u16 selector_start;
	u16 pose_ptr;

	if((a1 & 1) != 0)
	{
		return 0;
	}
	for(i = 0; i < PO_FIGHT_GFX_PROFILE_COUNT; i++)
	{
		if(PO_TableByte(&g_fight_graphics_profiles[i].body_bank) == body_bank &&
			PO_TableByte(&g_fight_graphics_profiles[i].matchup) == matchup)
		{
			break;
		}
	}
	if(i == PO_FIGHT_GFX_PROFILE_COUNT)
	{
		return 0;
	}
	map_id = PO_TableByte(&g_fight_graphics_profiles[i].selector_map_id);
	if(a1 < 0x80)
	{
		family = PO_FIGHT_GFX_FAMILY_FULL;
		selector_index = a1 >> 1;
	}
	else if(a1 < 0xC0)
	{
		family = PO_FIGHT_GFX_FAMILY_RELATIVE;
		selector_index = (a1 - 0x80) >> 1;
	}
	else
	{
		family = PO_FIGHT_GFX_FAMILY_OVERLAY;
		selector_index = (a1 - 0xC0) >> 1;
	}
	selector_count = PO_TableByte(
		&g_fight_graphics_selector_maps[map_id].family_count[family]);
	if(selector_index >= selector_count)
	{
		return 0;
	}
	selector_start = PO_TableWord(
		&g_fight_graphics_selector_maps[map_id].family_start[family]);
	pose_ptr = PO_TableWord(
		&g_fight_graphics_pose_ptrs[selector_start + selector_index]);
	if(pose_ptr == 0xFFFF)
	{
		return 0;
	}
	binding->family = family;
	binding->chr_low_fe_bank_action = PO_TableByte(
		&g_fight_graphics_chr_low_fe_actions[selector_start + selector_index]);
	binding->pose_ptr = pose_ptr;
	return 1;
}

static u8 IsProvenFrame(u8 body_bank, u8 matchup, u8 frame_code)
{
	u8 i;

	if(frame_code >= 72)
	{
		return 0;
	}
	for(i = 0; i < PO_FIGHT_GFX_PROFILE_COUNT; i++)
	{
		if(PO_TableByte(&g_fight_graphics_profiles[i].body_bank) == body_bank &&
			PO_TableByte(&g_fight_graphics_profiles[i].matchup) == matchup)
		{
			u8 value;
			value = PO_TableByte(&g_fight_graphics_profiles[i].proven_mask[frame_code >> 3]);
			return (value & (u8)(1U << (frame_code & 7))) != 0 ? 1 : 0;
		}
	}
	return 0;
}

void PO_FightGraphics_Reset(PO_FightGraphicsState *state)
{
	memset(state, 0, sizeof(PO_FightGraphicsState));
	state->chr_low_fe_bank = PO_FIGHT_GFX_CHR_LOW_FE_RESET;
}

u8 PO_FightGraphics_LookupState(u8 body_bank, u8 matchup,
	u8 a0, u8 a1, u8 b0, u8 b1, PO_FightGraphicsBinding *binding)
{
	memset(binding, 0, sizeof(PO_FightGraphicsBinding));
	if(a0 == 0)
	{
		return PO_FIGHT_GFX_RESULT_NO_WRITE;
	}
	if(LookupSelector(body_bank, matchup, a1, binding) == 0)
	{
		return PO_FIGHT_GFX_RESULT_UNRESOLVED_SELECTOR;
	}
	binding->a0 = a0;
	if((a0 & 0x80) == 0)
	{
		binding->chr_low_fe_bank_action = PO_FIGHT_GFX_CHR_LOW_FE_KEEP;
	}
	binding->a1 = a1;
	binding->b0 = b0;
	binding->b1 = b1;
	return PO_FIGHT_GFX_RESULT_UPDATED;
}

u8 PO_FightGraphics_LookupFirstDispatch(u8 body_bank, u8 matchup, u8 frame_code,
	PO_FightGraphicsBinding *binding)
{
	u8 i;

	for(i = 0; i < PO_FIGHT_GFX_ENTRY_COUNT; i++)
	{
		if(PO_TableByte(&g_fight_graphics_entries[i].body_bank) == body_bank &&
			PO_TableByte(&g_fight_graphics_entries[i].matchup) == matchup &&
			PO_TableByte(&g_fight_graphics_entries[i].frame_code) == frame_code)
		{
			u8 a0;
			u8 a1;
			u8 b0;
			u8 b1;
			a0 = PO_TableByte(&g_fight_graphics_entries[i].a0);
			a1 = PO_TableByte(&g_fight_graphics_entries[i].a1);
			b0 = PO_TableByte(&g_fight_graphics_entries[i].b0);
			b1 = PO_TableByte(&g_fight_graphics_entries[i].b1);
			return PO_FightGraphics_LookupState(body_bank, matchup,
				a0, a1, b0, b1, binding);
		}
	}
	memset(binding, 0, sizeof(PO_FightGraphicsBinding));
	return IsProvenFrame(body_bank, matchup, frame_code) != 0 ?
		PO_FIGHT_GFX_RESULT_NO_WRITE : PO_FIGHT_GFX_RESULT_UNPROVEN;
}

static void ApplyBinding(PO_FightGraphicsState *state, u8 source_frame_code,
	const PO_FightGraphicsBinding *binding)
{
	state->valid = 1;
	state->source_frame_code = source_frame_code;
	state->family = binding->family;
	if(binding->chr_low_fe_bank_action != PO_FIGHT_GFX_CHR_LOW_FE_KEEP)
	{
		state->chr_low_fe_bank = binding->chr_low_fe_bank_action;
	}
	state->a0 = binding->a0;
	state->a1 = binding->a1;
	state->b0 = binding->b0;
	state->b1 = binding->b1;
	state->pose_ptr = binding->pose_ptr;
}

u8 PO_FightGraphics_ApplyFirstDispatch(PO_FightGraphicsState *state,
	u8 body_bank, u8 matchup, u8 frame_code)
{
	PO_FightGraphicsBinding binding;
	u8 result;

	result = PO_FightGraphics_LookupFirstDispatch(body_bank, matchup, frame_code, &binding);
	state->last_result = result;
	if(result == PO_FIGHT_GFX_RESULT_UPDATED)
	{
		ApplyBinding(state, frame_code, &binding);
	}
	return result;
}

u8 PO_FightGraphics_ApplyState(PO_FightGraphicsState *state,
	u8 body_bank, u8 matchup, u8 source_frame_code,
	u8 a0, u8 a1, u8 b0, u8 b1)
{
#ifdef PO_ATLAS_RENDERER
    /* The cartridge atlas already resolves selectors to rendered images.
     * ROM CHR pointers are host-side extraction metadata, not runtime assets. */
    (void)body_bank; (void)matchup;
    if(!a0) return state->last_result=PO_FIGHT_GFX_RESULT_NO_WRITE;
    state->valid=1; state->source_frame_code=source_frame_code;
    state->a0=a0; state->a1=a1; state->b0=b0; state->b1=b1;
    return state->last_result=PO_FIGHT_GFX_RESULT_UPDATED;
#else
    PO_FightGraphicsBinding binding;
    u8 result;

    result = PO_FightGraphics_LookupState(body_bank, matchup,
		a0, a1, b0, b1, &binding);
	state->last_result = result;
	if(result == PO_FIGHT_GFX_RESULT_UPDATED)
	{
		ApplyBinding(state, source_frame_code, &binding);
	}
	return result;
#endif
}
