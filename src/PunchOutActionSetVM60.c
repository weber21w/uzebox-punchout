#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutActionSetVM.h"

extern const u8 *PO_PatternStreamPtr(u8 bank, u16 a);

static inline __attribute__((always_inline)) u8 ReadRam(u8 *ram, u16 ram_size, u16 addr)
{
	if(addr >= ram_size)
	{
		return 0;
	}
	return PO_PackedRead(ram, addr);
}

static inline __attribute__((always_inline)) void WriteRam(u8 *ram, u16 ram_size, u16 addr, u8 value)
{
	if(addr >= ram_size)
	{
		return;
	}
	PO_PackedWrite(ram, addr, value);
}

static u16 ReadRamWord(u8 *ram, u16 ram_size, u16 addr)
{
	return (u16)ReadRam(ram, ram_size, addr) |
		((u16)ReadRam(ram, ram_size, (u16)(addr + 1)) << 8);
}

void PO_ActionSetVM_Clear(PO_ActionSetVM *vm)
{
	memset(vm, 0, sizeof(PO_ActionSetVM));
}

void PO_ActionSetVM_ResetForBank(PO_ActionSetVM *vm, u8 body_bank, u8 matchup)
{
	PO_ActionSetVM_Clear(vm);
	vm->enabled = 1;
	vm->body_bank = body_bank;
	vm->matchup = matchup;
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->current_selected = 0xFF;
	vm->last_selected = 0xFF;
#endif
}

void PO_ActionSetVM_Reset(PO_ActionSetVM *vm, u8 matchup)
{
	PO_ActionSetVM_ResetForBank(vm, 0x00, matchup);
}

u8 PO_ActionSetVM_Select(PO_ActionSetVM *vm, u8 *ram, u16 ram_size, u8 selected)
{
	u8 masked, base, pair, i;
	u16 ptr;

	if(vm->enabled == 0)
	{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_ACTIONSET_RESULT_IDLE;
#endif
		return PO_ACTIONSET_RESULT_IDLE;
	}

	masked = selected & 0x07;
	base = (u8)((masked & 0x06) << 4);
	pair = (u8)((masked & 0x01) << 1);
	ptr = ReadRamWord(ram, ram_size, (u16)(0x0500 + base + pair));

	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_35, masked);
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_3B, (u8)ptr);
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_3C, (u8)(ptr >> 8));
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_3A, 0);
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_37, 0);
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_39, 1);

	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_0584, ReadRam(ram, ram_size, (u16)(0x0504 + base)));
	u8 r5 = ReadRam(ram, ram_size, (u16)(0x0505 + base));
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_0580, r5);
	WriteRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0580 + 1), r5);
	u8 r6 = ReadRam(ram, ram_size, (u16)(0x0506 + base));
	WriteRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0580 + 2), (u8)(r6 & 0x07));
	WriteRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0580 + 3), (u8)((r6 & 0xF8) >> 3));

	for(i = 0; i < 8; i++)
	{
		WriteRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0585 + i), ReadRam(ram, ram_size, (u16)(0x0507 + base + i)));
	}

	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_36, 0x80);

	u8 res = PO_PatternStreamPtr(vm->body_bank, ptr) != 0 ?
		PO_ACTIONSET_RESULT_SELECTED : PO_ACTIONSET_RESULT_BAD_PTR;
	vm->last_stream_addr = ptr;
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_result = res;
	vm->current_selected = masked;
	vm->current_base = base;
	vm->current_stream_addr = ptr;
	vm->last_selected = masked;
	vm->last_base = base;
	vm->last_pair = pair;
	vm->last_next_selector = ReadRam(ram, ram_size, PO_ACTIONSET_RAM_0584);
	vm->last_0580 = ReadRam(ram, ram_size, PO_ACTIONSET_RAM_0580);
	vm->last_0582 = ReadRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0580 + 2));
	vm->last_0583 = ReadRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0580 + 3));
#endif
	return res;
}

u8 PO_ActionSetVM_TrySelect(PO_ActionSetVM *vm, u8 *ram, u16 ram_size)
{
	u8 a, selected;

	if(vm->enabled == 0)
	{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_ACTIONSET_RESULT_IDLE;
#endif
		return PO_ACTIONSET_RESULT_IDLE;
	}

	if((ReadRam(ram, ram_size, PO_ACTIONSET_RAM_90) & 0x7F) != 0x01)
	{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_ACTIONSET_RESULT_BLOCKED;
#endif
		return PO_ACTIONSET_RESULT_BLOCKED;
	}

	a = ReadRam(ram, ram_size, PO_ACTIONSET_RAM_36);
	if((a & 0x80) != 0)
	{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_ACTIONSET_RESULT_LOCKED;
#endif
		return PO_ACTIONSET_RESULT_LOCKED;
	}

	if(a == 0)
	{
		a = ReadRam(ram, ram_size, PO_ACTIONSET_RAM_37);
		if((a & 0x80) == 0)
		{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
			vm->last_result = PO_ACTIONSET_RESULT_IDLE;
#endif
			return PO_ACTIONSET_RESULT_IDLE;
		}
		selected = a;
	}
	else if((a & 0x01) != 0) selected = 0x01;
	else if((a & 0x02) != 0) selected = 0x07;
	else if((a & 0x04) != 0) selected = 0x06;
	else if((a & 0x08) != 0) selected = 0x02;
	else
	{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_ACTIONSET_RESULT_IDLE;
#endif
		return PO_ACTIONSET_RESULT_IDLE;
	}

	return PO_ActionSetVM_Select(vm, ram, ram_size, selected);
}
