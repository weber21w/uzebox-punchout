#include "PlayableStorage.h"
#include <string.h>
#include <avr/pgmspace.h>
#include "PunchOutPatternVM.h"
#include "PunchOutGameplayRam.h"

#define PO_RamRead8(po,a) PO_PackedRead((po)->ram,(a))
#define PO_RamWrite8(po,a,v) PO_PackedWrite((po)->ram,(a),(v))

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

typedef struct { u8 bank; u16 lo, hi, pool; } PO_PatRange;
static const PO_PatRange po_pat_ranges[12] PROGMEM = {
	{ 0, 0x9473, 0x9539, 0x0d62 }, { 0, 0x9782, 0x9851, 0x0c93 },
	{ 1, 0x8D58, 0x8E44, 0x144c },
	{ 2, 0x93A8, 0x9448, 0x2049 }, { 2, 0x952D, 0x95C8, 0x1fae },
	{ 3, 0x9C46, 0x9D62, 0x3121 }, { 3, 0x9E53, 0x9F37, 0x303d },
	{ 4, 0x99B4, 0x9A8A, 0x3edb }, { 4, 0x9B86, 0x9C36, 0x3e2b },
	{ 5, 0x99A1, 0x9A43, 0x4f81 }, { 5, 0x9A84, 0x9B04, 0x4f01 }, { 5, 0x9D71, 0x9E8A, 0x4de8 },
};

const u8 * __attribute__((noinline)) PO_PatternStreamPtr(u8 bank, u16 a)
{
	if(bank > 5) bank = 0;
	for(u8 i = 0; i < 12; ++i)
	{
		if(pgm_read_byte(&po_pat_ranges[i].bank) == bank)
		{
			u16 lo = pgm_read_word(&po_pat_ranges[i].lo);
			u16 hi = pgm_read_word(&po_pat_ranges[i].hi);
			if(a >= lo && a < hi)
				return (const u8 *)(uintptr_t)(pgm_read_word(&po_pat_ranges[i].pool) + (a - lo));
		}
	}
	return 0;
}

static u8 PatternGetStreamLenByAddr(u8 body_bank, u8 matchup, u16 stream_addr)
{
	(void)matchup;
	return PO_PatternStreamPtr(body_bank, stream_addr) ? 128 : 0;
}

static u8 __attribute__((noinline)) PatternReadByteByAddr(u8 body_bank, u16 stream_addr, u8 offset)
{
	const u8 *p = PO_PatternStreamPtr(body_bank, (u16)(stream_addr + offset));
	return p ? PO_TableByte(p) : 0;
}

typedef struct { u8 key; u16 addr; } PO_PatInit;
static const PO_PatInit po_pat_init[14] PROGMEM = {
	{ 0x00, 0x9473 }, { 0x10, 0x9782 }, { 0x20, 0x97A2 },
	{ 0x01, 0x8D58 },
	{ 0x02, 0x93AF }, { 0x12, 0x952D },
	{ 0x03, 0x9C46 }, { 0x13, 0x9E53 }, { 0x23, 0x9C9F }, { 0x33, 0x9C5B },
	{ 0x14, 0x9B86 }, { 0x34, 0x99B4 },
	{ 0x25, 0x9DD2 }, { 0x35, 0x9D8C },
};

static u16 PatternGetInitialStreamAddr(u8 body_bank, u8 matchup)
{
	if(body_bank > 5) body_bank = 0;
	if(body_bank == 5 && matchup == 0x40) return 0x99A1;
	u8 key = (u8)(matchup | body_bank);
	for(u8 i = 0; i < 14; ++i)
	{
		if(pgm_read_byte(&po_pat_init[i].key) == key)
			return pgm_read_word(&po_pat_init[i].addr);
	}
	if(body_bank == 0) return 0x9473;
	if(body_bank == 1) return 0x8D58;
	if(body_bank == 2) return 0x93AF;
	return 0;
}

static u8 ReadStream(PO_PatternVM *vm, u8 rel)
{
	return PatternReadByteByAddr(vm->body_bank, vm->stream_addr, (u8)(vm->offset + rel));
}

