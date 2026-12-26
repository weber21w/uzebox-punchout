#pragma once

#include <uzebox.h>

#define PO_ACTIONSET_RESULT_IDLE		0
#define PO_ACTIONSET_RESULT_SELECTED	1
#define PO_ACTIONSET_RESULT_LOCKED	2
#define PO_ACTIONSET_RESULT_BLOCKED	3
#define PO_ACTIONSET_RESULT_BAD_PTR	4

#define PO_ACTIONSET_RAM_35			0x0035
#define PO_ACTIONSET_RAM_36			0x0036
#define PO_ACTIONSET_RAM_37			0x0037
#define PO_ACTIONSET_RAM_38			0x0038
#define PO_ACTIONSET_RAM_39			0x0039
#define PO_ACTIONSET_RAM_3A			0x003A
#define PO_ACTIONSET_RAM_3B			0x003B
#define PO_ACTIONSET_RAM_3C			0x003C
#define PO_ACTIONSET_RAM_90			0x0090
#define PO_ACTIONSET_RAM_0580		0x0580
#define PO_ACTIONSET_RAM_0584		0x0584
#define PO_ACTIONSET_RAM_0585		0x0585

/*
 * Models fixed-bank routines $B10A/$B139. It selects an action-set row from
 * the dynamic $0500 scheduler RAM and exposes the selected pattern stream.
 */
typedef struct
{
	u8 enabled;
	u8 body_bank;
	u8 matchup;
	u8 current_selected;
	u8 current_base;
	u16 current_stream_addr;

	u8 last_result;
	u8 last_selected;
	u8 last_base;
	u8 last_pair;
	u8 last_next_selector;
	u8 last_0580;
	u8 last_0582;
	u8 last_0583;
	u16 last_stream_addr;
} PO_ActionSetVM;

void PO_ActionSetVM_Clear(PO_ActionSetVM *vm);
void PO_ActionSetVM_Reset(PO_ActionSetVM *vm, u8 matchup);
void PO_ActionSetVM_ResetForBank(PO_ActionSetVM *vm, u8 body_bank, u8 matchup);
u8 PO_ActionSetVM_Select(PO_ActionSetVM *vm, u8 *ram, u16 ram_size, u8 selected);
u8 PO_ActionSetVM_TrySelect(PO_ActionSetVM *vm, u8 *ram, u16 ram_size);
