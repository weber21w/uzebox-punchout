#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutBank5FrameCommands.h"

/* Generated from local Rev-A ROM by tools/generate_bank5_framecmd_data.py. */

#define kHONDA2LoFrameCmdPtrs (*(const u16 (*)[64])0x4ca8)

#define kHONDA2HiFrameCmdPtrs (*(const u16 (*)[64])0x4c28)

#define kHONDA1LoFrameCmdPtrs (*(const u16 (*)[64])0x4ba8)

#define kHONDA1HiFrameCmdPtrs (*(const u16 (*)[64])0x4b28)

#define kTYSONLoFrameCmdPtrs (*(const u16 (*)[64])0x4aa8)

#define kTYSONHiFrameCmdPtrs (*(const u16 (*)[64])0x4a28)















































#define kHONDA2ProvenFrameCodes (*(const u8 (*)[14/sizeof(u8)])0x4a1a)

#define kHONDA1ProvenFrameCodes (*(const u8 (*)[14/sizeof(u8)])0x4a0c)

#define kTYSONProvenFrameCodes (*(const u8 (*)[15/sizeof(u8)])0x49fd)





static const u16 *GetTable(u8 matchup, u8 high_table)
{
	switch(matchup)
	{
		case 0x40: return high_table != 0 ? kTYSONHiFrameCmdPtrs : kTYSONLoFrameCmdPtrs;
		case 0x30: return high_table != 0 ? kHONDA1HiFrameCmdPtrs : kHONDA1LoFrameCmdPtrs;
		case 0x20:
		default: return high_table != 0 ? kHONDA2HiFrameCmdPtrs : kHONDA2LoFrameCmdPtrs;
	}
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
	switch(matchup)
	{
		case 0x40:
			*count = (u8)(sizeof(kTYSONProvenFrameCodes) / sizeof(kTYSONProvenFrameCodes[0]));
			return kTYSONProvenFrameCodes;
		case 0x30:
			*count = (u8)(sizeof(kHONDA1ProvenFrameCodes) / sizeof(kHONDA1ProvenFrameCodes[0]));
			return kHONDA1ProvenFrameCodes;
		case 0x20:
		default:
			*count = (u8)(sizeof(kHONDA2ProvenFrameCodes) / sizeof(kHONDA2ProvenFrameCodes[0]));
			return kHONDA2ProvenFrameCodes;
	}
}

u8 PO_Bank5FrameCommandsHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x05)
	{
		return 0;
	}
	return (matchup == 0x20 || matchup == 0x30 || matchup == 0x40) ? 1 : 0;
}

u8 PO_Bank5FrameCommandsIsProvenCode(u8 matchup, u8 frame_code)
{
	const u8 *list;
	u8 count;
	u8 i;

	list = GetProvenCodes(matchup, &count);
	for(i = 0; i < count; i++)
	{
		if(PO_TableByte(&list[i]) == frame_code)
		{
			return 1;
		}
	}
	return 0;
}

u16 PO_Bank5FrameCommandsLookupPointer(u8 matchup, u8 frame_code)
{
	const u16 *table;

	if(frame_code == 0)
	{
		return 0;
	}
	table = GetTable(matchup, (frame_code & 0x40) != 0 ? 1 : 0);
	return PO_TableWord(&table[frame_code & 0x3F]);
}

/* Contiguous ROM scripts retain all in-bank branch/call targets. */
#define kFrameScriptBank (*(const u8 (*)[2636/sizeof(u8)])0x3fb1)

static u8 ResolveStream(u16 addr, const u8 **data, u8 *len)
{
    if(addr < 0x8D5D || addr >= 0x97A9) return 0;
    *data = kFrameScriptBank + (addr - 0x8D5D);
    *len = addr <= 0x96AA ? 255 : (u8)(0x97A9 - addr);
    return 1;
}

u8 PO_Bank5FrameCommandsPointerStatus(u8 matchup, u8 frame_code)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	if(frame_code == 0)
	{
		return PO_BANK5_FRAMECMD_STATUS_NONE;
	}
	ptr = PO_Bank5FrameCommandsLookupPointer(matchup, frame_code);
	if(PO_Bank5FrameCommandsIsProvenCode(matchup, frame_code) == 0)
	{
		return PO_BANK5_FRAMECMD_STATUS_UNPROVEN;
	}
	if(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)
	{
		return PO_BANK5_FRAMECMD_STATUS_MISSING;
	}
	return PO_BANK5_FRAMECMD_STATUS_PROVEN;
}

u8 PO_Bank5FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	ptr = PO_Bank5FrameCommandsLookupPointer(matchup, frame_code);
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

u8 PO_Bank5FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size)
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

u8 PO_Bank5FrameCommandsRunTrigger(PO_FrameCommandVM *vm,u8 matchup,u8 frame_code,u8 *ram,u16 ram_size)
{
 return PO_FrameCommandVM_RunBank(vm,ram,ram_size,vm->active?0:PO_Bank5FrameCommandsLookupPointer(matchup,frame_code),kFrameScriptBank,0x8D5D,0x97A9,PO_BANK5_FRAMECMD_MAX_TRIGGER_STEPS);
}
