#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutScriptVM.h"

static u16 MakeWord(u8 lo, u8 hi)
{
	return (u16)lo | ((u16)hi << 8);
}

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

static void AdvanceScriptPointer(PO_ScriptVM *vm, u8 y)
{
	u16 addr;

	addr = MakeWord(vm->script_lo_31, vm->script_hi_32);
	addr += y;
	vm->script_lo_31 = (u8)addr;
	vm->script_hi_32 = (u8)(addr >> 8);
}

static u8 ReadScriptByte(PO_ScriptVM *vm, void *ctx, PO_ScriptVmReadByte read_byte, u8 y)
{
	return read_byte(ctx, (u16)(MakeWord(vm->script_lo_31, vm->script_hi_32) + y));
}

static u8 ReadTableByte(PO_ScriptVM *vm, void *ctx, PO_ScriptVmReadByte read_byte, u8 y)
{
	return read_byte(ctx, (u16)(MakeWord(vm->table_lo_33, vm->table_hi_34) + y));
}

static u8 RunCopyFromPointerTable(PO_ScriptVM *vm, u8 *ram, u16 ram_size, void *ctx, PO_ScriptVmReadByte read_byte, u8 *y)
{
	u8 dest;
	u8 count;
	u8 table_index;
	u16 src;
	u8 i;

	dest = ReadScriptByte(vm, ctx, read_byte, *y);
	(*y)++;
	count = ReadScriptByte(vm, ctx, read_byte, *y);
	(*y)++;
	table_index = ReadScriptByte(vm, ctx, read_byte, *y);
	(*y)++;

	src = (u16)ReadTableByte(vm, ctx, read_byte, table_index);
	src |= (u16)ReadTableByte(vm, ctx, read_byte, (u8)(table_index + 1)) << 8;

	for(i = 0; i < count; i++)
	{
		WriteRam(ram, ram_size, (u16)(PO_SCRIPT_VM_RAM_0500 + dest + i), read_byte(ctx, (u16)(src + i)));
	}

	vm->last_result = PO_SCRIPT_VM_RESULT_COPY_0500;
	vm->last_dest = dest;
	vm->last_count = count;
	vm->last_src = src;
	vm->last_dst = (u16)(PO_SCRIPT_VM_RAM_0500 + dest);
	return vm->last_result;
}

static u8 RunWrite0500(PO_ScriptVM *vm, u8 *ram, u16 ram_size, void *ctx, PO_ScriptVmReadByte read_byte, u8 *y, u8 count)
{
	u8 dest;
	u8 i;

	dest = ReadScriptByte(vm, ctx, read_byte, *y);
	(*y)++;

	for(i = 0; i < count; i++)
	{
		WriteRam(ram, ram_size, (u16)(PO_SCRIPT_VM_RAM_0500 + dest + i), ReadScriptByte(vm, ctx, read_byte, *y));
		(*y)++;
	}

	vm->last_result = PO_SCRIPT_VM_RESULT_WRITE_0500;
	vm->last_dest = dest;
	vm->last_count = count;
	vm->last_src = MakeWord(vm->script_lo_31, vm->script_hi_32) + *y - count;
	vm->last_dst = (u16)(PO_SCRIPT_VM_RAM_0500 + dest);
	return vm->last_result;
}

static u8 RunWriteAbsolute(PO_ScriptVM *vm, u8 *ram, u16 ram_size, void *ctx, PO_ScriptVmReadByte read_byte, u8 *y, u8 opcode)
{
	u8 count;
	u16 dst;
	u8 i;

	count = opcode & 0x0F;
	dst = (u16)ReadScriptByte(vm, ctx, read_byte, *y);
	(*y)++;
	dst |= (u16)ReadScriptByte(vm, ctx, read_byte, *y) << 8;
	(*y)++;

	for(i = 0; i < count; i++)
	{
		WriteRam(ram, ram_size, (u16)(dst + i), ReadScriptByte(vm, ctx, read_byte, *y));
		(*y)++;
	}

	vm->last_result = PO_SCRIPT_VM_RESULT_WRITE_ABS;
	vm->last_dest = (u8)dst;
	vm->last_count = count;
	vm->last_src = MakeWord(vm->script_lo_31, vm->script_hi_32) + *y - count;
	vm->last_dst = dst;
	return vm->last_result;
}

void PO_ScriptVM_Clear(PO_ScriptVM *vm)
{
	memset(vm, 0, sizeof(PO_ScriptVM));
}

void PO_ScriptVM_SetPointers(PO_ScriptVM *vm, u16 script_addr, u16 table_addr)
{
	vm->script_lo_31 = (u8)script_addr;
	vm->script_hi_32 = (u8)(script_addr >> 8);
	vm->table_lo_33 = (u8)table_addr;
	vm->table_hi_34 = (u8)(table_addr >> 8);
	vm->enabled_30 = 1;
}

u8 PO_ScriptVM_RunProfileStep(PO_ScriptVM *vm, u8 *ram, u16 ram_size, void *ctx, PO_ScriptVmReadByte read_byte)
{
	u8 y;
	u8 a;
	u8 loops;

	if(vm->enabled_30 == 0 || read_byte == 0)
	{
		vm->last_result = PO_SCRIPT_VM_RESULT_IDLE;
		return vm->last_result;
	}

	y = 0;
	a = ReadScriptByte(vm, ctx, read_byte, y);
	vm->last_marker = a;

	if(a < 0xD0)
	{
		if(a != ReadRam(ram, ram_size, PO_SCRIPT_VM_RAM_0311))
		{
			vm->last_result = PO_SCRIPT_VM_RESULT_WAIT_MARKER;
			return vm->last_result;
		}
		y++;
		a = ReadScriptByte(vm, ctx, read_byte, y);
	}

	loops = 0;
	while(loops < PO_SCRIPT_VM_MAX_INNER_COMMANDS)
	{
		loops++;
		y++;
		vm->last_opcode = a;
		vm->last_dest = 0;
		vm->last_count = 0;
		vm->last_src = 0;
		vm->last_dst = 0;

		if(a < 0xE0)
		{
			vm->gate_37 = a & 0x87;
			if(vm->gate_37 == 0)
			{
				RunWriteAbsolute(vm, ram, ram_size, ctx, read_byte, &y, a);
			}
			else
			{
				vm->last_result = PO_SCRIPT_VM_RESULT_ADVANCED;
			}
		}
		else if(a < 0xF0)
		{
			if(a == 0xE0)
			{
				vm->last_result = PO_SCRIPT_VM_RESULT_ADVANCED;
			}
			else
			{
				RunWriteAbsolute(vm, ram, ram_size, ctx, read_byte, &y, a);
			}
		}
		else
		{
			if(a == 0xFF)
			{
				RunCopyFromPointerTable(vm, ram, ram_size, ctx, read_byte, &y);
			}
			else if(a == 0xFE)
			{
				RunWrite0500(vm, ram, ram_size, ctx, read_byte, &y, 1);
			}
			else if(a == 0xFD)
			{
				RunWrite0500(vm, ram, ram_size, ctx, read_byte, &y, 2);
			}
			else
			{
				vm->last_result = PO_SCRIPT_VM_RESULT_ADVANCED;
			}
		}

		a = ReadScriptByte(vm, ctx, read_byte, y);
		if(a != 0)
		{
			AdvanceScriptPointer(vm, y);
			return vm->last_result;
		}

		y++;
		a = ReadScriptByte(vm, ctx, read_byte, y);
	}

	AdvanceScriptPointer(vm, y);
	vm->last_result = PO_SCRIPT_VM_RESULT_LIMIT;
	return vm->last_result;
}
