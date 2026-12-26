#pragma once

#include <uzebox.h>

#define PO_PATTERN_VM_RESULT_IDLE		0
#define PO_PATTERN_VM_RESULT_FRAME_CODE	1
#define PO_PATTERN_VM_RESULT_DELAY		2
#define PO_PATTERN_VM_RESULT_WRITE_ABS	3
#define PO_PATTERN_VM_RESULT_RESELECT	4
#define PO_PATTERN_VM_RESULT_BRANCH		5
#define PO_PATTERN_VM_RESULT_LIMIT		6
#define PO_PATTERN_VM_RESULT_WAIT		7

#define PO_PATTERN_VM_CLASS_UNKNOWN		0
#define PO_PATTERN_VM_CLASS_ATTACK		1
#define PO_PATTERN_VM_CLASS_TELL			2
#define PO_PATTERN_VM_CLASS_RECOVER		3
#define PO_PATTERN_VM_CLASS_OPEN			4

#define PO_PATTERN_VM_FAMILY_NONE		0
#define PO_PATTERN_VM_FAMILY_0N_FRAME	1
#define PO_PATTERN_VM_FAMILY_1N_BRANCH	2
#define PO_PATTERN_VM_FAMILY_2N_RANDOM	3
#define PO_PATTERN_VM_FAMILY_80_DELAY	4
#define PO_PATTERN_VM_FAMILY_81_RANDDEL	5
#define PO_PATTERN_VM_FAMILY_8N_DELAY	6
#define PO_PATTERN_VM_FAMILY_9E_WRITE	7
#define PO_PATTERN_VM_FAMILY_F0_RESEL	8
#define PO_PATTERN_VM_FAMILY_F1_UNLOCK	9
#define PO_PATTERN_VM_FAMILY_F2_CMPBR	10
#define PO_PATTERN_VM_FAMILY_F3_LOOPSET	11
#define PO_PATTERN_VM_FAMILY_F4_LOOPBR	12
#define PO_PATTERN_VM_FAMILY_UNKNOWN	13

#define PO_PATTERN_VM_MAX_COMMANDS		16
#define PO_PATTERN_VM_LONG_DURATION		255

typedef struct
{
	u8 enabled;
	u8 body_bank;
	u8 matchup;
	u8 slot;
	u16 stream_addr;
	u8 offset;

	u8 delay_39;
	u8 frame_code_90;
	u8 latch_92;
	u8 flags_36;
	u8 loop_3d;

	u8 last_result;
	u8 last_op;
	u8 last_arg0;
	u8 last_arg1;
	u8 last_branch;
	u8 last_duration;
	u8 last_frame_code;
	u8 last_class;
	u8 last_family;
	u16 last_stream_addr;
} PO_PatternVM;

void PO_PatternVM_Clear(PO_PatternVM *vm);
void PO_PatternVM_Reset(PO_PatternVM *vm, u8 matchup);
void PO_PatternVM_ResetForBank(PO_PatternVM *vm, u8 body_bank, u8 matchup);
void PO_PatternVM_SelectStream(PO_PatternVM *vm, u16 stream_addr);
u8 PO_PatternVM_RunUntilEvent(PO_PatternVM *vm, u8 *ram, u16 ram_size, u8 rng);
u8 PO_PatternVM_Frame(PO_PatternVM *vm, u8 *ram, u16 ram_size, u8 rng);
