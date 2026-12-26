#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutBank0FrameCommands.h"

/*
 * Generated from local Rev-A ROM by tools/generate_bank0_framecmd_data.py.
 *
 * v16 keeps the raw 64-entry pointer tables for inspection, but only
 * binds frame-command streams for codes proven by frame/contact traces.
 * $B196 emits $95-$99, but $C4E7 clears bit7 before $C550 runs.
 */

#define kGLASSLoFrameCmdPtrs (*(const u16 (*)[64])0xaf3)

#define kGLASSHiFrameCmdPtrs (*(const u16 (*)[64])0xa73)

#define kDON1LoFrameCmdPtrs (*(const u16 (*)[64])0x9f3)

#define kDON1HiFrameCmdPtrs (*(const u16 (*)[64])0x973)

#define kDON2LoFrameCmdPtrs (*(const u16 (*)[64])0x8f3)

#define kDON2HiFrameCmdPtrs (*(const u16 (*)[64])0x873)































#define kGLASSProvenFrameCodes (*(const u8 (*)[8/sizeof(u8)])0x86b)

#define kDON1ProvenFrameCodes (*(const u8 (*)[10/sizeof(u8)])0x861)

#define kDON2ProvenFrameCodes (*(const u8 (*)[10/sizeof(u8)])0x857)





static const u16 *GetTable(u8 matchup, u8 high_table)
{
	if(matchup == 0x10)
	{
		return high_table != 0 ? kDON1HiFrameCmdPtrs : kDON1LoFrameCmdPtrs;
	}
	if(matchup == 0x20)
	{
		return high_table != 0 ? kDON2HiFrameCmdPtrs : kDON2LoFrameCmdPtrs;
	}
	return high_table != 0 ? kGLASSHiFrameCmdPtrs : kGLASSLoFrameCmdPtrs;
}

static void WriteRam(u8 *ram, u16 ram_size, u16 addr, u8 value)
{
	if(addr < ram_size)
	{
		PO_PackedWrite(ram, addr, value);
	}
}

static const u8 *GetProvenCodes(u8 matchup, u8 *count)
{
	if(matchup == 0x10)
	{
		*count = (u8)(sizeof(kDON1ProvenFrameCodes) / sizeof(kDON1ProvenFrameCodes[0]));
		return kDON1ProvenFrameCodes;
	}
	if(matchup == 0x20)
	{
		*count = (u8)(sizeof(kDON2ProvenFrameCodes) / sizeof(kDON2ProvenFrameCodes[0]));
		return kDON2ProvenFrameCodes;
	}
	*count = (u8)(sizeof(kGLASSProvenFrameCodes) / sizeof(kGLASSProvenFrameCodes[0]));
	return kGLASSProvenFrameCodes;
}

u8 PO_Bank0FrameCommandsHasData(u8 matchup)
{
	return matchup == 0x00 || matchup == 0x10 || matchup == 0x20 ? 1 : 0;
}

u8 PO_Bank0FrameCommandsIsProvenCode(u8 matchup, u8 frame_code)
{
	const u8 *codes;
	u8 count;
	u8 i;

	if(PO_Bank0FrameCommandsHasData(matchup) == 0)
	{
		return 0;
	}
	codes = GetProvenCodes(matchup, &count);
	for(i = 0; i < count; i++)
	{
		if(PO_TableByte(&codes[i]) == frame_code)
		{
			return 1;
		}
	}
	return 0;
}

u16 PO_Bank0FrameCommandsLookupPointer(u8 matchup, u8 frame_code)
{
	const u16 *table;
	u8 high_table;
	u8 index;

	if(PO_Bank0FrameCommandsHasData(matchup) == 0 || frame_code == 0)
	{
		return 0;
	}

	high_table = frame_code >= 0x40 ? 1 : 0;
	index = (u8)(frame_code & 0x3F);
	table = GetTable(matchup, high_table);
	return PO_TableWord(&table[index]);
}

/* Contiguous ROM scripts retain all in-bank branch/call targets. */
#define kFrameScriptBank (*(const u8 (*)[1879/sizeof(u8)])0x100)

static u8 ResolveStream(u16 addr, const u8 **data, u8 *len)
{
    if(addr < 0x8B5F || addr >= 0x92B6) return 0;
    *data = kFrameScriptBank + (addr - 0x8B5F);
    *len = addr <= 0x91B7 ? 255 : (u8)(0x92B6 - addr);
    return 1;
}

u8 PO_Bank0FrameCommandsPointerStatus(u8 matchup, u8 frame_code)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	if(PO_Bank0FrameCommandsHasData(matchup) == 0 || frame_code == 0)
	{
		return PO_BANK0_FRAMECMD_STATUS_NONE;
	}
	ptr = PO_Bank0FrameCommandsLookupPointer(matchup, frame_code);
	if(PO_Bank0FrameCommandsIsProvenCode(matchup, frame_code) == 0)
	{
		return PO_BANK0_FRAMECMD_STATUS_UNPROVEN;
	}
	if(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)
	{
		return PO_BANK0_FRAMECMD_STATUS_MISSING;
	}
	return PO_BANK0_FRAMECMD_STATUS_PROVEN;
}

u8 PO_Bank0FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	ptr = PO_Bank0FrameCommandsLookupPointer(matchup, frame_code);
	if(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)
	{
		PO_FrameCommandVM_MarkMissing(vm, ptr);
		return 0;
	}
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)(ptr & 0xFF));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(ptr >> 8));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, 0x00);
	PO_FrameCommandVM_LoadStreamAddress(vm, data, len, 0, ptr);
	return 1;
}

u8 PO_Bank0FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size)
{
	const u8 *data;
	u8 len;

	(void)matchup;
	if(vm->pending_stream_change == 0)
	{
		return 0;
	}
	if(ResolveStream(vm->pending_stream_addr, &data, &len) == 0)
	{
		PO_FrameCommandVM_MarkMissing(vm, vm->pending_stream_addr);
		return 0;
	}
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)(vm->pending_stream_addr & 0xFF));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(vm->pending_stream_addr >> 8));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, vm->pending_pc);
	PO_FrameCommandVM_LoadStreamAddress(vm, data, len, vm->pending_pc, vm->pending_stream_addr);
	vm->pending_stream_change = 0;
	return 1;
}

u8 PO_Bank0FrameCommandsRunTrigger(PO_FrameCommandVM *vm,u8 matchup,u8 frame_code,u8 *ram,u16 ram_size)
{
 return PO_FrameCommandVM_RunBank(vm,ram,ram_size,vm->active?0:PO_Bank0FrameCommandsLookupPointer(matchup,frame_code),kFrameScriptBank,0x8B5F,0x92B6,PO_BANK0_FRAMECMD_MAX_TRIGGER_STEPS);
}