static void SetLast(PO_PatternVM *vm, u8 result, u8 op, u8 family)
{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_result = result;
	vm->last_op = op;
	vm->last_family = family;
	vm->last_stream_addr = (u16)(vm->stream_addr + vm->offset);
#else
	(void)vm; (void)result; (void)op; (void)family;
#endif
}

static u8 TimerByteToDuration(u8 v)
{
	return v == 0 ? PO_PATTERN_VM_LONG_DURATION : v;
}

static u8 BranchCarrySetFromAEAB(u8 mask, u8 rng)
{
	u8 sample;
	if(mask == 0x0F) return 1;
	sample = rng & 0x0F;
	if(mask == sample) return 0;
	return mask > sample ? 1 : 0;
}

static u8 SelectRandomDelay(u8 a, u8 b, u8 rng)
{
	return (rng & 0x02) != 0 ? a : b;
}

#ifdef __AVR__
static const u8 po_pattern_classes[42] __attribute__((section(".text.po_pattern_classes")))={
    68,49,18,0,0,0,
    68,17,2,0,0,0,
    68,49,18,49,1,1,
    68,17,17,49,0,0,
    68,17,17,17,1,0,
    20,49,2,0,0,0,
    18,68,66,68,68,4
};
static u8 ClassFromFrameCode(u8 body_bank,u8 matchup,u8 code){
    u8 result;
    __asm__(
        "subi %[bank],1\n\tcpi %[bank],5\n\tbrlo 1f\n\t"
        "ldi %[bank],5\n\ttst %[match]\n\tbrne 1f\n\tldi %[bank],6\n\t"
        "1: ldi %[out],0\n\tsubi %[code],0x95\n\tcpi %[code],11\n\tbrlo 2f\n\t"
        "cpi %[bank],6\n\tbrne 4f\n\tldi %[out],4\n\trjmp 4f\n\t"
        "2: ldi r30,6\n\tmul %[bank],r30\n\tmovw r30,r0\n\tclr r1\n\t"
        "bst %[code],0\n\tlsr %[code]\n\tadd r30,%[code]\n\tadc r31,r1\n\t"
        "subi r30,lo8(-(%[table]))\n\tsbci r31,hi8(-(%[table]))\n\t"
        "lpm %[out],Z\n\tbrtc 3f\n\tswap %[out]\n\t3: andi %[out],15\n\t4:"
        : [bank] "+&d"(body_bank),[code] "+&d"(code),[out] "=&d"(result)
        : [match] "r"(matchup),[table] "i"(po_pattern_classes)
        : "r0","r1","r30","r31","cc");
    return result;
}
#else
static u8 ClassFromFrameCode(u8 body_bank, u8 matchup, u8 code)
{
	if(body_bank == 0x05)
	{
		if(code >= 0x97 && code <= 0x9D) return PO_PATTERN_VM_CLASS_ATTACK;
		if(code == 0x95 || code == 0x96) return PO_PATTERN_VM_CLASS_OPEN;
		return PO_PATTERN_VM_CLASS_UNKNOWN;
	}
	if(body_bank == 0x04)
	{
		if(code >= 0x97 && code <= 0x9B) return PO_PATTERN_VM_CLASS_ATTACK;
		if(code == 0x95 || code == 0x96) return PO_PATTERN_VM_CLASS_OPEN;
		if(code == 0x9C) return PO_PATTERN_VM_CLASS_RECOVER;
		return PO_PATTERN_VM_CLASS_UNKNOWN;
	}
	if(body_bank == 0x03)
	{
		if(code == 0x97 || code == 0x9A || code == 0x9B || code == 0x9D || code == 0x9F) return PO_PATTERN_VM_CLASS_ATTACK;
		if(code == 0x99) return PO_PATTERN_VM_CLASS_TELL;
		if(code == 0x98 || code == 0x9C) return PO_PATTERN_VM_CLASS_RECOVER;
		if(code == 0x95 || code == 0x96) return PO_PATTERN_VM_CLASS_OPEN;
		return PO_PATTERN_VM_CLASS_UNKNOWN;
	}
	if(body_bank == 0x01)
	{
		if(code == 0x97 || code == 0x9A) return PO_PATTERN_VM_CLASS_ATTACK;
		if(code == 0x99) return PO_PATTERN_VM_CLASS_TELL;
		if(code == 0x98) return PO_PATTERN_VM_CLASS_RECOVER;
		if(code == 0x95 || code == 0x96) return PO_PATTERN_VM_CLASS_OPEN;
		return PO_PATTERN_VM_CLASS_UNKNOWN;
	}
	if(body_bank == 0x02)
	{
		if(code == 0x97 || code == 0x98) return PO_PATTERN_VM_CLASS_ATTACK;
		if(code == 0x99) return PO_PATTERN_VM_CLASS_TELL;
		if(code == 0x96 || code == 0x95) return PO_PATTERN_VM_CLASS_OPEN;
		return PO_PATTERN_VM_CLASS_UNKNOWN;
	}
	if(matchup == 0x00)
	{
		if(code == 0x96) return PO_PATTERN_VM_CLASS_ATTACK;
		if(code == 0x95 || code == 0x99) return PO_PATTERN_VM_CLASS_TELL;
		return PO_PATTERN_VM_CLASS_OPEN;
	}
	if(code == 0x97 || code == 0x96) return PO_PATTERN_VM_CLASS_ATTACK;
	if(code == 0x99) return PO_PATTERN_VM_CLASS_TELL;
	if(code == 0x98) return PO_PATTERN_VM_CLASS_RECOVER;
	if(code == 0x95) return PO_PATTERN_VM_CLASS_OPEN;
	return PO_PATTERN_VM_CLASS_UNKNOWN;
}
#endif

