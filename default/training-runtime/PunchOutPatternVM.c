#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutPatternVM.h"
#include "PunchOutGameplayRam.h"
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

static u8 PatternGetStreamLenByAddr(u8 body_bank, u8 matchup, u16 stream_addr)
{
	if(body_bank == 0x05)
	{
		return PO_Bank5PatternGetStreamLenByAddr(matchup, stream_addr);
	}
	if(body_bank == 0x04)
	{
		return PO_Bank4PatternGetStreamLenByAddr(matchup, stream_addr);
	}
	if(body_bank == 0x03)
	{
		return PO_Bank3PatternGetStreamLenByAddr(matchup, stream_addr);
	}
	if(body_bank == 0x02)
	{
		return PO_Bank2PatternGetStreamLenByAddr(matchup, stream_addr);
	}
	if(body_bank == 0x01)
	{
		return PO_Bank1PatternGetStreamLenByAddr(matchup, stream_addr);
	}
	return PO_Bank0PatternGetStreamLenByAddr(matchup, stream_addr);
}

static u8 PatternReadByteByAddr(u8 body_bank, u8 matchup, u16 stream_addr, u8 offset)
{
	if(body_bank == 0x05)
	{
		return PO_Bank5PatternReadByteByAddr(matchup, stream_addr, offset);
	}
	if(body_bank == 0x04)
	{
		return PO_Bank4PatternReadByteByAddr(matchup, stream_addr, offset);
	}
	if(body_bank == 0x03)
	{
		return PO_Bank3PatternReadByteByAddr(matchup, stream_addr, offset);
	}
	if(body_bank == 0x02)
	{
		return PO_Bank2PatternReadByteByAddr(matchup, stream_addr, offset);
	}
	if(body_bank == 0x01)
	{
		return PO_Bank1PatternReadByteByAddr(matchup, stream_addr, offset);
	}
	return PO_Bank0PatternReadByteByAddr(matchup, stream_addr, offset);
}

static u16 PatternGetInitialStreamAddr(u8 body_bank, u8 matchup)
{
	if(body_bank == 0x05)
	{
		return PO_Bank5PatternGetInitialStreamAddr(matchup);
	}
	if(body_bank == 0x04)
	{
		return PO_Bank4PatternGetInitialStreamAddr(matchup);
	}
	if(body_bank == 0x03)
	{
		return PO_Bank3PatternGetInitialStreamAddr(matchup);
	}
	if(body_bank == 0x02)
	{
		return PO_Bank2PatternGetInitialStreamAddr(matchup);
	}
	if(body_bank == 0x01)
	{
		return PO_Bank1PatternGetInitialStreamAddr(matchup);
	}
	return PO_Bank0PatternGetInitialStreamAddr(matchup);
}

static u8 ReadStream(PO_PatternVM *vm, u8 rel)
{
	return PatternReadByteByAddr(vm->body_bank, vm->matchup, vm->stream_addr, (u8)(vm->offset + rel));
}

static void SetLast(PO_PatternVM *vm, u8 result, u8 op, u8 family)
{
	vm->last_result = result;
	vm->last_op = op;
	vm->last_family = family;
	vm->last_stream_addr = (u16)(vm->stream_addr + vm->offset);
}

static u8 TimerByteToDuration(u8 v)
{
	/*
	 * NES $39 is decremented before command dispatch. A command that writes
	 * $39=0 will not dispatch again until the 8-bit timer wraps, effectively
	 * a 256-frame wait. The Uzebox scaffold stores one-byte durations, so use
	 * 255 as the closest nonzero representation instead of the old v6/v7
	 * one-frame approximation.
	 */
	return v == 0 ? PO_PATTERN_VM_LONG_DURATION : v;
}

static u8 BranchCarrySetFromAEAB(u8 mask, u8 rng)
{
	u8 sample;

	/*
	 * Fixed-bank $AEAB leaves carry set for the unconditional $xF case.
	 * Otherwise it compares the low-nibble mask against ($18 & $0F), but
	 * explicitly clears carry on equality. The $B196 1N handler branches when
	 * carry is set, so the effective branch test is:
	 *   mask == $0F || mask > (rng & $0F)
	 */
	if(mask == 0x0F)
	{
		return 1;
	}

	sample = rng & 0x0F;
	if(mask == sample)
	{
		return 0;
	}

	return mask > sample ? 1 : 0;
}

