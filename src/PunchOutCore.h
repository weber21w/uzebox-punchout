#pragma once

#include <uzebox.h>
#include "PunchOutPatternVM.h"
#include "PunchOutActionSetVM.h"
#include "PunchOutControlVM.h"
#include "PunchOutContactVM.h"
#include "PunchOutFramePathVM.h"
#include "PunchOutFrameCommandVM.h"
#include "PunchOutGameplayRam.h"
#include "PunchOutRoundFlow.h"
#include "PunchOutRewardVM.h"
#include "PunchOutMacActionVM.h"
#include "PunchOutFightContactVM.h"
#include "PunchOutBank2ContactVM.h"
#include "PunchOutBank3ContactVM.h"
#include "PunchOutBank4ContactVM.h"
#include "PunchOutBank5ContactVM.h"
#include "PunchOutBank1ContactVM.h"
#include "PunchOutRamMap.h"
#include "PunchOutMatchSelect.h"
#include "PunchOutOpponentProfile.h"
#include "PunchOutFightGraphics.h"

// Disable diagnostic snapshots for the game build; keep window state used by gameplay.
#ifndef PO_DIAGNOSTICS
#define PO_DIAGNOSTICS 1
#endif

#define PO_RAM_SIZE                 0x0800

#define PO_RAM_CURRENT_MATCH        PO_RAMMAP_CURRENT_MATCH
#define PO_RAM_OPP_BODY_BANK        PO_RAMMAP_OPPONENT_ROM_BANK
#define PO_RAM_OPP_MATCHUP          PO_RAMMAP_OPPONENT_MATCHUP_PART
#define PO_RAM_INIT_FIGHT           PO_RAMMAP_INITIALIZE_FIGHT
#define PO_RAM_OPP_KNOCKED_DOWN     PO_RAMMAP_OPPONENT_KNOCKED_DOWN
#define PO_RAM_ROUND                PO_RAMMAP_ROUND
#define PO_RAM_FIGHT_START_SEQ      PO_RAMMAP_FIGHT_START_SEQUENCE
#define PO_RAM_OPP_INIT             PO_RAMMAP_OPPONENT_FIGHT_INIT
#define PO_RAM_OPP_PATTERN_INIT     PO_RAMMAP_OPPONENT_PATTERN_INIT
#define PO_RAM_OPP_ACTION_TIMER     PO_RAMMAP_OPPONENT_ACTION_TIMER
#define PO_RAM_OPP_NEXT_ACTION      PO_RAMMAP_OPPONENT_NEXT_ACTION
#define PO_RAM_OPP_ACTION_SET       PO_RAMMAP_OPPONENT_ACTION_SET
#define PO_RAM_ACTIONSET_FLAGS      PO_RAMMAP_ACTIONSET_FLAGS
#define PO_RAM_ACTIONSET_REQUEST    PO_RAMMAP_ACTIONSET_REQUEST
#define PO_RAM_PATTERN_FRAME_CODE   PO_RAMMAP_PATTERN_FRAME_CODE
#define PO_RAM_MAC_CAN_PUNCH        PO_RAMMAP_MAC_CAN_PUNCH

#define PO_INPUT_A                  0x80
#define PO_INPUT_B                  0x40
#define PO_INPUT_SELECT             0x20
#define PO_INPUT_START              0x10
#define PO_INPUT_UP                 0x08
#define PO_INPUT_DOWN               0x04
#define PO_INPUT_LEFT               0x02
#define PO_INPUT_RIGHT              0x01

#define PO_MATCH_GLASS_JOE          0
#define PO_MATCH_VON_KAISER         1
#define PO_MATCH_PISTON_HONDA_1     2
#define PO_MATCH_DON_FLAMENCO_1     3
#define PO_MATCH_KING_HIPPO         4
#define PO_MATCH_GREAT_TIGER        5
#define PO_MATCH_BALD_BULL_1        6
#define PO_MATCH_PISTON_HONDA_2     7
#define PO_MATCH_SODA_POPINSKI      8
#define PO_MATCH_BALD_BULL_2        9
#define PO_MATCH_DON_FLAMENCO_2     10
#define PO_MATCH_MR_SANDMAN         11
#define PO_MATCH_SUPER_MACHO_MAN    12
#define PO_MATCH_MIKE_TYSON         13
#define PO_MATCH_COUNT              14