static u8 FinishTimingEvent(PO_PatternVM *vm, u8 result, u8 op, u8 family, u8 timer_byte, u8 frame_code)
{
	SetLast(vm, result, op, family);
	vm->last_duration = TimerByteToDuration(timer_byte);
	vm->last_frame_code = frame_code;
	vm->last_class = ClassFromFrameCode(vm->body_bank, vm->matchup, frame_code);
	return result;
}

void PO_PatternVM_Clear(PO_PatternVM *vm)
{
	memset(vm, 0, sizeof(PO_PatternVM));
}

void PO_PatternVM_ResetForBank(PO_PatternVM *vm, u8 body_bank, u8 matchup)
{
	PO_PatternVM_Clear(vm);
	vm->enabled = 1;
	vm->body_bank = body_bank;
	vm->matchup = matchup;
	vm->slot = 0;
	vm->stream_addr = PatternGetInitialStreamAddr(body_bank, matchup);
	vm->offset = 0;
	vm->delay_39 = 1;
	vm->frame_code_90 = 0;
	vm->latch_92 = 0;
	vm->flags_36 = 0;
	vm->loop_3d = 0;
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_stream_addr = vm->stream_addr;
	vm->last_family = PO_PATTERN_VM_FAMILY_NONE;
#endif
}

void PO_PatternVM_Reset(PO_PatternVM *vm, u8 matchup)
{
	PO_PatternVM_ResetForBank(vm, 0x00, matchup);
}

void PO_PatternVM_SelectStream(PO_PatternVM *vm, u16 stream_addr)
{
	vm->stream_addr = stream_addr;
	vm->offset = 0;
	vm->delay_39 = 1;
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_stream_addr = stream_addr;
	vm->last_family = PO_PATTERN_VM_FAMILY_NONE;
#endif
}

