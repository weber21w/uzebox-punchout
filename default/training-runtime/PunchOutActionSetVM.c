#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutActionSetVM.h"
#include "PunchOutBank0Streams.h"
#include "PunchOutBank1Streams.h"
#include "PunchOutBank2Streams.h"
#include "PunchOutBank3Streams.h"
#include "PunchOutBank4Streams.h"
#include "PunchOutBank5Streams.h"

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

static u16 ReadRamWord(u8 *ram, u16 ram_size, u16 addr)
{
	return (u16)ReadRam(ram, ram_size, addr) |
		((u16)ReadRam(ram, ram_size, (u16)(addr + 1)) << 8);
}

void PO_ActionSetVM_Clear(PO_ActionSetVM *vm)
{
	memset(vm, 0, sizeof(PO_ActionSetVM));
}

static u8 HasStreamAddr(u8 body_bank, u8 matchup, u16 ptr)
{
	if(body_bank == 0x05)
	{
		return PO_Bank5PatternHasStreamAddr(matchup, ptr);
	}
	if(body_bank == 0x04)
	{
		return PO_Bank4PatternHasStreamAddr(matchup, ptr);
	}
	if(body_bank == 0x03)
	{
		return PO_Bank3PatternHasStreamAddr(matchup, ptr);
	}
	if(body_bank == 0x02)
	{
		return PO_Bank2PatternHasStreamAddr(matchup, ptr);
	}
	if(body_bank == 0x01)
	{
		return PO_Bank1PatternHasStreamAddr(matchup, ptr);
	}
	return PO_Bank0PatternHasStreamAddr(matchup, ptr);
}

void PO_ActionSetVM_ResetForBank(PO_ActionSetVM *vm, u8 body_bank, u8 matchup)
{
	PO_ActionSetVM_Clear(vm);
	vm->enabled = 1;
	vm->body_bank = body_bank;
	vm->matchup = matchup;
	vm->current_selected = 0xFF;
	vm->last_selected = 0xFF;
}

void PO_ActionSetVM_Reset(PO_ActionSetVM *vm, u8 matchup)
{
	PO_ActionSetVM_ResetForBank(vm, 0x00, matchup);
}

u8 PO_ActionSetVM_Select(PO_ActionSetVM *vm, u8 *ram, u16 ram_size, u8 selected)
{
	u8 masked;
	u8 base;
	u8 pair;
	u8 i;
	u16 ptr;

	if(vm->enabled == 0)
	{
		vm->last_result = PO_ACTIONSET_RESULT_IDLE;
		return vm->last_result;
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
	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_0580, ReadRam(ram, ram_size, (u16)(0x0505 + base)));
	WriteRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0580 + 1), ReadRam(ram, ram_size, (u16)(0x0505 + base)));
	WriteRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0580 + 2), (u8)(ReadRam(ram, ram_size, (u16)(0x0506 + base)) & 0x07));
	WriteRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0580 + 3), (u8)((ReadRam(ram, ram_size, (u16)(0x0506 + base)) & 0xF8) >> 3));

	for(i = 0; i < 8; i++)
	{
		WriteRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0585 + i), ReadRam(ram, ram_size, (u16)(0x0507 + base + i)));
	}

	WriteRam(ram, ram_size, PO_ACTIONSET_RAM_36, 0x80);

	vm->current_selected = masked;
	vm->current_base = base;
	vm->current_stream_addr = ptr;
	vm->last_result = HasStreamAddr(vm->body_bank, vm->matchup, ptr) != 0 ?
		PO_ACTIONSET_RESULT_SELECTED : PO_ACTIONSET_RESULT_BAD_PTR;
	vm->last_selected = masked;
	vm->last_base = base;
	vm->last_pair = pair;
	vm->last_next_selector = ReadRam(ram, ram_size, PO_ACTIONSET_RAM_0584);
	vm->last_0580 = ReadRam(ram, ram_size, PO_ACTIONSET_RAM_0580);
	vm->last_0582 = ReadRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0580 + 2));
	vm->last_0583 = ReadRam(ram, ram_size, (u16)(PO_ACTIONSET_RAM_0580 + 3));
	vm->last_stream_addr = ptr;
	return vm->last_result;
}

u8 PO_ActionSetVM_TrySelect(PO_ActionSetVM *vm, u8 *ram, u16 ram_size)
{
	u8 a;
	u8 selected;

	if(vm->enabled == 0)
	{
		vm->last_result = PO_ACTIONSET_RESULT_IDLE;
		return vm->last_result;
	}

	if((ReadRam(ram, ram_size, PO_ACTIONSET_RAM_90) & 0x7F) != 0x01)
	{
		vm->last_result = PO_ACTIONSET_RESULT_BLOCKED;
		return vm->last_result;
	}

	a = ReadRam(ram, ram_size, PO_ACTIONSET_RAM_36);
	if((a & 0x80) != 0)
	{
		vm->last_result = PO_ACTIONSET_RESULT_LOCKED;
		return vm->last_result;
	}

	if(a == 0)
	{
		a = ReadRam(ram, ram_size, PO_ACTIONSET_RAM_37);
		if((a & 0x80) == 0)
		{
			vm->last_result = PO_ACTIONSET_RESULT_IDLE;
			return vm->last_result;
		}
		selected = a;
	}
	else if((a & 0x01) != 0)
	{
		selected = 0x01;
	}
	else if((a & 0x02) != 0)
	{
		selected = 0x07;
	}
	else if((a & 0x04) != 0)
	{
		selected = 0x06;
	}
	else if((a & 0x08) != 0)
	{
		selected = 0x02;
	}
	else
	{
		vm->last_result = PO_ACTIONSET_RESULT_IDLE;
		return vm->last_result;
	}

	return PO_ActionSetVM_Select(vm, ram, ram_size, selected);
}