static u8 SelectRandomDelay(u8 a, u8 b, u8 rng)
{
	/* $B215 tests N left by the third ROR, not the unchanged A.
     * The original bit 1 becomes bit 7 of the rotated RNG byte. */
	return (rng & 0x02) != 0 ? a : b;
}

#ifdef __AVR__
#include <avr/pgmspace.h>
/* Codes $95..$9F, two four-bit classes per byte. Rows: banks 1..5,
 * generic nonzero matchup, then the bank-0/unknown-bank Joe fallback.
 * Place this explicit LPM lookup after the drawing code, keeping the shared
 * Mac-row addresses and their tightly packed resident descriptors stable.
 * It is not a legacy array for the SPI table relocation pass. */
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
		if(code == 0x97 || code == 0x98 || code == 0x99 || code == 0x9A || code == 0x9B || code == 0x9C || code == 0x9D)
		{
			return PO_PATTERN_VM_CLASS_ATTACK;
		}
		if(code == 0x95 || code == 0x96)
		{
			return PO_PATTERN_VM_CLASS_OPEN;
		}
		return PO_PATTERN_VM_CLASS_UNKNOWN;
	}
	if(body_bank == 0x04)
	{
		if(code == 0x97 || code == 0x98 || code == 0x99 || code == 0x9A || code == 0x9B)
		{
			return PO_PATTERN_VM_CLASS_ATTACK;
		}
		if(code == 0x95 || code == 0x96)
		{
			return PO_PATTERN_VM_CLASS_OPEN;
		}
		if(code == 0x9C)
		{
			return PO_PATTERN_VM_CLASS_RECOVER;
		}
		return PO_PATTERN_VM_CLASS_UNKNOWN;
	}
	if(body_bank == 0x03)
	{
		/* Bank 3 v33: Bald Bull variants and Mr. Sandman are now ROM-scheduled.
		 * Treat $97/$9A as attack-ish, $99 as tell/counter-star, $98/$95 as recovery/open.
		 * Sandman also emits $9B-$9F, kept conservative as attack/special buckets.
		 */
		if(code == 0x97 || code == 0x9A || code == 0x9B || code == 0x9D || code == 0x9F)
		{
			return PO_PATTERN_VM_CLASS_ATTACK;
		}
		if(code == 0x99)
		{
			return PO_PATTERN_VM_CLASS_TELL;
		}
		if(code == 0x98 || code == 0x9C)
		{
			return PO_PATTERN_VM_CLASS_RECOVER;
		}
		if(code == 0x95 || code == 0x96)
		{
			return PO_PATTERN_VM_CLASS_OPEN;
		}
		return PO_PATTERN_VM_CLASS_UNKNOWN;
	}

	if(body_bank == 0x01)
	{
		/* King Hippo v31: rough classing from observed $B196 emissions.
		 * $99/$9A appear in the short tell/attack stream; $95/$98 are
		 * treated as openings/recovery until the bank-1 frame-command path is decoded.
		 */
		if(code == 0x97 || code == 0x9A)
		{
			return PO_PATTERN_VM_CLASS_ATTACK;
		}
		if(code == 0x99)
		{
			return PO_PATTERN_VM_CLASS_TELL;
		}
		if(code == 0x98)
		{
			return PO_PATTERN_VM_CLASS_RECOVER;
		}
		if(code == 0x95 || code == 0x96)
		{
			return PO_PATTERN_VM_CLASS_OPEN;
		}
		return PO_PATTERN_VM_CLASS_UNKNOWN;
	}

	if(body_bank == 0x02)
	{
		if(code == 0x97 || code == 0x98)
		{
			return PO_PATTERN_VM_CLASS_ATTACK;
		}
		if(code == 0x99)
		{
			return PO_PATTERN_VM_CLASS_TELL;
		}
		if(code == 0x96 || code == 0x95)
		{
			return PO_PATTERN_VM_CLASS_OPEN;
		}
		return PO_PATTERN_VM_CLASS_UNKNOWN;
	}

	if(matchup == 0x00)
	{
		if(code == 0x96)
		{
			return PO_PATTERN_VM_CLASS_ATTACK;
		}
		if(code == 0x95 || code == 0x99)
		{
			return PO_PATTERN_VM_CLASS_TELL;
		}
		return PO_PATTERN_VM_CLASS_OPEN;
	}

	if(code == 0x97 || code == 0x96)
	{
		return PO_PATTERN_VM_CLASS_ATTACK;
	}
	if(code == 0x99)
	{
		return PO_PATTERN_VM_CLASS_TELL;
	}
	if(code == 0x98)
	{
		return PO_PATTERN_VM_CLASS_RECOVER;
	}
	if(code == 0x95)
	{
		return PO_PATTERN_VM_CLASS_OPEN;
	}
	return PO_PATTERN_VM_CLASS_UNKNOWN;
}
#endif