u8 PO_PatternVM_RunUntilEvent(PO_PatternVM *vm, u8 *ram, u16 ram_size, u8 rng)
{
	u8 i, op, lo, hi, arg0, arg1, arg2, dst_lo, dst_hi, count, n;
	u16 dst;
	(void)rng;

	if(vm->enabled == 0)
	{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_PATTERN_VM_RESULT_IDLE;
#endif
		return PO_PATTERN_VM_RESULT_IDLE;
	}

	for(i = 0; i < PO_PATTERN_VM_MAX_COMMANDS; i++)
	{
		op = ReadStream(vm, 0);
		lo = op & 0x0F;
		hi = op >> 4;
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_arg0 = 0;
		vm->last_arg1 = 0;
		vm->last_branch = 0;
		vm->last_duration = 1;
		vm->last_frame_code = vm->frame_code_90;
		vm->last_class = ClassFromFrameCode(vm->body_bank, vm->matchup, vm->frame_code_90);
		vm->last_family = PO_PATTERN_VM_FAMILY_UNKNOWN;
#endif

		if(op == 0 || vm->offset >= PatternGetStreamLenByAddr(vm->body_bank, vm->matchup, vm->stream_addr))
		{
			vm->offset = 0;
			SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_NONE);
			continue;
		}

		if(op < 0x80)
		{
			if(hi == 0)
			{
				arg0 = ReadStream(vm, 1);
				vm->delay_39 = lo;
				vm->frame_code_90 = arg0;
				WriteRam(ram, ram_size, 0x0039, vm->delay_39);
				WriteRam(ram, ram_size, 0x0090, vm->frame_code_90);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
				vm->latch_92 = 1;
#endif
				WriteRam(ram, ram_size, 0x0092, 1);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
				vm->last_arg0 = arg0;
#endif
				vm->offset += 2;
				return FinishTimingEvent(vm, PO_PATTERN_VM_RESULT_FRAME_CODE, op,
					PO_PATTERN_VM_FAMILY_0N_FRAME, vm->delay_39, vm->frame_code_90);
			}

			if(hi == 1)
			{
				arg0 = ReadStream(vm, 1);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
				vm->last_arg0 = arg0;
				vm->last_branch = arg0;
#endif
				if(BranchCarrySetFromAEAB(lo, lo==15?0:PO_GameplayRam_Random(ram,ram_size,0)) != 0)
					vm->offset = arg0;
				else
					vm->offset += 2;
				SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_1N_BRANCH);
				continue;
			}

			if(hi == 2)
			{
				arg0 = ReadStream(vm, (u8)(1 + (PO_GameplayRam_Random(ram,ram_size,0) & 7)));
				vm->delay_39 = lo;
				vm->frame_code_90 = arg0;
				WriteRam(ram, ram_size, 0x0039, vm->delay_39);
				WriteRam(ram, ram_size, 0x0090, vm->frame_code_90);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
				vm->latch_92 = 1;
#endif
				WriteRam(ram, ram_size, 0x0092, 1);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
				vm->last_arg0 = arg0;
#endif
				vm->offset += 9;
				return FinishTimingEvent(vm, PO_PATTERN_VM_RESULT_FRAME_CODE, op,
					PO_PATTERN_VM_FAMILY_2N_RANDOM, vm->delay_39, vm->frame_code_90);
			}

			vm->offset++;
			SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_UNKNOWN);
			continue;
		}

		if(op < 0x90)
		{
			if(lo == 0)
			{
				arg0 = ReadStream(vm, 1);
				vm->delay_39 = arg0;
				WriteRam(ram, ram_size, 0x0039, vm->delay_39);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
				vm->last_arg0 = arg0;
#endif
				vm->offset += 2;
				return FinishTimingEvent(vm, PO_PATTERN_VM_RESULT_DELAY, op,
					PO_PATTERN_VM_FAMILY_80_DELAY, vm->delay_39, vm->frame_code_90);
			}

			if(lo == 1)
			{
				arg0 = ReadStream(vm, 1);
				arg1 = ReadStream(vm, 2);
				vm->delay_39 = SelectRandomDelay(arg0, arg1, PO_GameplayRam_Random(ram,ram_size,1));
				WriteRam(ram, ram_size, 0x0039, vm->delay_39);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
				vm->last_arg0 = arg0;
				vm->last_arg1 = arg1;
#endif
				vm->offset += 3;
				return FinishTimingEvent(vm, PO_PATTERN_VM_RESULT_DELAY, op,
					PO_PATTERN_VM_FAMILY_81_RANDDEL, vm->delay_39, vm->frame_code_90);
			}

			vm->delay_39 = (u8)(lo << 2);
			WriteRam(ram, ram_size, 0x0039, vm->delay_39);
			vm->offset++;
			return FinishTimingEvent(vm, PO_PATTERN_VM_RESULT_DELAY, op,
				PO_PATTERN_VM_FAMILY_8N_DELAY, vm->delay_39, vm->frame_code_90);
		}

		if(op < 0xF0)
		{
			count = lo;
			dst_lo = ReadStream(vm, 1);
			dst_hi = ReadStream(vm, 2);
			dst = (u16)dst_lo | ((u16)dst_hi << 8);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
			vm->last_arg0 = dst_lo;
			vm->last_arg1 = dst_hi;
#endif
			for(n = 0; n < count; n++)
				WriteRam(ram, ram_size, (u16)(dst + n), ReadStream(vm, (u8)(3 + n)));
			vm->offset += (u8)(3 + count);
			SetLast(vm, PO_PATTERN_VM_RESULT_WRITE_ABS, op, PO_PATTERN_VM_FAMILY_9E_WRITE);
			continue;
		}

		if(op == 0xF0)
		{
			vm->last_arg0 = ReadRam(ram, ram_size, 0x0584);
			vm->offset++;
			SetLast(vm, PO_PATTERN_VM_RESULT_RESELECT, op, PO_PATTERN_VM_FAMILY_F0_RESEL);
			return PO_PATTERN_VM_RESULT_RESELECT;
		}

		if(op == 0xF1)
		{
			u8 f36 = (u8)(ReadRam(ram, ram_size, 0x0036) & 0x7F);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
			vm->flags_36 = f36;
#endif
			WriteRam(ram, ram_size, 0x0036, f36);
			vm->offset++;
			SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_F1_UNLOCK);
			continue;
		}

		if(op == 0xF2)
		{
			arg0 = ReadStream(vm, 1);
			arg1 = ReadStream(vm, 2);
			arg2 = ReadStream(vm, 3);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
			vm->last_arg0 = arg0;
			vm->last_arg1 = arg1;
			vm->last_branch = arg2;
#endif
			if(ReadRam(ram, ram_size, arg0) == arg1)
				vm->offset = arg2;
			else
				vm->offset += 4;
			SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_F2_CMPBR);
			continue;
		}

		if(op == 0xF3)
		{
			arg0 = ReadStream(vm, 1);
			vm->loop_3d = arg0;
			WriteRam(ram, ram_size, 0x003D, vm->loop_3d);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
			vm->last_arg0 = arg0;
#endif
			vm->offset += 2;
			SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_F3_LOOPSET);
			continue;
		}

		if(op == 0xF4)
		{
			arg0 = ReadStream(vm, 1);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
			vm->last_arg0 = arg0;
			vm->last_branch = arg0;
#endif
			vm->loop_3d--;
			WriteRam(ram, ram_size, 0x003D, vm->loop_3d);
			if(vm->loop_3d != 0)
				vm->offset = arg0;
			else
				vm->offset += 2;
			SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_F4_LOOPBR);
			continue;
		}

		vm->offset++;
		SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_UNKNOWN);
	}

#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_result = PO_PATTERN_VM_RESULT_LIMIT;
#endif
	return PO_PATTERN_VM_RESULT_LIMIT;
}

u8 PO_PatternVM_Frame(PO_PatternVM *vm, u8 *ram, u16 ram_size, u8 rng)
{
	if(vm->enabled == 0)
	{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_PATTERN_VM_RESULT_IDLE;
#endif
		return PO_PATTERN_VM_RESULT_IDLE;
	}

	vm->delay_39--;
	WriteRam(ram, ram_size, 0x0039, vm->delay_39);
	if(vm->delay_39 != 0)
	{
		SetLast(vm, PO_PATTERN_VM_RESULT_WAIT, vm->last_op, vm->last_family);
		vm->last_duration = vm->delay_39;
		vm->last_frame_code = vm->frame_code_90;
		vm->last_class = ClassFromFrameCode(vm->body_bank, vm->matchup, vm->frame_code_90);
		return PO_PATTERN_VM_RESULT_WAIT;
	}

	return PO_PatternVM_RunUntilEvent(vm, ram, ram_size, rng);
}