/* Native mode uses these otherwise idle legacy diagnostic fields for the
 * committed PPU state. The queue pose can already belong to the next field. */
#define PO_NATIVE_MAC_POSE(po)       ((po)->mac_vm.last_input_now)
#define PO_NATIVE_MAC_PATCH(po)      ((po)->mac_vm.last_input_pressed)
#define PO_NATIVE_MAC_SCROLL(po)     ((po)->mac_vm.last_punch_kind)
#define PO_NATIVE_MAC_GETUP(po)      ((po)->mac_vm.last_event)
#define PO_NATIVE_MAC_REFEREE(po)    ((po)->mac_vm.last_result)

#define PO_MAC_NEUTRAL              0
#define PO_MAC_DODGE_LEFT           1
#define PO_MAC_DODGE_RIGHT          2
#define PO_MAC_DUCK                 3
#define PO_MAC_BLOCK                4
#define PO_MAC_LEFT_BODY            5
#define PO_MAC_RIGHT_BODY           6
#define PO_MAC_LEFT_HEAD            7
#define PO_MAC_RIGHT_HEAD           8
#define PO_MAC_STAR_PUNCH           9
#define PO_MAC_HITSTUN              10
#define PO_MAC_KNOCKDOWN            11

#define PO_OPP_IDLE                 0
#define PO_OPP_TELL                 1
#define PO_OPP_JAB_LEFT             2
#define PO_OPP_JAB_RIGHT            3
#define PO_OPP_HOOK_LEFT            4
#define PO_OPP_HOOK_RIGHT           5
#define PO_OPP_UPPERCUT             6
#define PO_OPP_STUN                 7
#define PO_OPP_KNOCKDOWN            8
#define PO_OPP_SPECIAL              9

