#pragma once

#include <uzebox.h>

#define PO_FRAMECMD_RESULT_IDLE             0
#define PO_FRAMECMD_RESULT_WAIT             1
#define PO_FRAMECMD_RESULT_COMMAND          2
#define PO_FRAMECMD_RESULT_BRANCH           3
#define PO_FRAMECMD_RESULT_STOP             4
#define PO_FRAMECMD_RESULT_EMPTY            5
#define PO_FRAMECMD_RESULT_MISSING_STREAM   6
#define PO_FRAMECMD_RESULT_UNPROVEN_CODE    7

#define PO_FRAMECMD_HANDLER_0_SET_A0A1      0
#define PO_FRAMECMD_HANDLER_1_SET_A0A1B0B1  1
#define PO_FRAMECMD_HANDLER_2_SET_B0B1      2
#define PO_FRAMECMD_HANDLER_3_COND_BRANCH   3
#define PO_FRAMECMD_HANDLER_4_A2_A0A1       4
#define PO_FRAMECMD_HANDLER_5_A2_FULL       5
#define PO_FRAMECMD_HANDLER_6_SET_A0_STEP   6
#define PO_FRAMECMD_HANDLER_7_REPEAT_STEP   7
#define PO_FRAMECMD_HANDLER_8_SET_DELAY     8
#define PO_FRAMECMD_HANDLER_9_COPY          9
#define PO_FRAMECMD_HANDLER_A_CHASE_B0B1    10
#define PO_FRAMECMD_HANDLER_B_E_SUBDISPATCH 11
#define PO_FRAMECMD_HANDLER_F_SUBDISPATCH   15

#define PO_FRAMECMD_RAM_10                  0x0010
#define PO_FRAMECMD_RAM_18                  0x0018
#define PO_FRAMECMD_RAM_4A                  0x004A
#define PO_FRAMECMD_RAM_50                  0x0050
#define PO_FRAMECMD_RAM_52                  0x0052
#define PO_FRAMECMD_RAM_53                  0x0053
#define PO_FRAMECMD_RAM_5A                  0x005A
#define PO_FRAMECMD_RAM_80                  0x0080
#define PO_FRAMECMD_RAM_90                  0x0090
#define PO_FRAMECMD_RAM_91                  0x0091
#define PO_FRAMECMD_RAM_92                  0x0092
#define PO_FRAMECMD_RAM_93                  0x0093
#define PO_FRAMECMD_RAM_94                  0x0094
#define PO_FRAMECMD_RAM_95                  0x0095
#define PO_FRAMECMD_RAM_96                  0x0096
#define PO_FRAMECMD_RAM_97                  0x0097
#define PO_FRAMECMD_RAM_98                  0x0098
#define PO_FRAMECMD_RAM_99                  0x0099
#define PO_FRAMECMD_RAM_9A                  0x009A
#define PO_FRAMECMD_RAM_9B                  0x009B
#define PO_FRAMECMD_RAM_9D                  0x009D
#define PO_FRAMECMD_RAM_9E                  0x009E
#define PO_FRAMECMD_RAM_9F                  0x009F
#define PO_FRAMECMD_RAM_A0                  0x00A0
#define PO_FRAMECMD_RAM_A1                  0x00A1
#define PO_FRAMECMD_RAM_A2                  0x00A2
#define PO_FRAMECMD_RAM_AC                  0x00AC
#define PO_FRAMECMD_RAM_D2                  0x00D2
#define PO_FRAMECMD_RAM_B0                  0x00B0
#define PO_FRAMECMD_RAM_B1                  0x00B1
#define PO_FRAMECMD_RAM_B4                  0x00B4
#define PO_FRAMECMD_RAM_B5                  0x00B5
#define PO_FRAMECMD_RAM_B6                  0x00B6
#define PO_FRAMECMD_RAM_04D0                0x04D0
#define PO_FRAMECMD_RAM_04D1                0x04D1
#define PO_FRAMECMD_RAM_04D2                0x04D2
#define PO_FRAMECMD_RAM_04D3                0x04D3
#define PO_FRAMECMD_RAM_05B8                0x05B8
#define PO_FRAMECMD_RAM_05B9                0x05B9
#define PO_FRAMECMD_RAM_05BA                0x05BA
#define PO_FRAMECMD_RAM_05BB                0x05BB
#define PO_FRAMECMD_RAM_05BC                0x05BC

/*
 * Narrow C model of the fixed-bank dispatcher at $C550.
 *
 * This VM does not own the ROM stream storage. Generated per-opponent code can
 * attach a byte stream later with PO_FrameCommandVM_LoadStream().  The goal is
 * to preserve the command-handler side effects and expose $92/$93/$A0/$A1/$B0
 * state, not to pretend we have already found every real stream pointer.
 */
typedef struct
{
	u8 enabled;
	u8 active;
	u8 pc;
	u8 stream_len;
	const u8 *stream;
	u16 source_addr;
	u16 missing_stream_addr;
	u16 pending_stream_addr;
	u8 rejected_frame_code;
	u8 pending_pc;
	u8 pending_stream_change;

	u8 last_result;
	u8 last_command;
	u8 last_handler;
	u8 last_param;
	u8 last_pc;
	u8 last_92;
	u8 last_a0;
	u8 last_a1;
	u8 last_b0;
	u8 last_b1;
	u8 last_ac;
	u8 last_50;
	u8 last_d2;
	u8 last_05b8;
	u8 last_05b9;
	u8 last_05ba;
	u8 last_05bb;
	u8 last_05bc;
	u8 last_10;
	u8 last_4a;
	u8 last_52;
	u8 last_53;
	u8 last_5a;
	u8 last_80;
	u8 last_91;
	u8 last_96;
	u8 last_97;
	u8 last_98;
	u8 last_9d;
} PO_FrameCommandVM;

void PO_FrameCommandVM_Clear(PO_FrameCommandVM *vm);
void PO_FrameCommandVM_Reset(PO_FrameCommandVM *vm);
void PO_FrameCommandVM_LoadStream(PO_FrameCommandVM *vm, const u8 *stream, u8 stream_len, u8 pc);
void PO_FrameCommandVM_LoadStreamAddress(PO_FrameCommandVM *vm, const u8 *stream, u8 stream_len, u8 pc, u16 source_addr);
void PO_FrameCommandVM_MarkMissing(PO_FrameCommandVM *vm, u16 source_addr);
void PO_FrameCommandVM_MarkUnproven(PO_FrameCommandVM *vm, u8 frame_code, u16 source_addr);
u8 PO_FrameCommandVM_RunUntilWait(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 max_steps);
u8 PO_FrameCommandVM_Frame(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size);
void PO_FrameCommandVM_Capture(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size);

u8 PO_FrameCommandVM_RepeatStep(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size);

u8 PO_FrameCommandVM_RunBank(PO_FrameCommandVM *vm,u8 *ram,u16 ram_size,u16 initial,const u8 *data,u16 begin,u16 end,u8 limit);
