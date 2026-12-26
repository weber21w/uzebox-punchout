#pragma once

#include <uzebox.h>

#define PO_FRAMEPATH_RESULT_IDLE              0
#define PO_FRAMEPATH_RESULT_C291_WAIT         1
#define PO_FRAMEPATH_RESULT_C291_TRIGGER      2
#define PO_FRAMEPATH_RESULT_C4E7_WAIT         3
#define PO_FRAMEPATH_RESULT_C4E7_TRIGGER      4
#define PO_FRAMEPATH_RESULT_C4E7_HIGH_CLEAR   5
#define PO_FRAMEPATH_RESULT_CONTACT_ARMED     6

#define PO_FRAMEPATH_ROUTINE_NONE             0
#define PO_FRAMEPATH_ROUTINE_C291             1
#define PO_FRAMEPATH_ROUTINE_C4E7             2
#define PO_FRAMEPATH_ROUTINE_CONTACT_ARM      3

#define PO_FRAMEPATH_RAM_4A                   0x004A
#define PO_FRAMEPATH_RAM_4B                   0x004B
#define PO_FRAMEPATH_RAM_4C                   0x004C
#define PO_FRAMEPATH_RAM_50                   0x0050
#define PO_FRAMEPATH_RAM_90                   0x0090
#define PO_FRAMEPATH_RAM_92                   0x0092
#define PO_FRAMEPATH_RAM_A0                   0x00A0
#define PO_FRAMEPATH_RAM_A1                   0x00A1
#define PO_FRAMEPATH_RAM_AC                   0x00AC
#define PO_FRAMEPATH_RAM_D2                   0x00D2
#define PO_FRAMEPATH_RAM_04FD                 0x04FD
#define PO_FRAMEPATH_RAM_04FE                 0x04FE
#define PO_FRAMEPATH_RAM_04FF                 0x04FF
#define PO_FRAMEPATH_RAM_05B8                 0x05B8
#define PO_FRAMEPATH_RAM_05B9                 0x05B9
#define PO_FRAMEPATH_RAM_05BA                 0x05BA
#define PO_FRAMEPATH_RAM_05BB                 0x05BB
#define PO_FRAMEPATH_RAM_05BC                 0x05BC
#define PO_FRAMEPATH_RAM_05CC                 0x05CC

/*
 * Narrow model of fixed-bank frame-path callers around $C291 and $C4E7.
 * These routines do not choose the opponent script directly. They gate the
 * same animation/timing bytes that the contact path and $B10A selector depend
 * on: $90, $92, $04FD, $04FE, and $04FF.
 */
typedef struct
{
	u8 enabled;
	u8 last_routine;
	u8 last_result;
	u8 last_90;
	u8 last_92;
	u8 last_04fd;
	u8 last_04fe;
	u8 last_04ff;
	u8 last_a0;
	u8 last_a1;
} PO_FramePathVM;

void PO_FramePathVM_Clear(PO_FramePathVM *vm);
void PO_FramePathVM_Reset(PO_FramePathVM *vm);
u8 PO_FramePathVM_ArmContact(PO_FramePathVM *vm, u8 *ram, u16 ram_size);
u8 PO_FramePathVM_FrameC291(PO_FramePathVM *vm, u8 *ram, u16 ram_size);
u8 PO_FramePathVM_FrameC4E7(PO_FramePathVM *vm, u8 *ram, u16 ram_size);
void PO_FramePathVM_Frame(PO_FramePathVM *vm, u8 *ram, u16 ram_size);

/* $C4C5..$C535 neutral-entry prelude. Caller resolves pending A0/A1 graphics
 * before presenting the next frame-command result. This path skips $4A decay. */
u8 PO_FramePathVM_StartNeutral(PO_FramePathVM *vm,u8 *ram,u16 ram_size);