typedef struct
{
	u8 ram[PO_RAM_SIZE];

	u8 input_now;
	u8 input_prev;
	u8 input_pressed;
	u8 input_released;

	u16 fight_frame;
	u8 frame_60;
	u8 rng;

	u8 current_match;
	u8 canonical_match;
	u8 match_flags;
	u8 opponent_body_bank;
	u8 opponent_matchup;

	u8 round;
	u8 clock_min;
	u8 clock_sec;
	u8 clock_frame;

	u8 mac_action;
	u8 mac_action_timer;
	u8 mac_stamina;
	u8 mac_hearts;
	u8 mac_stars;
	u8 score_digits[PO_GAMEPLAY_SCORE_DIGITS];
	u8 mac_knockdowns;
	u8 mac_punch_connected;

	u8 opponent_action;
	u8 opponent_action_timer;
	u8 opponent_script_index;
	u8 opponent_event_flags;
	u8 opponent_stamina;
	u8 opponent_knockdowns;
	u8 opponent_attack_connected;
	u8 opponent_phase;
	u8 opponent_profile_id;
	u8 opponent_profile_script;
	u8 opponent_profile_flags;
	u8 opponent_profile_level;
	u8 opponent_profile_difficulty;
	u8 opponent_rom_cmd_op;
	u8 opponent_rom_cmd_a;
	u8 opponent_rom_cmd_b;
	u8 opponent_rom_cmd_c;
	u8 opponent_rom_cmd_class;
	u8 opponent_rom_cmd_family;

	PO_ActionSetVM bank0_action_vm;
	PO_PatternVM bank0_pattern_vm;
	PO_ControlVM bank0_control_vm;
	PO_ContactVM bank0_contact_vm;
	PO_FramePathVM bank0_framepath_vm;
	PO_FrameCommandVM bank0_framecmd_vm;
	PO_RoundFlow round_flow;
	PO_RewardVM reward_vm;
	PO_MacActionVM mac_vm;
	PO_FightContactVM fight_contact_vm;
	PO_Bank1ContactVM bank1_contact_vm;
	PO_Bank2ContactVM bank2_contact_vm;
	PO_Bank3ContactVM bank3_contact_vm;
	PO_Bank4ContactVM bank4_contact_vm;
	PO_Bank5ContactVM bank5_contact_vm;
	PO_FightGraphicsState fight_graphics;

#if PO_DIAGNOSTICS
	u8 dbg_reward_event;
	u8 dbg_reward_result;
	u8 dbg_reward_damage;
	u8 dbg_reward_score_code;
	u8 dbg_reward_flags;
	u8 dbg_reward_landed;
	u8 dbg_reward_threshold;
	u8 dbg_reward_health;

	u8 dbg_mac_event;
	u8 dbg_mac_result;
	u8 dbg_mac_can_punch;
	u8 dbg_mac_active_window;
	u8 dbg_mac_flags;
	u8 dbg_mac_punch_kind;

	u8 dbg_fight_contact_event;
	u8 dbg_fight_contact_result;
	u8 dbg_fight_contact_flags;
	u8 dbg_fight_contact_hit_kind;
	u8 dbg_fight_contact_control;
	u8 dbg_fight_contact_opp_flags;

	u8 dbg_round_phase;
	u8 dbg_round_result;
	u8 dbg_round_count;
	u8 dbg_round_timer;
	u8 dbg_round_winner;

	u8 dbg_referee_result;
	u8 dbg_referee_rule;
	u8 dbg_referee_owner;
	u8 dbg_referee_target;
	u8 dbg_referee_meter;
	u8 dbg_referee_needed;
	u8 dbg_referee_health;

	u8 dbg_control_reason;
	u8 dbg_control_flags36;
	u8 dbg_control_request37;
	u8 dbg_control_selected_hint;

	u8 dbg_contact_reason;
	u8 dbg_contact_result;
	u8 dbg_contact_byte;
	u8 dbg_contact_write36;
	u8 dbg_contact_0322;
	u8 dbg_contact_03c3;
	u8 dbg_contact_70;
	u8 dbg_contact_fx;
	u8 dbg_contact_fx_drop;
	u8 dbg_contact_round_lock_clear;
	u8 dbg_contact_drop_reason;
	u8 dbg_contact_drop_byte;
	u8 dbg_contact_drop_hit_kind;
	u8 dbg_contact_drop_control;

	u8 dbg_framepath_routine;
	u8 dbg_framepath_result;
	u8 dbg_framepath_04fd;
	u8 dbg_framepath_04fe;
	u8 dbg_framepath_04ff;
	u8 dbg_framepath_a0;
	u8 dbg_framepath_a1;

	u8 dbg_framecmd_result;
	u8 dbg_framecmd_command;
	u8 dbg_framecmd_handler;
	u8 dbg_framecmd_param;
	u8 dbg_framecmd_pc;
	u8 dbg_framecmd_92;
	u8 dbg_framecmd_a0;
	u8 dbg_framecmd_a1;
	u8 dbg_framecmd_b0;
	u8 dbg_framecmd_b1;
	u8 dbg_framecmd_ac;
	u8 dbg_framecmd_50;
	u8 dbg_framecmd_d2;
	u8 dbg_framecmd_05b8;
	u8 dbg_framecmd_05b9;
	u8 dbg_framecmd_05ba;
	u8 dbg_framecmd_05bb;
	u8 dbg_framecmd_05bc;

#endif
	u8 dbg_bank1_window_class;
	u8 dbg_bank1_window_source;
	u8 dbg_bank1_window_flags;
	u8 dbg_bank1_window_confidence;
	u8 dbg_bank1_window_code;
	u8 dbg_bank1_belly_timer;

#if PO_DIAGNOSTICS
	u8 dbg_bank1_contact_result;
	u8 dbg_bank1_contact_flags;
	u8 dbg_bank1_contact_damage;
	u8 dbg_bank1_contact_avoid_rule;
	u8 dbg_bank1_contact_final_avoids;

#endif
	u8 dbg_bank2_window_class;
	u8 dbg_bank2_window_source;
	u8 dbg_bank2_window_flags;
	u8 dbg_bank2_window_effects;
	u8 dbg_bank2_window_confidence;
	u8 dbg_bank2_window_code;

#if PO_DIAGNOSTICS
	u8 dbg_bank2_contact_result;
	u8 dbg_bank2_contact_flags;
	u8 dbg_bank2_contact_damage;
	u8 dbg_bank2_contact_avoid_rule;
	u8 dbg_bank2_contact_base_avoids;
	u8 dbg_bank2_contact_final_avoids;

#endif
	u8 dbg_bank3_window_class;
	u8 dbg_bank3_window_source;
	u8 dbg_bank3_window_flags;
	u8 dbg_bank3_window_effects;
	u8 dbg_bank3_window_confidence;
	u8 dbg_bank3_window_code;

#if PO_DIAGNOSTICS
	u8 dbg_bank3_contact_result;
	u8 dbg_bank3_contact_flags;
	u8 dbg_bank3_contact_damage;
	u8 dbg_bank3_contact_avoid_rule;
	u8 dbg_bank3_contact_base_avoids;
	u8 dbg_bank3_contact_final_avoids;

#endif
	u8 dbg_bank4_window_class;
	u8 dbg_bank4_window_source;
	u8 dbg_bank4_window_flags;
	u8 dbg_bank4_window_effects;
	u8 dbg_bank4_window_confidence;
	u8 dbg_bank4_window_code;

#if PO_DIAGNOSTICS
	u8 dbg_bank4_contact_result;
	u8 dbg_bank4_contact_flags;
	u8 dbg_bank4_contact_damage;
	u8 dbg_bank4_contact_avoid_rule;
	u8 dbg_bank4_contact_base_avoids;
	u8 dbg_bank4_contact_final_avoids;

#endif
	u8 dbg_bank5_window_class;
	u8 dbg_bank5_window_source;
	u8 dbg_bank5_window_flags;
	u8 dbg_bank5_window_effects;
	u8 dbg_bank5_window_confidence;
	u8 dbg_bank5_window_code;

#if PO_DIAGNOSTICS
	u8 dbg_bank5_contact_result;
	u8 dbg_bank5_contact_flags;
	u8 dbg_bank5_contact_damage;
	u8 dbg_bank5_contact_avoid_rule;
	u8 dbg_bank5_contact_base_avoids;
	u8 dbg_bank5_contact_final_avoids;

	u8 dbg_ram35;
	u8 dbg_ram36;
	u8 dbg_ram37;
	u8 dbg_ram39;
	u8 dbg_ram3a;
	u8 dbg_ram90;
	u8 dbg_ram92;
	u8 dbg_ram3d;
	u8 dbg_ram0580;
	u8 dbg_ram0581;
	u8 dbg_ram0582;
	u8 dbg_ram0583;
	u8 dbg_ram0584;
	u8 dbg_ram0585;
	u8 dbg_ram0586;
	u8 dbg_ram0587;

#endif
	u8 opponent_rom_bank;
	u8 opponent_rom_record;
	u16 opponent_rom_ptr0;
	u16 opponent_rom_ptr1;
	u16 opponent_rom_ptr2;
	u16 opponent_rom_ptr3;
	u16 opponent_rom_ptr4;

	u8 screen_flash;
	u8 camera_shake;
	u8 sound_id;
} PunchOutCore;

