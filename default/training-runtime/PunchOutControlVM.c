#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutControlVM.h"
#include "PunchOutActionSetVM.h"

static u8 ReadRam(u8 *ram, u16 ram_size, u16 addr)
{
	if(addr >= ram_size)
	{
		return 0;
	}
	return PO_PackedRead(ram, addr);
}

static void WriteRam(u8 *ram, u16 ram_size, u16 addr, u8 value)
{
	if(addr >= ram_size)
	{
		return;
	}
	PO_PackedWrite(ram, addr, value);
}

static u8 Flags36ForReason(u8 reason)
{
	/*
	 * $B10A maps low bits of $36 to action-set IDs:
	 *   bit 0 -> select $01
	 *   bit 1 -> select $07
	 *   bit 2 -> select $06
	 *   bit 3 -> select $02
	 *
	 * Confirmed exact fixed-bank site: $B4D1 writes A=$02 into $36, which
	 * makes $B10A select action set $07. The other contact mappings below are
	 * deliberately conservative, named, and exposed in debug so they can be
	 * replaced once the relevant C2/C3/C4/B4 contact routines are translated.
	 */
	switch(reason)
	{
		case PO_CONTROL_REASON_MAC_BODY_HIT:
			return 0x02;
		case PO_CONTROL_REASON_MAC_HEAD_HIT:
			return 0x01;
		case PO_CONTROL_REASON_MAC_COUNTER_HIT:
			return 0x04;
		case PO_CONTROL_REASON_MAC_STAR_HIT:
			return 0x04;
		case PO_CONTROL_REASON_OPPONENT_WHIFF:
			return 0x08;
		case PO_CONTROL_REASON_OPPONENT_HIT:
			return 0x02;
		default:
			return 0;
	}
}

u8 PO_ControlVM_SelectedHintForReason(u8 reason)
{
	switch(Flags36ForReason(reason))
	{
		case 0x01:
			return 0x01;
		case 0x02:
			return 0x07;
		case 0x04:
			return 0x06;
		case 0x08:
			return 0x02;
		default:
			return PO_CONTROL_SELECTED_NONE;
	}
}

void PO_ControlVM_Clear(PO_ControlVM *vm)
{
	memset(vm, 0, sizeof(PO_ControlVM));
	vm->last_selected_hint = PO_CONTROL_SELECTED_NONE;
}

void PO_ControlVM_Reset(PO_ControlVM *vm)
{
	PO_ControlVM_Clear(vm);
	vm->enabled = 1;
}

u8 PO_ControlVM_RequestInitial(PO_ControlVM *vm, u8 *ram, u16 ram_size)
{
	if(vm->enabled == 0)
	{
		return 0;
	}

	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_36, 0x00);
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_37, 0x80);
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_39, 0x01);
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_90, 0x01);

	vm->last_reason = PO_CONTROL_REASON_INIT_REQUEST;
	vm->last_flags36 = ReadRam(ram, ram_size, PO_ACTIONSET_RAM_36);
	vm->last_request37 = ReadRam(ram, ram_size, PO_ACTIONSET_RAM_37);
	vm->last_selected_hint = 0x00;
	vm->last_changed = 1;
	return 1;
}

u8 PO_ControlVM_QueueInteraction(PO_ControlVM *vm, u8 *ram, u16 ram_size, u8 reason)
{
	u8 flags36;

	if(vm->enabled == 0)
	{
		return 0;
	}

	flags36 = Flags36ForReason(reason);
	if(flags36 == 0)
	{
		vm->last_changed = 0;
		return 0;
	}

	/*
	 * Do not OR with the lock bit. The original selector ignores $36 while bit
	 * 7 is set, and the contact/control routines write clean low-bit requests.
	 */
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_36, flags36);
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_37, 0x00);
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_39, 0x01);
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_90, 0x01);

	vm->last_reason = reason;
	vm->last_flags36 = flags36;
	vm->last_request37 = 0;
	vm->last_selected_hint = PO_ControlVM_SelectedHintForReason(reason);
	vm->last_changed = 1;
	return 1;
}
