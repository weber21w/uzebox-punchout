#include <avr/pgmspace.h>
#include "PunchOutRenderStub.h"

static char g_num_buf[4];
static char g_hex_buf[3];
static char g_hex_word_buf[5];
static char g_score_buf[7];

static char HexDigit(u8 v)
{
	v &= 0x0F;
	if(v < 10)
	{
		return '0' + v;
	}
	return 'A' + (v - 10);
}

static char *HexByte(u8 v)
{
	g_hex_buf[0] = HexDigit(v >> 4);
	g_hex_buf[1] = HexDigit(v);
	g_hex_buf[2] = 0;
	return g_hex_buf;
}

static char *HexWord(u16 v)
{
	g_hex_word_buf[0] = HexDigit((u8)(v >> 12));
	g_hex_word_buf[1] = HexDigit((u8)(v >> 8));
	g_hex_word_buf[2] = HexDigit((u8)(v >> 4));
	g_hex_word_buf[3] = HexDigit((u8)v);
	g_hex_word_buf[4] = 0;
	return g_hex_word_buf;
}

static char *DecByte(u8 v)
{
	g_num_buf[0] = '0' + (v / 100);
	g_num_buf[1] = '0' + ((v / 10) % 10);
	g_num_buf[2] = '0' + (v % 10);
	g_num_buf[3] = 0;
	return g_num_buf;
}


static char *ScoreDigits(u8 *digits)
{
	u8 i;

	for(i = 0; i < 6; i++)
	{
		g_score_buf[i] = '0' + (digits[i] % 10);
	}
	g_score_buf[6] = 0;
	return g_score_buf;
}

static void PrintByteAt(u8 x, u8 y, u8 v)
{
	Print(x, y, DecByte(v));
}

static void PrintHexAt(u8 x, u8 y, u8 v)
{
	Print(x, y, HexByte(v));
}

static void PrintHexWordAt(u8 x, u8 y, u16 v)
{
	Print(x, y, HexWord(v));
}

void PO_RenderStub_Init(void)
{
	ClearVram();
	Print(0, 0, PSTR("PUNCHOUTUZE DEV V102"));
	Print(24, 0, PSTR("GFX:"));
	Print(0, 1, PSTR("HIT E R F K C O"));
	Print(22, 1, PSTR("PROF I S F L D"));
	Print(0, 2, PSTR("MATCH:"));
	Print(0, 3, PSTR("BODY :"));
	Print(0, 4, PSTR("VAR  :"));
	Print(0, 5, PSTR("REC  :"));
	Print(0, 6, PSTR("CAN/F:"));
	Print(0, 7, PSTR("TIME :"));
	Print(0, 8, PSTR("ROUND:"));
	Print(0, 9, PSTR("REW E R D"));
	Print(0,10, PSTR("MAC A/T:"));
	Print(0,11, PSTR("MAC STA:"));
	Print(0,12, PSTR("HEARTS :"));
	Print(0,13, PSTR("STARS  :"));
	Print(0,14, PSTR("SCORE  :"));
	Print(0,15, PSTR("OPP ACT:"));
	Print(0,16, PSTR("OPP TIM:"));
	Print(0,17, PSTR("OPP IDX:"));
	Print(0,18, PSTR("OPP FLG:"));
	Print(0,19, PSTR("OPP STA:"));
	Print(0,20, PSTR("OPP PHS:"));
	Print(0,21, PSTR("MAC KD :"));
	Print(0,22, PSTR("OPP KD :"));
	Print(18, 2, PSTR("ROM PTRS"));
	Print(28, 2, PSTR("A0/A1"));
	Print(18, 3, PSTR("P0:"));
	Print(18, 4, PSTR("P1:"));
	Print(18, 5, PSTR("P2:"));
	Print(18, 6, PSTR("P3:"));
	Print(18, 7, PSTR("P4:"));
	Print(18, 8, PSTR("RF P R C T W"));
	Print(18, 9, PSTR("REF R L O T"));
	Print(18,10, PSTR("REF M N H"));
	Print(18,11, PSTR("CLS/FAM W1 W2 W3 W4 W5"));
	Print(18,12, PSTR("ASET:"));
	Print(18,13, PSTR("STR:"));
	Print(18,14, PSTR("C550 R C H X PC"));
	Print(18,15, PSTR("CTL R F Q S"));
	Print(18,16, PSTR("35 36 37 39"));
	Print(18,17, PSTR("3A 90 92 3D"));
	Print(18,18, PSTR("580581582583"));
	Print(18,19, PSTR("584585586587"));
	Print(18,20, PSTR("B457 R T B 36 W"));
	Print(18,21, PSTR("322 C3 70 FX D RL"));
	Print(18,22, PSTR("FP R T FD FE FF"));
	Print(0,23, PSTR("MVM E R C W F K  B5C R F D A V"));
}

