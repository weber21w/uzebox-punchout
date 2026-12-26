#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutBank1FrameCommands.h"

/*
 * Generated from local Rev-A ROM by tools/generate_bank1_framecmd_data.py.
 * v32 adds conservative $C550 frame-command bindings for bank 1 / King Hippo.
 * Proven frame codes come from bank-1 $B196 emissions after $C4E7 clears bit7.
 */

#define kHIPPOFrameCmdPtrsLo (*(const u16 (*)[64])0x138c)

#define kHIPPOFrameCmdPtrsHi (*(const u16 (*)[64])0x130c)



















#define kHIPPOProvenFrameCodes (*(const u8 (*)[11/sizeof(u8)])0x1301)





static const u16 *GetTable(u8 matchup, u8 high_table)
{
	(void)matchup;
	return high_table != 0 ? kHIPPOFrameCmdPtrsHi : kHIPPOFrameCmdPtrsLo;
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
	(void)matchup;
	*count = (u8)(sizeof(kHIPPOProvenFrameCodes) / sizeof(kHIPPOProvenFrameCodes[0]));
	return kHIPPOProvenFrameCodes;
}

u8 PO_Bank1FrameCommandsHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x01)
	{
		return 0;
	}
	return matchup == 0x00 ? 1 : 0;
}

u8 PO_Bank1FrameCommandsIsProvenCode(u8 matchup, u8 frame_code)
{
	const u8 *codes;
	u8 count;
	u8 i;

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

u16 PO_Bank1FrameCommandsLookupPointer(u8 matchup, u8 frame_code)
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
#define kFrameScriptBank (*(const u8 (*)[1241/sizeof(u8)])0xe28)

static u8 ResolveStream(u16 addr, const u8 **data, u8 *len)
{
    if(addr < 0x8755 || addr >= 0x8C2E) return 0;
    *data = kFrameScriptBank + (addr - 0x8755);
    *len = addr <= 0x8B2F ? 255 : (u8)(0x8C2E - addr);
    return 1;
}

u8 PO_Bank1FrameCommandsPointerStatus(u8 matchup, u8 frame_code)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	if(frame_code == 0)
	{
		return PO_BANK1_FRAMECMD_STATUS_NONE;
	}
	ptr = PO_Bank1FrameCommandsLookupPointer(matchup, frame_code);
	if(PO_Bank1FrameCommandsIsProvenCode(matchup, frame_code) == 0)
	{
		return PO_BANK1_FRAMECMD_STATUS_UNPROVEN;
	}
	if(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)
	{
		return PO_BANK1_FRAMECMD_STATUS_MISSING;
	}
	return PO_BANK1_FRAMECMD_STATUS_PROVEN;
}

u8 PO_Bank1FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	ptr = PO_Bank1FrameCommandsLookupPointer(matchup, frame_code);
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

u8 PO_Bank1FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size)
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

u8 PO_Bank1FrameCommandsRunTrigger(PO_FrameCommandVM *vm,u8 matchup,u8 frame_code,u8 *ram,u16 ram_size)
{
 return PO_FrameCommandVM_RunBank(vm,ram,ram_size,vm->active?0:PO_Bank1FrameCommandsLookupPointer(matchup,frame_code),kFrameScriptBank,0x8755,0x8C2E,PO_BANK1_FRAMECMD_MAX_TRIGGER_STEPS);
}