static u8 FinishTimingEvent(PO_PatternVM *vm, u8 result, u8 op, u8 family, u8 timer_byte, u8 frame_code)
{
	SetLast(vm, result, op, family);
	vm->last_duration = TimerByteToDuration(timer_byte);
	vm->last_frame_code = frame_code;
	vm->last_class = ClassFromFrameCode(vm->body_bank, vm->matchup, frame_code);
	return vm->last_result;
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
	vm->last_stream_addr = vm->stream_addr;
	vm->last_family = PO_PATTERN_VM_FAMILY_NONE;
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
	vm->last_stream_addr = stream_addr;
	vm->last_family = PO_PATTERN_VM_FAMILY_NONE;
}

u8 PO_PatternVM_RunUntilEvent(PO_PatternVM *vm, u8 *ram, u16 ram_size, u8 rng)
{
	u8 i;
	u8 op;
	u8 lo;
	u8 hi;
	u8 arg0;
	u8 arg1;
	u8 arg2;
	u8 dst_lo;
	u8 dst_hi;
	u8 count;
	u8 n;
	u16 dst;

	if(vm->enabled == 0)
	{
		vm->last_result = PO_PATTERN_VM_RESULT_IDLE;
		return vm->last_result;
	}

	for(i = 0; i < PO_PATTERN_VM_MAX_COMMANDS; i++)
	{
		op = ReadStream(vm, 0);
		lo = op & 0x0F;
		hi = op >> 4;
		vm->last_arg0 = 0;
		vm->last_arg1 = 0;
		vm->last_branch = 0;
		vm->last_duration = 1;
		vm->last_frame_code = vm->frame_code_90;
		vm->last_class = ClassFromFrameCode(vm->body_bank, vm->matchup, vm->frame_code_90);
		vm->last_family = PO_PATTERN_VM_FAMILY_UNKNOWN;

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
				vm->latch_92 = 1;
				WriteRam(ram, ram_size, 0x0092, vm->latch_92);
				vm->last_arg0 = arg0;
				vm->offset += 2;
				return FinishTimingEvent(vm, PO_PATTERN_VM_RESULT_FRAME_CODE, op,
					PO_PATTERN_VM_FAMILY_0N_FRAME, vm->delay_39, vm->frame_code_90);
			}

			if(hi == 1)
			{
				arg0 = ReadStream(vm, 1);
				vm->last_arg0 = arg0;
				vm->last_branch = arg0;
				/* $AEAB leaves unconditional branches alone; other branches
                 * consume $18 before the next command reads it. */
                if(BranchCarrySetFromAEAB(lo, lo==15?0:PO_GameplayRam_Random(ram,ram_size,0)) != 0)
				{
					vm->offset = arg0;
				}
				else
				{
					vm->offset += 2;
				}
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
				vm->latch_92 = 1;
				WriteRam(ram, ram_size, 0x0092, vm->latch_92);
				vm->last_arg0 = arg0;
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
				vm->last_arg0 = arg0;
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
				vm->last_arg0 = arg0;
				vm->last_arg1 = arg1;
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
			vm->last_arg0 = dst_lo;
			vm->last_arg1 = dst_hi;
			for(n = 0; n < count; n++)
			{
				WriteRam(ram, ram_size, (u16)(dst + n), ReadStream(vm, (u8)(3 + n)));
			}
			vm->offset += (u8)(3 + count);
			SetLast(vm, PO_PATTERN_VM_RESULT_WRITE_ABS, op, PO_PATTERN_VM_FAMILY_9E_WRITE);
			continue;
		}

		if(op == 0xF0)
		{
			vm->last_arg0 = ReadRam(ram, ram_size, 0x0584);
			vm->offset++;
			SetLast(vm, PO_PATTERN_VM_RESULT_RESELECT, op, PO_PATTERN_VM_FAMILY_F0_RESEL);
			return vm->last_result;
		}

		if(op == 0xF1)
		{
			vm->flags_36 = (u8)(ReadRam(ram, ram_size, 0x0036) & 0x7F);
			WriteRam(ram, ram_size, 0x0036, vm->flags_36);
			vm->offset++;
			SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_F1_UNLOCK);
			continue;
		}

		if(op == 0xF2)
		{
			arg0 = ReadStream(vm, 1);
			arg1 = ReadStream(vm, 2);
			arg2 = ReadStream(vm, 3);
			vm->last_arg0 = arg0;
			vm->last_arg1 = arg1;
			vm->last_branch = arg2;
			if(ReadRam(ram, ram_size, arg0) == arg1)
			{
				vm->offset = arg2;
			}
			else
			{
				vm->offset += 4;
			}
			SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_F2_CMPBR);
			continue;
		}

		if(op == 0xF3)
		{
			arg0 = ReadStream(vm, 1);
			vm->loop_3d = arg0;
			WriteRam(ram, ram_size, 0x003D, vm->loop_3d);
			vm->last_arg0 = arg0;
			vm->offset += 2;
			SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_F3_LOOPSET);
			continue;
		}

		if(op == 0xF4)
		{
			arg0 = ReadStream(vm, 1);
			vm->last_arg0 = arg0;
			vm->last_branch = arg0;
			vm->loop_3d--;
			WriteRam(ram, ram_size, 0x003D, vm->loop_3d);
			if(vm->loop_3d != 0)
			{
				vm->offset = arg0;
			}
			else
			{
				vm->offset += 2;
			}
			SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_F4_LOOPBR);
			continue;
		}

		vm->offset++;
		SetLast(vm, PO_PATTERN_VM_RESULT_BRANCH, op, PO_PATTERN_VM_FAMILY_UNKNOWN);
	}

	vm->last_result = PO_PATTERN_VM_RESULT_LIMIT;
	return vm->last_result;
}


u8 PO_PatternVM_Frame(PO_PatternVM *vm, u8 *ram, u16 ram_size, u8 rng)
{
	if(vm->enabled == 0)
	{
		vm->last_result = PO_PATTERN_VM_RESULT_IDLE;
		return vm->last_result;
	}

	/*
	 * Fixed-bank $B196 is normally reached after $39 is decremented.
	 * Only a decrement to zero dispatches the next stream command. If $39 is
	 * already zero, the 8-bit decrement wraps to $FF and waits almost a full
	 * second. This is why v8's event-duration model was still too coarse.
	 */
	vm->delay_39--;
	WriteRam(ram, ram_size, 0x0039, vm->delay_39);
	if(vm->delay_39 != 0)
	{
		SetLast(vm, PO_PATTERN_VM_RESULT_WAIT, vm->last_op, vm->last_family);
		vm->last_duration = vm->delay_39;
		vm->last_frame_code = vm->frame_code_90;
		vm->last_class = ClassFromFrameCode(vm->body_bank, vm->matchup, vm->frame_code_90);
		return vm->last_result;
	}

	return PO_PatternVM_RunUntilEvent(vm, ram, ram_size, rng);
}