void PO_RenderStub_Draw(PunchOutRenderState *rs)
{
	if(rs->fight_graphics_valid != 0)
	{
		PrintHexAt(28, 0, rs->fight_graphics_source_frame);
		PrintHexAt(31, 0, rs->fight_graphics_family);
		PrintHexWordAt(34, 0, rs->fight_graphics_pose_ptr);
	}
	else
	{
		Print(28, 0, PSTR("-- -- ----"));
	}
	PrintHexAt(38, 0, rs->fight_graphics_chr_low_fe_bank);
	PrintHexAt(29, 3, rs->fight_graphics_a0);
	PrintHexAt(32, 3, rs->fight_graphics_a1);
	PrintHexAt(35, 3, rs->fight_graphics_last_result);

	PrintHexAt(4, 1, rs->dbg_fight_contact_event);
	PrintHexAt(7, 1, rs->dbg_fight_contact_result);
	PrintHexAt(10, 1, rs->dbg_fight_contact_flags);
	PrintHexAt(13, 1, rs->dbg_fight_contact_hit_kind);
	PrintHexAt(16, 1, rs->dbg_fight_contact_control);
	PrintHexAt(19, 1, rs->dbg_fight_contact_opp_flags);
	PrintHexAt(22, 1, rs->opponent_profile_id);
	PrintHexAt(25, 1, rs->opponent_profile_script);
	PrintHexAt(28, 1, rs->opponent_profile_flags);
	PrintHexAt(31, 1, rs->opponent_profile_level);
	PrintHexAt(34, 1, rs->opponent_profile_difficulty);

	PrintByteAt(8, 2, rs->current_match);
	PrintHexAt(8, 3, rs->opponent_body_bank);
	PrintHexAt(8, 4, rs->opponent_matchup);
	PrintHexAt(8, 5, rs->opponent_rom_record);
	PrintHexAt(8, 6, rs->canonical_match);
	PrintHexAt(11, 6, rs->match_flags);

	PrintByteAt(8, 7, rs->timer_min);
	Print(11, 7, PSTR(":"));
	PrintByteAt(12, 7, rs->timer_sec);
	PrintByteAt(8, 8, rs->round);
	PrintHexAt(10, 9, rs->dbg_reward_event);
	PrintHexAt(13, 9, rs->dbg_reward_result);
	PrintHexAt(16, 9, rs->dbg_reward_damage);

	PrintByteAt(9,10, rs->mac_action);
	PrintByteAt(13,10, rs->mac_action_timer);
	PrintByteAt(9,11, rs->mac_stamina);
	PrintByteAt(9,12, rs->mac_hearts);
	PrintByteAt(9,13, rs->mac_stars);
	Print(9,14, ScoreDigits(rs->score_digits));

	PrintByteAt(9,15, rs->opponent_action);
	PrintByteAt(9,16, rs->opponent_action_timer);
	PrintByteAt(9,17, rs->opponent_script_index);
	PrintHexAt(9,18, rs->opponent_event_flags);
	PrintByteAt(9,19, rs->opponent_stamina);
	PrintByteAt(9,20, rs->opponent_phase);
	PrintByteAt(9,21, rs->mac_knockdowns);
	PrintByteAt(9,22, rs->opponent_knockdowns);

	PrintHexWordAt(21, 3, rs->opponent_rom_ptr0);
	PrintHexWordAt(21, 4, rs->opponent_rom_ptr1);
	PrintHexWordAt(21, 5, rs->opponent_rom_ptr2);
	PrintHexWordAt(21, 6, rs->opponent_rom_ptr3);
	PrintHexWordAt(21, 7, rs->opponent_rom_ptr4);

	PrintHexAt(18, 8, rs->dbg_round_phase);
	PrintHexAt(21, 8, rs->dbg_round_result);
	PrintHexAt(24, 8, rs->dbg_round_count);
	PrintHexAt(27, 8, rs->dbg_round_timer);
	PrintHexAt(30, 8, rs->dbg_round_winner);

	PrintHexAt(22, 9, rs->dbg_referee_result);
	PrintHexAt(25, 9, rs->dbg_referee_rule);
	PrintHexAt(28, 9, rs->dbg_referee_owner);
	PrintHexAt(31, 9, rs->dbg_referee_target);
	PrintHexAt(22,10, rs->dbg_referee_meter);
	PrintHexAt(25,10, rs->dbg_referee_needed);
	PrintHexAt(28,10, rs->dbg_referee_health);
	PrintByteAt(26,11, rs->opponent_rom_cmd_class);
	PrintByteAt(31,11, rs->opponent_rom_cmd_family);
	PrintHexAt(34,11, rs->dbg_bank1_window_class);
	PrintHexAt(36,11, rs->dbg_bank2_window_class);
	PrintHexAt(38,11, rs->dbg_bank3_window_class);
	PrintHexAt(40,11, rs->dbg_bank4_window_class);
	PrintHexAt(42,11, rs->dbg_bank5_window_class);
	PrintHexAt(18,12, rs->dbg_bank1_contact_result);
	PrintHexAt(21,12, rs->dbg_bank1_contact_flags);
	PrintHexAt(24,12, rs->dbg_bank1_contact_damage);
	PrintHexAt(23,12, rs->opponent_actionset_selected);
	PrintHexWordAt(22,13, rs->opponent_actionset_stream);

	PrintHexAt(18,14, rs->dbg_framecmd_result);
	PrintHexAt(21,14, rs->dbg_framecmd_command);
	PrintHexAt(24,14, rs->dbg_framecmd_handler);
	PrintHexAt(27,14, rs->dbg_framecmd_param);
	PrintHexAt(30,14, rs->dbg_framecmd_pc);

	PrintHexAt(18,15, rs->dbg_control_reason);
	PrintHexAt(21,15, rs->dbg_control_flags36);
	PrintHexAt(24,15, rs->dbg_control_request37);
	PrintHexAt(27,15, rs->dbg_control_selected_hint);
	PrintHexAt(18,16, rs->dbg_ram35);
	PrintHexAt(21,16, rs->dbg_ram36);
	PrintHexAt(24,16, rs->dbg_ram37);
	PrintHexAt(27,16, rs->dbg_ram39);
	PrintHexAt(18,17, rs->dbg_ram3a);
	PrintHexAt(21,17, rs->dbg_ram90);
	PrintHexAt(24,17, rs->dbg_ram92);
	PrintHexAt(27,17, rs->dbg_ram3d);
	PrintHexAt(18,18, rs->dbg_ram0580);
	PrintHexAt(21,18, rs->dbg_ram0581);
	PrintHexAt(24,18, rs->dbg_ram0582);
	PrintHexAt(27,18, rs->dbg_ram0583);
	PrintHexAt(18,19, rs->dbg_ram0584);
	PrintHexAt(21,19, rs->dbg_ram0585);
	PrintHexAt(24,19, rs->dbg_ram0586);
	PrintHexAt(27,19, rs->dbg_ram0587);

	PrintHexAt(18,20, rs->dbg_contact_reason);
	PrintHexAt(21,20, rs->dbg_contact_result);
	PrintHexAt(24,20, rs->dbg_contact_byte);
	PrintHexAt(27,20, rs->dbg_contact_write36);
	PrintHexAt(31,20, rs->dbg_bank1_window_source);
	PrintHexAt(34,20, rs->dbg_bank1_belly_timer);
	PrintHexAt(37,20, rs->dbg_bank1_window_code);
	PrintHexAt(18,21, rs->dbg_contact_0322);
	PrintHexAt(22,21, rs->dbg_contact_03c3);
	PrintHexAt(25,21, rs->dbg_contact_70);
	PrintHexAt(28,21, rs->dbg_contact_fx);
	PrintHexAt(31,21, rs->sound_id);
	PrintHexAt(34,21, rs->dbg_contact_fx_drop);
	PrintHexAt(37,21, rs->dbg_contact_round_lock_clear);

	PrintHexAt(18,22, rs->dbg_framepath_routine);
	PrintHexAt(21,22, rs->dbg_framepath_result);
	PrintHexAt(24,22, rs->dbg_framepath_04fd);
	PrintHexAt(27,22, rs->dbg_framepath_04fe);
	PrintHexAt(30,22, rs->dbg_framepath_04ff);

	PrintHexAt(4,23, rs->dbg_mac_event);
	PrintHexAt(7,23, rs->dbg_mac_result);
	PrintHexAt(10,23, rs->dbg_mac_can_punch);
	PrintHexAt(13,23, rs->dbg_mac_active_window);
	PrintHexAt(16,23, rs->dbg_mac_flags);
	PrintHexAt(19,23, rs->dbg_mac_punch_kind);
	PrintHexAt(25,23, rs->dbg_bank5_contact_result);
	PrintHexAt(28,23, rs->dbg_bank5_contact_flags);
	PrintHexAt(31,23, rs->dbg_bank5_contact_damage);
	PrintHexAt(34,23, rs->dbg_bank5_contact_avoid_rule);
	PrintHexAt(37,23, rs->dbg_bank5_contact_final_avoids);

	if(rs->screen_flash != 0)
	{
		Print(32, 15, PSTR("HIT"));
	}
	else
	{
		Print(32, 15, PSTR("   "));
	}

	if(rs->camera_shake != 0)
	{
		Print(32, 16, PSTR("OUCH"));
	}
	else
	{
		Print(32, 16, PSTR("    "));
	}
}
