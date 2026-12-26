#pragma once

#include <uzebox.h>

#define PO_CONTROL_REASON_NONE            0
#define PO_CONTROL_REASON_INIT_REQUEST    1
#define PO_CONTROL_REASON_MAC_BODY_HIT    2
#define PO_CONTROL_REASON_MAC_HEAD_HIT    3
#define PO_CONTROL_REASON_MAC_COUNTER_HIT 4
#define PO_CONTROL_REASON_MAC_STAR_HIT    5
#define PO_CONTROL_REASON_OPPONENT_WHIFF  6
#define PO_CONTROL_REASON_OPPONENT_HIT    7

#define PO_CONTROL_SELECTED_NONE          0xFF

/*
 * Small C model for the fixed-bank state/control writes that feed $B10A/$B139.
 * This is not a full translation of the contact/control routines yet. It gives
 * the live C fight loop the same kind of selector mutations the ROM performs:
 * $37 can request an initial action set, and low bits in $36 request follow-up
 * action sets once $36 is not locked by bit 7.
 */
typedef struct
{
	u8 enabled;
	u8 last_reason;
	u8 last_flags36;
	u8 last_request37;
	u8 last_selected_hint;
	u8 last_changed;
} PO_ControlVM;

void PO_ControlVM_Clear(PO_ControlVM *vm);
void PO_ControlVM_Reset(PO_ControlVM *vm);
u8 PO_ControlVM_RequestInitial(PO_ControlVM *vm, u8 *ram, u16 ram_size);
u8 PO_ControlVM_QueueInteraction(PO_ControlVM *vm, u8 *ram, u16 ram_size, u8 reason);
u8 PO_ControlVM_SelectedHintForReason(u8 reason);