typedef struct
{
	u8 mac_pose;
	u8 mac_x;
	u8 mac_y;

	u8 opponent_pose;
	u8 opponent_x;
	u8 opponent_y;
	u8 fight_graphics_valid;
	u8 fight_graphics_last_result;
	u8 fight_graphics_source_frame;
	u8 fight_graphics_family;
	u8 fight_graphics_chr_low_fe_bank;
	u8 fight_graphics_a0;
	u8 fight_graphics_a1;
	u8 fight_graphics_b0;
	u8 fight_graphics_b1;
	u16 fight_graphics_pose_ptr;

	u8 round;
	u8 timer_min;
	u8 timer_sec;
	u8 timer_frame;

	u8 mac_stamina;
	u8 mac_hearts;
	u8 mac_stars;
	u8 score_digits[PO_GAMEPLAY_SCORE_DIGITS];
	u8 mac_knockdowns;
	u8 opponent_stamina;
	u8 opponent_knockdowns;

	u8 current_match;
	u8 canonical_match;
	u8 match_flags;
	u8 opponent_body_bank;
	u8 opponent_matchup;

	u8 mac_action;
	u8 mac_action_timer;
	u8 opponent_action;
	u8 opponent_action_timer;
	u8 opponent_script_index;
	u8 opponent_event_flags;
	u8 opponent_phase;
	u8 opponent_profile_id;
	u8 opponent_profile_script;
	u8 opponent_profile_flags;
	u8 opponent_profile_level;
	u8 opponent_profile_difficulty;
	u8 opponent_rom_cmd_op;
	u8 opponent_rom_cmd_a;
	u8 opponent_rom_cmd_b;
	u8 opponent_rom_cmd_c;
	u8 opponent_rom_cmd_class;
	u8 opponent_rom_cmd_family;
	u8 opponent_actionset_selected;
	u16 opponent_actionset_stream;

#if PO_DIAGNOSTICS
	u8 dbg_reward_event;
	u8 dbg_reward_result;
	u8 dbg_reward_damage;
	u8 dbg_reward_score_code;
	u8 dbg_reward_flags;
	u8 dbg_reward_landed;
	u8 dbg_reward_threshold;
	u8 dbg_reward_health;

	u8 dbg_mac_event;
	u8 dbg_mac_result;
	u8 dbg_mac_can_punch;
	u8 dbg_mac_active_window;
	u8 dbg_mac_flags;
	u8 dbg_mac_punch_kind;

	u8 dbg_fight_contact_event;
	u8 dbg_fight_contact_result;
	u8 dbg_fight_contact_flags;
	u8 dbg_fight_contact_hit_kind;
	u8 dbg_fight_contact_control;
	u8 dbg_fight_contact_opp_flags;

	u8 dbg_round_phase;
	u8 dbg_round_result;
	u8 dbg_round_count;
	u8 dbg_round_timer;
	u8 dbg_round_winner;

	u8 dbg_referee_result;
	u8 dbg_referee_rule;
	u8 dbg_referee_owner;
	u8 dbg_referee_target;
	u8 dbg_referee_meter;
	u8 dbg_referee_needed;
	u8 dbg_referee_health;

	u8 dbg_control_reason;
	u8 dbg_control_flags36;
	u8 dbg_control_request37;
	u8 dbg_control_selected_hint;

	u8 dbg_contact_reason;
	u8 dbg_contact_result;
	u8 dbg_contact_byte;
	u8 dbg_contact_write36;
	u8 dbg_contact_0322;
	u8 dbg_contact_03c3;
	u8 dbg_contact_70;
	u8 dbg_contact_fx;
	u8 dbg_contact_fx_drop;
	u8 dbg_contact_round_lock_clear;
	u8 dbg_contact_drop_reason;
	u8 dbg_contact_drop_byte;
	u8 dbg_contact_drop_hit_kind;
	u8 dbg_contact_drop_control;

	u8 dbg_framepath_routine;
	u8 dbg_framepath_result;
	u8 dbg_framepath_04fd;
	u8 dbg_framepath_04fe;
	u8 dbg_framepath_04ff;
	u8 dbg_framepath_a0;
	u8 dbg_framepath_a1;

	u8 dbg_framecmd_result;
	u8 dbg_framecmd_command;
	u8 dbg_framecmd_handler;
	u8 dbg_framecmd_param;
	u8 dbg_framecmd_pc;
	u8 dbg_framecmd_92;
	u8 dbg_framecmd_a0;
	u8 dbg_framecmd_a1;
	u8 dbg_framecmd_b0;
	u8 dbg_framecmd_b1;
	u8 dbg_framecmd_ac;
	u8 dbg_framecmd_50;
	u8 dbg_framecmd_d2;
	u8 dbg_framecmd_05b8;
	u8 dbg_framecmd_05b9;
	u8 dbg_framecmd_05ba;
	u8 dbg_framecmd_05bb;
	u8 dbg_framecmd_05bc;

	u8 dbg_bank1_window_class;
	u8 dbg_bank1_window_source;
	u8 dbg_bank1_window_flags;
	u8 dbg_bank1_window_confidence;
	u8 dbg_bank1_window_code;
	u8 dbg_bank1_belly_timer;

	u8 dbg_bank1_contact_result;
	u8 dbg_bank1_contact_flags;
	u8 dbg_bank1_contact_damage;
	u8 dbg_bank1_contact_avoid_rule;
	u8 dbg_bank1_contact_final_avoids;

	u8 dbg_bank2_window_class;
	u8 dbg_bank2_window_source;
	u8 dbg_bank2_window_flags;
	u8 dbg_bank2_window_effects;
	u8 dbg_bank2_window_confidence;
	u8 dbg_bank2_window_code;

	u8 dbg_bank2_contact_result;
	u8 dbg_bank2_contact_flags;
	u8 dbg_bank2_contact_damage;
	u8 dbg_bank2_contact_avoid_rule;
	u8 dbg_bank2_contact_base_avoids;
	u8 dbg_bank2_contact_final_avoids;

	u8 dbg_bank3_window_class;
	u8 dbg_bank3_window_source;
	u8 dbg_bank3_window_flags;
	u8 dbg_bank3_window_effects;
	u8 dbg_bank3_window_confidence;
	u8 dbg_bank3_window_code;

	u8 dbg_bank3_contact_result;
	u8 dbg_bank3_contact_flags;
	u8 dbg_bank3_contact_damage;
	u8 dbg_bank3_contact_avoid_rule;
	u8 dbg_bank3_contact_base_avoids;
	u8 dbg_bank3_contact_final_avoids;

	u8 dbg_bank4_window_class;
	u8 dbg_bank4_window_source;
	u8 dbg_bank4_window_flags;
	u8 dbg_bank4_window_effects;
	u8 dbg_bank4_window_confidence;
	u8 dbg_bank4_window_code;

	u8 dbg_bank4_contact_result;
	u8 dbg_bank4_contact_flags;
	u8 dbg_bank4_contact_damage;
	u8 dbg_bank4_contact_avoid_rule;
	u8 dbg_bank4_contact_base_avoids;
	u8 dbg_bank4_contact_final_avoids;

	u8 dbg_bank5_window_class;
	u8 dbg_bank5_window_source;
	u8 dbg_bank5_window_flags;
	u8 dbg_bank5_window_effects;
	u8 dbg_bank5_window_confidence;
	u8 dbg_bank5_window_code;

	u8 dbg_bank5_contact_result;
	u8 dbg_bank5_contact_flags;
	u8 dbg_bank5_contact_damage;
	u8 dbg_bank5_contact_avoid_rule;
	u8 dbg_bank5_contact_base_avoids;
	u8 dbg_bank5_contact_final_avoids;

	u8 dbg_ram35;
	u8 dbg_ram36;
	u8 dbg_ram37;
	u8 dbg_ram39;
	u8 dbg_ram3a;
	u8 dbg_ram90;
	u8 dbg_ram92;
	u8 dbg_ram3d;
	u8 dbg_ram0580;
	u8 dbg_ram0581;
	u8 dbg_ram0582;
	u8 dbg_ram0583;
	u8 dbg_ram0584;
	u8 dbg_ram0585;
	u8 dbg_ram0586;
	u8 dbg_ram0587;

#endif

	u8 opponent_rom_bank;
	u8 opponent_rom_record;
	u16 opponent_rom_ptr0;
	u16 opponent_rom_ptr1;
	u16 opponent_rom_ptr2;
	u16 opponent_rom_ptr3;
	u16 opponent_rom_ptr4;

	u8 screen_flash;
	u8 camera_shake;
	u8 sound_id;
} PunchOutRenderState;

void PO_Init(PunchOutCore *po);
void PO_StartMatch(PunchOutCore *po, u8 match_id);
void PO_SetInput(PunchOutCore *po, u8 nes_buttons);
/* rs may be null when the renderer consumes the core's state directly. */
void PO_Frame(PunchOutCore *po, PunchOutRenderState *rs);

u8 PO_RamRead8(PunchOutCore *po, u16 addr);
void PO_RamWrite8(PunchOutCore *po, u16 addr, u8 value);

void PO_FightProfileFrame(PunchOutCore *po);
