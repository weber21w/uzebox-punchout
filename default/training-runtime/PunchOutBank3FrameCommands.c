#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include <string.h>
#include "PunchOutBank3FrameCommands.h"

/* Generated from local Rev-A ROM by tools/generate_bank3_framecmd_data.py. */

#define kBULL_DEMOLoFrameCmdPtrs (*(const u16 (*)[64])0x2ebd)

#define kBULL_DEMOHiFrameCmdPtrs (*(const u16 (*)[64])0x2e3d)

#define kSANDMANLoFrameCmdPtrs (*(const u16 (*)[64])0x2dbd)

#define kSANDMANHiFrameCmdPtrs (*(const u16 (*)[64])0x2d3d)

#define kBULL2LoFrameCmdPtrs (*(const u16 (*)[64])0x2cbd)

#define kBULL2HiFrameCmdPtrs (*(const u16 (*)[64])0x2c3d)

#define kBULL1LoFrameCmdPtrs (*(const u16 (*)[64])0x2bbd)

#define kBULL1HiFrameCmdPtrs (*(const u16 (*)[64])0x2b3d)





















































#define kBULL_DEMOProvenFrameCodes (*(const u8 (*)[10/sizeof(u8)])0x2b33)

#define kSANDMANProvenFrameCodes (*(const u8 (*)[15/sizeof(u8)])0x2b24)

#define kBULL2ProvenFrameCodes (*(const u8 (*)[10/sizeof(u8)])0x2b1a)

#define kBULL1ProvenFrameCodes (*(const u8 (*)[12/sizeof(u8)])0x2b0e)





static const u16 *GetTable(u8 matchup, u8 high_table)
{
	switch(matchup)
	{
		case 0x10: return high_table != 0 ? kSANDMANHiFrameCmdPtrs : kSANDMANLoFrameCmdPtrs;
		case 0x20: return high_table != 0 ? kBULL2HiFrameCmdPtrs : kBULL2LoFrameCmdPtrs;
		case 0x30: return high_table != 0 ? kBULL1HiFrameCmdPtrs : kBULL1LoFrameCmdPtrs;
		case 0x00:
		default: return high_table != 0 ? kBULL_DEMOHiFrameCmdPtrs : kBULL_DEMOLoFrameCmdPtrs;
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
		case 0x10:
			*count = (u8)(sizeof(kSANDMANProvenFrameCodes) / sizeof(kSANDMANProvenFrameCodes[0]));
			return kSANDMANProvenFrameCodes;
		case 0x20:
			*count = (u8)(sizeof(kBULL2ProvenFrameCodes) / sizeof(kBULL2ProvenFrameCodes[0]));
			return kBULL2ProvenFrameCodes;
		case 0x30:
			*count = (u8)(sizeof(kBULL1ProvenFrameCodes) / sizeof(kBULL1ProvenFrameCodes[0]));
			return kBULL1ProvenFrameCodes;
		case 0x00:
		default:
			*count = (u8)(sizeof(kBULL_DEMOProvenFrameCodes) / sizeof(kBULL_DEMOProvenFrameCodes[0]));
			return kBULL_DEMOProvenFrameCodes;
	}
}

u8 PO_Bank3FrameCommandsHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x03)
	{
		return 0;
	}
	return matchup == 0x00 || matchup == 0x10 || matchup == 0x20 || matchup == 0x30 ? 1 : 0;
}

u8 PO_Bank3FrameCommandsIsProvenCode(u8 matchup, u8 frame_code)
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

u16 PO_Bank3FrameCommandsLookupPointer(u8 matchup, u8 frame_code)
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
#define kFrameScriptBank (*(const u8 (*)[2597/sizeof(u8)])0x20e9)

static u8 ResolveStream(u16 addr, const u8 **data, u8 *len)
{
    if(addr < 0x8DD2 || addr >= 0x97F7) return 0;
    *data = kFrameScriptBank + (addr - 0x8DD2);
    *len = addr <= 0x96F8 ? 255 : (u8)(0x97F7 - addr);
    return 1;
}

u8 PO_Bank3FrameCommandsPointerStatus(u8 matchup, u8 frame_code)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	if(frame_code == 0)
	{
		return PO_BANK3_FRAMECMD_STATUS_NONE;
	}
	ptr = PO_Bank3FrameCommandsLookupPointer(matchup, frame_code);
	if(PO_Bank3FrameCommandsIsProvenCode(matchup, frame_code) == 0)
	{
		return PO_BANK3_FRAMECMD_STATUS_UNPROVEN;
	}
	if(ptr == 0 || ResolveStream(ptr, &data, &len) == 0)
	{
		return PO_BANK3_FRAMECMD_STATUS_MISSING;
	}
	return PO_BANK3_FRAMECMD_STATUS_PROVEN;
}

u8 PO_Bank3FrameCommandsLoadForFrameCode(PO_FrameCommandVM *vm, u8 matchup, u8 frame_code, u8 *ram, u16 ram_size)
{
	u16 ptr;
	const u8 *data;
	u8 len;

	ptr = PO_Bank3FrameCommandsLookupPointer(matchup, frame_code);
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

u8 PO_Bank3FrameCommandsResolvePending(PO_FrameCommandVM *vm, u8 matchup, u8 *ram, u16 ram_size)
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

u8 PO_Bank3FrameCommandsRunTrigger(PO_FrameCommandVM *vm,u8 matchup,u8 frame_code,u8 *ram,u16 ram_size)
{
 return PO_FrameCommandVM_RunBank(vm,ram,ram_size,vm->active?0:PO_Bank3FrameCommandsLookupPointer(matchup,frame_code),kFrameScriptBank,0x8DD2,0x97F7,PO_BANK3_FRAMECMD_MAX_TRIGGER_STEPS);
}
