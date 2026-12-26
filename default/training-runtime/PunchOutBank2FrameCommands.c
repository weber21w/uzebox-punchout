#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutBank2FrameCommands.h"

/*
 * Generated from local Rev-A ROM by tools/generate_bank2_framecmd_data.py.
 *
 * v27 adds conservative $C550 frame-command bindings for bank 2.
 * Proven codes come from common contact/frame-path entries plus bank-2
 * $B196 stream emissions after $C4E7 clears bit7.
 */

#define kKAISERLoFrameCmdPtrs (*(const u16 (*)[64])0x1eae)

#define kKAISERHiFrameCmdPtrs (*(const u16 (*)[64])0x1e2e)

#define kTIGERLoFrameCmdPtrs (*(const u16 (*)[64])0x1dae)

#define kTIGERHiFrameCmdPtrs (*(const u16 (*)[64])0x1d2e)

























#define kKAISERProvenFrameCodes (*(const u8 (*)[7/sizeof(u8)])0x1d27)

#define kTIGERProvenFrameCodes (*(const u8 (*)[9/sizeof(u8)])0x1d1e)





static const u16 *GetTable(u8 matchup, u8 high_table)
{
	if(matchup == 0x10)
	{
		return high_table != 0 ? kTIGERHiFrameCmdPtrs : kTIGERLoFrameCmdPtrs;
	}
	return high_table != 0 ? kKAISERHiFrameCmdPtrs : kKAISERLoFrameCmdPtrs;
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
		*count = (u8)(sizeof(kTIGERProvenFrameCodes) / sizeof(kTIGERProvenFrameCodes[0]));
		return kTIGERProvenFrameCodes;
	}
	*count = (u8)(sizeof(kKAISERProvenFrameCodes) / sizeof(kKAISERProvenFrameCodes[0]));
	return kKAISERProvenFrameCodes;
}

u8 PO_Bank2FrameCommandsHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x02)
	{
		return 0;
	}
	return matchup == 0x00 || matchup == 0x10 ? 1 : 0;
}

u8 PO_Bank2FrameCommandsIsProvenCode(u8 matchup, u8 frame_code)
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

u16 PO_Bank2FrameCommandsLookupPointer(u8 matchup, u8 frame_code)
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
#define kFrameScriptBank (*(const u8 (*)[2022/sizeof(u8)])0x1538)

static u8 ResolveStream(u16 addr, const u8 **data, u8 *len)
{
    if(addr < 0x8A3D || addr >= 0x9223) return 0;
    *data = kFrameScriptBank + (addr - 0x8A3D);
    *len = addr <= 0x9124 ? 255 : (u8)(0x9223 - addr);
    return 1;
}

u8 PO_Bank2FrameCommandsPointerStatus(u8 matchup, u8 frame_code)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	if(frame_code == 0)
	{
		return PO_BANK2_FRAMECMD_STATUS_NONE;
	}
	ptr = PO_Bank2FrameCommandsLookupPointer(matchup, frame_code);
	if(PO_Bank2FrameCommandsIsProvenCode(matchup, frame_code) == 0)
	{
		return PO_BANK2_FRAMECMD_STATUS_UNPROVEN;
	}
	if(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)
	{
		return PO_BANK2_FRAMECMD_STATUS_MISSING;
	}
	return PO_BANK2_FRAMECMD_STATUS_PROVEN;
}

u8 PO_Bank2FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	ptr = PO_Bank2FrameCommandsLookupPointer(matchup, frame_code);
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

u8 PO_Bank2FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size)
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

u8 PO_Bank2FrameCommandsRunTrigger(PO_FrameCommandVM *vm,u8 matchup,u8 frame_code,u8 *ram,u16 ram_size)
{
 return PO_FrameCommandVM_RunBank(vm,ram,ram_size,vm->active?0:PO_Bank2FrameCommandsLookupPointer(matchup,frame_code),kFrameScriptBank,0x8A3D,0x9223,PO_BANK2_FRAMECMD_MAX_TRIGGER_STEPS);
}
