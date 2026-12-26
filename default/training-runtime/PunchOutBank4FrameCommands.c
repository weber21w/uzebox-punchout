#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutBank4FrameCommands.h"

/* Generated from local Rev-A ROM by tools/generate_bank4_framecmd_data.py. */

#define kSODALoFrameCmdPtrs (*(const u16 (*)[64])0x3d2b)

#define kSODAHiFrameCmdPtrs (*(const u16 (*)[64])0x3cab)

#define kMACHOLoFrameCmdPtrs (*(const u16 (*)[64])0x3c2b)

#define kMACHOHiFrameCmdPtrs (*(const u16 (*)[64])0x3bab)







































#define kSODAProvenFrameCodes (*(const u8 (*)[11/sizeof(u8)])0x3ba0)

#define kMACHOProvenFrameCodes (*(const u8 (*)[11/sizeof(u8)])0x3b95)





static const u16 *GetTable(u8 matchup, u8 high_table)
{
	switch(matchup)
	{
		case 0x30: return high_table != 0 ? kMACHOHiFrameCmdPtrs : kMACHOLoFrameCmdPtrs;
		case 0x10:
		default: return high_table != 0 ? kSODAHiFrameCmdPtrs : kSODALoFrameCmdPtrs;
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
		case 0x30:
			*count = (u8)(sizeof(kMACHOProvenFrameCodes) / sizeof(kMACHOProvenFrameCodes[0]));
			return kMACHOProvenFrameCodes;
		case 0x10:
		default:
			*count = (u8)(sizeof(kSODAProvenFrameCodes) / sizeof(kSODAProvenFrameCodes[0]));
			return kSODAProvenFrameCodes;
	}
}

u8 PO_Bank4FrameCommandsHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x04)
	{
		return 0;
	}
	return (matchup == 0x10 || matchup == 0x30) ? 1 : 0;
}

u8 PO_Bank4FrameCommandsIsProvenCode(u8 matchup, u8 frame_code)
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

u16 PO_Bank4FrameCommandsLookupPointer(u8 matchup, u8 frame_code)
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
#define kFrameScriptBank (*(const u8 (*)[2392/sizeof(u8)])0x323d)

static u8 ResolveStream(u16 addr, const u8 **data, u8 *len)
{
    if(addr < 0x8EE0 || addr >= 0x9838) return 0;
    *data = kFrameScriptBank + (addr - 0x8EE0);
    *len = addr <= 0x9739 ? 255 : (u8)(0x9838 - addr);
    return 1;
}

u8 PO_Bank4FrameCommandsPointerStatus(u8 matchup, u8 frame_code)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	if(frame_code == 0)
	{
		return PO_BANK4_FRAMECMD_STATUS_NONE;
	}
	ptr = PO_Bank4FrameCommandsLookupPointer(matchup, frame_code);
	if(PO_Bank4FrameCommandsIsProvenCode(matchup, frame_code) == 0)
	{
		return PO_BANK4_FRAMECMD_STATUS_UNPROVEN;
	}
	if(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)
	{
		return PO_BANK4_FRAMECMD_STATUS_MISSING;
	}
	return PO_BANK4_FRAMECMD_STATUS_PROVEN;
}

u8 PO_Bank4FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	ptr = PO_Bank4FrameCommandsLookupPointer(matchup, frame_code);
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

u8 PO_Bank4FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size)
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

u8 PO_Bank4FrameCommandsRunTrigger(PO_FrameCommandVM *vm,u8 matchup,u8 frame_code,u8 *ram,u16 ram_size)
{
 return PO_FrameCommandVM_RunBank(vm,ram,ram_size,vm->active?0:PO_Bank4FrameCommandsLookupPointer(matchup,frame_code),kFrameScriptBank,0x8EE0,0x9838,PO_BANK4_FRAMECMD_MAX_TRIGGER_STEPS);
}
