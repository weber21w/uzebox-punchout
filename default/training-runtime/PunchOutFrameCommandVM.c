#include "PlayableStorage.h"
#include <string.h>
#include <avr/pgmspace.h>
#include "PunchOutFrameCommandVM.h"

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

static u8 StreamRead(PO_FrameCommandVM *vm, u8 pc)
{
	if(vm->stream == 0 || pc >= vm->stream_len)
	{
		return 0;
	}
	return PO_TableByte(&vm->stream[pc]);
}

static u8 BranchCarryLikeAEAB(u8 *ram, u16 ram_size, u8 condition)
{
    u8 rng = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_18);
    if(condition == 0x0F) return 1;
    /* $AEAB compares against the original low nibble. $AEF1 rotates the
     * memory byte three times through cleared carry, leaving A unchanged. */
    WriteRam(ram, ram_size, PO_FRAMECMD_RAM_18, (rng >> 3) | ((rng & 3) << 6));
    return condition > (rng & 0x0F);
}

static u8 MoveToward(u8 current, u8 target, u8 step)
{
	u8 delta;

	if(current == target)
	{
		return current;
	}

	if(step == 0)
	{
		step = 1;
	}

	if(current < target)
	{
		delta = (u8)(target - current);
		if(delta < step)
		{
			step = delta;
		}
		return (u8)(current + step);
	}

	delta = (u8)(current - target);
	if(delta < step)
	{
		step = delta;
	}
	return (u8)(current - step);
}

void PO_FrameCommandVM_Capture(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size)
{
#if !defined(PO_ATLAS_RENDERER) || !PO_ATLAS_RENDERER

	vm->last_92 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_92);
	vm->last_a0 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_A0);
	vm->last_a1 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_A1);
	vm->last_b0 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_B0);
	vm->last_b1 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_B1);
	vm->last_ac = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_AC);
	vm->last_50 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_50);
	vm->last_d2 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_D2);
	vm->last_05b8 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_05B8);
	vm->last_05b9 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_05B9);
	vm->last_05ba = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_05BA);
	vm->last_05bb = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_05BB);
	vm->last_05bc = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_05BC);
	vm->last_10 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_10);
	vm->last_4a = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_4A);
	vm->last_52 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_52);
	vm->last_53 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_53);
	vm->last_5a = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_5A);
	vm->last_80 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_80);
	vm->last_91 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_91);
	vm->last_96 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_96);
	vm->last_97 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_97);
	vm->last_98 = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_98);
	vm->last_9d = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_9D);
#endif
}

void PO_FrameCommandVM_Clear(PO_FrameCommandVM *vm)
{
	memset(vm, 0, sizeof(PO_FrameCommandVM));
}

void PO_FrameCommandVM_Reset(PO_FrameCommandVM *vm)
{
	PO_FrameCommandVM_Clear(vm);
	vm->enabled = 1;
}

void PO_FrameCommandVM_LoadStream(PO_FrameCommandVM *vm, const u8 *stream, u8 stream_len, u8 pc)
{
	PO_FrameCommandVM_LoadStreamAddress(vm, stream, stream_len, pc, 0);
}

void PO_FrameCommandVM_LoadStreamAddress(PO_FrameCommandVM *vm, const u8 *stream, u8 stream_len, u8 pc, u16 source_addr)
{
	vm->stream = stream;
	vm->stream_len = stream_len;
	vm->pc = pc;
	vm->source_addr = source_addr;
	vm->pending_stream_change = 0;
	vm->active = stream != 0 && stream_len != 0 ? 1 : 0;
}

void PO_FrameCommandVM_MarkMissing(PO_FrameCommandVM *vm, u16 source_addr)
{
	vm->missing_stream_addr = source_addr;
	vm->last_result = PO_FRAMECMD_RESULT_MISSING_STREAM;
	vm->active = 0;
}

void PO_FrameCommandVM_MarkUnproven(PO_FrameCommandVM *vm, u8 frame_code, u16 source_addr)
{
	vm->rejected_frame_code = frame_code;
	vm->missing_stream_addr = source_addr;
	vm->last_result = PO_FRAMECMD_RESULT_UNPROVEN_CODE;
	vm->active = 0;
}

static u8 ReturnViaC582(PO_FrameCommandVM *vm);

static u8 Handler0(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 x)
{
	u8 pc;

	pc = (u8)(vm->pc + 1);
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_92, x);
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_A1, StreamRead(vm, pc));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_A0, 0x80);
	vm->pc = (u8)(pc + 1);
	return ReturnViaC582(vm);
}

static u8 Handler1(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 x)
{
	u8 pc;

	pc = (u8)(vm->pc + 1);
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_92, x);
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_A1, StreamRead(vm, pc));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_A0, 0x80);
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_B0, StreamRead(vm, (u8)(pc + 1)));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_B1, StreamRead(vm, (u8)(pc + 2)));
	vm->pc = (u8)(pc + 3);
	return PO_FRAMECMD_RESULT_WAIT;
}

static u8 Handler2(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 x)
{
	u8 pc;

	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_92, x);
	if(x == 0)
	{
		return PO_FRAMECMD_RESULT_COMMAND;
	}

	pc = (u8)(vm->pc + 1);
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_B0, StreamRead(vm, pc));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_B1, StreamRead(vm, (u8)(pc + 1)));
	vm->pc = (u8)(pc + 2);
	return PO_FRAMECMD_RESULT_WAIT;
}

static u8 Handler3(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 x)
{
	u8 pc;
	u8 target;

	pc = (u8)(vm->pc + 1);
	target = StreamRead(vm, pc);
	if(BranchCarryLikeAEAB(ram, ram_size, x) != 0)
	{
		vm->pc = target;
		return PO_FRAMECMD_RESULT_BRANCH;
	}
	vm->pc = (u8)(pc + 1);
	return PO_FRAMECMD_RESULT_COMMAND;
}

static u8 MoveSprites(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 pc)
{
    u8 v = StreamRead(vm, pc);
    u8 dx = v >> 4, dy = v & 15;
    if(dx & 8) dx |= 0xF0;
    if(dy & 8) dy |= 0xF0;
    WriteRam(ram, ram_size, PO_FRAMECMD_RAM_B0, ReadRam(ram,ram_size,PO_FRAMECMD_RAM_B0)+dx);
    WriteRam(ram, ram_size, PO_FRAMECMD_RAM_B1, ReadRam(ram,ram_size,PO_FRAMECMD_RAM_B1)+dy);
    WriteRam(ram, ram_size, PO_FRAMECMD_RAM_A0, 0x01);
    vm->pc = pc + 1;
    return ReturnViaC582(vm);
}

u8 PO_FrameCommandVM_RepeatStep(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size)
{
    WriteRam(ram,ram_size,PO_FRAMECMD_RAM_9A,ReadRam(ram,ram_size,PO_FRAMECMD_RAM_9A)-1);
    WriteRam(ram,ram_size,PO_FRAMECMD_RAM_92,ReadRam(ram,ram_size,PO_FRAMECMD_RAM_9B));
    return MoveSprites(vm,ram,ram_size,vm->pc-1);
}

static u8 Handler6(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 x)
{
    WriteRam(ram,ram_size,PO_FRAMECMD_RAM_92,x);
    return MoveSprites(vm,ram,ram_size,vm->pc+1);
}

static u8 Handler7(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 x)
{
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_92, (u8)((x & 0x03) + 1));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_9B, (u8)((x & 0x03) + 1));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_9A, (u8)((x >> 2) + 1));
	return Handler6(vm, ram, ram_size, (u8)((x & 0x03) + 1));
}

static u8 Handler8(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size)
{
	u8 pc;

	pc = (u8)(vm->pc + 1);
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_92, StreamRead(vm, pc));
	vm->pc = (u8)(pc + 1);
	return PO_FRAMECMD_RESULT_WAIT;
}

static u8 Handler9(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 x)
{
	u8 pc;
	u16 dst;
	u8 i;

	pc = (u8)(vm->pc + 1);
	dst = StreamRead(vm, pc);
	dst |= (u16)StreamRead(vm, (u8)(pc + 1)) << 8;
	pc = (u8)(pc + 2);
	for(i = 0; i < x; i++)
	{
		WriteRam(ram, ram_size, (u16)(dst + i), StreamRead(vm, (u8)(pc + i)));
	}
	vm->pc = (u8)(pc + x);
	return PO_FRAMECMD_RESULT_COMMAND;
}

static u8 HandlerA(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 x)
{
	u8 pc;
	u8 b0;
	u8 b1;

	pc = (u8)(vm->pc + 1);
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_92, x);
	b0 = MoveToward(ReadRam(ram, ram_size, PO_FRAMECMD_RAM_B0),
		ReadRam(ram, ram_size, PO_FRAMECMD_RAM_04D0),
		ReadRam(ram, ram_size, PO_FRAMECMD_RAM_04D2));
	b1 = MoveToward(ReadRam(ram, ram_size, PO_FRAMECMD_RAM_B1),
		ReadRam(ram, ram_size, PO_FRAMECMD_RAM_04D1),
		ReadRam(ram, ram_size, PO_FRAMECMD_RAM_04D3));
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_B0, b0);
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_B1, b1);
	if(b0 == ReadRam(ram, ram_size, PO_FRAMECMD_RAM_04D0) &&
		b1 == ReadRam(ram, ram_size, PO_FRAMECMD_RAM_04D1))
	{
		vm->pc = StreamRead(vm, pc);
        /* $C643 returns: retain the movement duration at the destination. */
		return PO_FRAMECMD_RESULT_WAIT;
	}
	vm->pc = (u8)(pc + 1);
	return PO_FRAMECMD_RESULT_WAIT;
}

static u8 ReturnViaC582(PO_FrameCommandVM *vm)
{
	if(StreamRead(vm, vm->pc) == 0)
	{
		vm->pc = (u8)(vm->pc + 1);
		return PO_FRAMECMD_RESULT_COMMAND;
	}
	return PO_FRAMECMD_RESULT_WAIT;
}

static u8 HandlerBECompareAndBranch(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 absolute_addr)
{
	u8 pc;
	u16 addr;
	u8 compare;
	u8 target;

	pc = (u8)(vm->pc + 1);
	addr = StreamRead(vm, pc);
	pc = (u8)(pc + 1);
	if(absolute_addr != 0)
	{
		addr |= (u16)StreamRead(vm, pc) << 8;
		pc = (u8)(pc + 1);
	}
	compare = StreamRead(vm, pc);
	pc = (u8)(pc + 1);
	target = StreamRead(vm, pc);
	if(ReadRam(ram, ram_size, addr) == compare)
	{
		vm->pc = target;
		return PO_FRAMECMD_RESULT_BRANCH;
	}
	vm->pc = (u8)(pc + 1);
	return PO_FRAMECMD_RESULT_COMMAND;
}

static u8 HandlerBE(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 x)
{
	u8 pc;
	u8 operand;
	u8 v;
	u16 addr;

	pc = (u8)(vm->pc + 1);
	switch(x)
	{
	case 0x00:
		/* $C68E: call-like stream switch; save old $94/$95/$93 in $9E/$9F/$9D. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_9E, ReadRam(ram, ram_size, PO_FRAMECMD_RAM_94));
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_9F, ReadRam(ram, ram_size, PO_FRAMECMD_RAM_95));
		addr = StreamRead(vm, pc);
		addr |= (u16)StreamRead(vm, (u8)(pc + 1)) << 8;
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)addr);
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(addr >> 8));
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_9D, (u8)(pc + 2));
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, 0x00);
		vm->pending_stream_addr = addr;
		vm->pending_pc = 0;
		vm->pending_stream_change = 1;
		vm->pc = 0;
		return PO_FRAMECMD_RESULT_BRANCH;
	case 0x01:
		/* $C6AA: return from the call-like stream switch. */
		addr = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_9E);
		addr |= (u16)ReadRam(ram, ram_size, PO_FRAMECMD_RAM_9F) << 8;
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)addr);
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(addr >> 8));
		vm->pending_stream_addr = addr;
		vm->pending_pc = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_9D);
		vm->pending_stream_change = 1;
		vm->pc = vm->pending_pc;
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, vm->pc);
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_9F, 0x00);
		return PO_FRAMECMD_RESULT_BRANCH;
	case 0x04:
		/* $C6BD: delay comes from scheduler row byte $0581. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_92, ReadRam(ram, ram_size, 0x0581));
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_STOP;
	case 0x05:
		/* $C6C3: clear $97 and continue. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_97, 0x00);
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_COMMAND;
	case 0x06:
		/* $C6CA: clear bit 5 in $10 and set $80=$08. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_10, (u8)(ReadRam(ram, ram_size, PO_FRAMECMD_RAM_10) & 0xDF));
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_80, 0x08);
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_COMMAND;
	case 0x07:
		/* $C6D7: set bit 5 in $10 and set $80=$10. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_10, (u8)(ReadRam(ram, ram_size, PO_FRAMECMD_RAM_10) | 0x20));
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_80, 0x10);
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_COMMAND;
	case 0x08:
		/* $C6DF -> $C78B: absolute-memory compare and branch. */
		return HandlerBECompareAndBranch(vm, ram, ram_size, 1);
	case 0x09:
		/* $C6EA: clock enable/temp-stop command. */
		operand = StreamRead(vm, pc);
		if(operand != 0 && ReadRam(ram, ram_size, 0x0300) == 0)
		{
			WriteRam(ram, ram_size, 0x0300, operand);
		}
		v = (u8)(operand ^ 0x01);
		WriteRam(ram, ram_size, 0x0301, (u8)((ReadRam(ram, ram_size, 0x0301) & 0xFE) | v));
		WriteRam(ram, ram_size, 0x0306, 0x64);
		vm->pc = (u8)(pc + 1);
		return PO_FRAMECMD_RESULT_STOP;
	case 0x0C:
		/* $C70C: write one score-increase digit/control byte into $F0+(operand&3). */
		operand = StreamRead(vm, pc);
		v = (u8)(operand & 0xFC);
		if((v & 0x80) == 0)
		{
			v >>= 2;
		}
		WriteRam(ram, ram_size, (u16)(0x00F0 + (operand & 0x03)), v);
		vm->pc = (u8)(pc + 1);
		return PO_FRAMECMD_RESULT_COMMAND;
	default:
		/* The real table only has valid entries for 0,1,4,5,6,7,8,9,C. */
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_COMMAND;
	}
}

static u8 HandlerF(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 x)
{
	u8 pc;
	u8 a;
	u8 target;
	u16 addr;

	pc = (u8)(vm->pc + 1);
	switch(x)
	{
	case 0x00:
		/* $C744: branch-list select driven by $98; nonready values hold this command. */
		a = ReadRam(ram, ram_size, PO_FRAMECMD_RAM_98);
		if((a & 0x80) != 0 || a == 0)
		{
			if(a == 0)
			{
				WriteRam(ram, ram_size, PO_FRAMECMD_RAM_98, 0x80);
			}
			vm->pc = vm->pc;
			return PO_FRAMECMD_RESULT_STOP;
		}
		if(a == 3)
		{
			target = (u8)(pc + 3);
		}
		else
		{
			if(a >= 3)
			{
				a--;
			}
			a--;
			target = (u8)(pc + a);
			target = StreamRead(vm, target);
		}
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_98, 0x00);
		vm->pc = target;
		return PO_FRAMECMD_RESULT_BRANCH;
	case 0x01:
		/* $C770: stream switch/call-like transfer: low, high, pc. */
		addr = StreamRead(vm, pc);
		addr |= (u16)StreamRead(vm, (u8)(pc + 1)) << 8;
		target = StreamRead(vm, (u8)(pc + 2));
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_94, (u8)addr);
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_95, (u8)(addr >> 8));
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, target);
		vm->pending_stream_addr = addr;
		vm->pending_pc = target;
		vm->pending_stream_change = 1;
		vm->pc = target;
		return PO_FRAMECMD_RESULT_BRANCH;
	case 0x02:
		/* $C784 -> $C78B: zero-page compare and branch. */
		return HandlerBECompareAndBranch(vm, ram, ram_size, 0);
	case 0x03:
		/* $C7A7: decrement $96; loop through branch target while nonzero. */
		a = (u8)(ReadRam(ram, ram_size, PO_FRAMECMD_RAM_96) - 1);
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_96, a);
		if(a != 0)
		{
			vm->pc = StreamRead(vm, pc);
			return PO_FRAMECMD_RESULT_BRANCH;
		}
		vm->pc = (u8)(pc + 1);
		return PO_FRAMECMD_RESULT_COMMAND;
	case 0x04:
		/* $C7B6: force frame code $81 and stop. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_90, 0x81);
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_STOP;
	case 0x05:
		/* $C7BB: load loop counter $96. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_96, StreamRead(vm, pc));
		vm->pc = (u8)(pc + 1);
		return PO_FRAMECMD_RESULT_STOP;
	case 0x06:
		/* $C7C2: load $B4/$B5 then return through $C582. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_B4, StreamRead(vm, pc));
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_B5, StreamRead(vm, (u8)(pc + 1)));
		vm->pc = (u8)(pc + 2);
		return ReturnViaC582(vm);
	case 0x07:
		/* $C7D1: load four bytes into $B6-$B9 then return through $C582. */
		for(a = 0; a < 4; a++)
		{
			WriteRam(ram, ram_size, (u16)(PO_FRAMECMD_RAM_B6 + a), StreamRead(vm, (u8)(pc + a)));
		}
		vm->pc = (u8)(pc + 4);
		return ReturnViaC582(vm);
	case 0x08:
		/* $C7E1: mark pending two-byte write through $52/$53 path. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_53, (u8)(ReadRam(ram, ram_size, PO_FRAMECMD_RAM_53) + 2));
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_52, 0x01);
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_STOP;
	case 0x09:
		/* $C7EA: set $97=1 and continue. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_97, 0x01);
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_COMMAND;
	case 0x0A:
		/* $C7F1: store immediate byte through zero-page pointer. */
		addr = StreamRead(vm, pc);
		WriteRam(ram, ram_size, addr, StreamRead(vm, (u8)(pc + 1)));
		vm->pc = (u8)(pc + 2);
		return ReturnViaC582(vm);
	case 0x0B:
		/* $C806: copy scheduler byte $0585 to $4A. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_4A, ReadRam(ram, ram_size, 0x0585));
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_STOP;
	case 0x0C:
		/* $C80C: wait while $4A is nonzero; otherwise continue. */
		if(ReadRam(ram, ram_size, PO_FRAMECMD_RAM_4A) != 0)
		{
			vm->pc = vm->pc;
			return PO_FRAMECMD_RESULT_STOP;
		}
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_COMMAND;
	case 0x0D:
		/* $C816: load $5A immediate. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_5A, StreamRead(vm, pc));
		vm->pc = (u8)(pc + 1);
		return PO_FRAMECMD_RESULT_STOP;
	case 0x0E:
		/* $C81D: set $91=$82. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_91, 0x82);
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_STOP;
	case 0x0F:
		/* $C821: hold command and set $91=$83. */
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_91, 0x83);
		vm->pc = vm->pc;
		return PO_FRAMECMD_RESULT_STOP;
	default:
		vm->pc = pc;
		return PO_FRAMECMD_RESULT_COMMAND;
	}
}

u8 PO_FrameCommandVM_Frame(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size)
{
	u8 cmd;
	u8 high;
	u8 low;
	u8 result;

	if(vm->enabled == 0 || vm->active == 0)
	{
		vm->last_result = PO_FRAMECMD_RESULT_IDLE;
		PO_FrameCommandVM_Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	if(vm->pc >= vm->stream_len)
	{
		vm->active = 0;
		vm->last_result = PO_FRAMECMD_RESULT_EMPTY;
		PO_FrameCommandVM_Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	cmd = StreamRead(vm, vm->pc);
	high = (u8)(cmd >> 4);
	low = (u8)(cmd & 0x0F);
	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_pc = vm->pc;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_command = cmd;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_handler = high;
#endif

	
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_param = low;
#endif


	/* $C550 increments $93 before dispatching. Handlers see operands at pc+1. */
	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, (u8)(vm->pc + 1));

	switch(high)
	{
	case 0x0:
		result = Handler0(vm, ram, ram_size, low);
		break;
	case 0x1:
		result = Handler1(vm, ram, ram_size, low);
		break;
	case 0x2:
		result = Handler2(vm, ram, ram_size, low);
		break;
	case 0x3:
		result = Handler3(vm, ram, ram_size, low);
		break;
	case 0x4:
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_A2, 0x01);
		result = Handler0(vm, ram, ram_size, low);
		break;
	case 0x5:
		WriteRam(ram, ram_size, PO_FRAMECMD_RAM_A2, 0x01);
		result = Handler1(vm, ram, ram_size, low);
		break;
	case 0x6:
		result = Handler6(vm, ram, ram_size, low);
		break;
	case 0x7:
		result = Handler7(vm, ram, ram_size, low);
		break;
	case 0x8:
		result = Handler8(vm, ram, ram_size);
		break;
	case 0x9:
		result = Handler9(vm, ram, ram_size, low);
		break;
	case 0xA:
		result = HandlerA(vm, ram, ram_size, low);
		break;
	case 0xB:
	case 0xC:
	case 0xD:
	case 0xE:
		result = HandlerBE(vm, ram, ram_size, low);
		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_handler = PO_FRAMECMD_HANDLER_B_E_SUBDISPATCH;
#endif

		break;
	case 0xF:
		result = HandlerF(vm, ram, ram_size, low);
		
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
vm->last_handler = PO_FRAMECMD_HANDLER_F_SUBDISPATCH;
#endif

		break;
	default:
		vm->pc++;
		result = PO_FRAMECMD_RESULT_COMMAND;
		break;
	}

	WriteRam(ram, ram_size, PO_FRAMECMD_RAM_93, vm->pc);
	vm->last_result = result;
	PO_FrameCommandVM_Capture(vm, ram, ram_size);
	return result;
}


u8 PO_FrameCommandVM_RunUntilWait(PO_FrameCommandVM *vm, u8 *ram, u16 ram_size, u8 max_steps)
{
	u8 i;
	u8 result;

	result = PO_FRAMECMD_RESULT_IDLE;
	for(i = 0; i < max_steps; i++)
	{
		result = PO_FrameCommandVM_Frame(vm, ram, ram_size);
		if(result != PO_FRAMECMD_RESULT_COMMAND && result != PO_FRAMECMD_RESULT_BRANCH)
		{
			break;
		}
	}
	return result;
}

/* Share the identical bank dispatch loop; ROM addresses still select every stream. */
__attribute__((noinline,noclone)) u8 PO_FrameCommandVM_RunBank(PO_FrameCommandVM *vm,u8 *ram,u16 ram_size,u16 initial,const u8 *data,u16 begin,u16 end,u8 limit)
{
 u8 result=PO_FRAMECMD_RESULT_IDLE,load=!vm->active,pc=0,i=0;
 u16 address=initial;
 for(;;){
  if(load){
   if(address<begin || address>=end){PO_FrameCommandVM_MarkMissing(vm,address);return result;}
   WriteRam(ram,ram_size,PO_FRAMECMD_RAM_94,(u8)address);
   WriteRam(ram,ram_size,PO_FRAMECMD_RAM_95,address>>8);
   WriteRam(ram,ram_size,PO_FRAMECMD_RAM_93,pc);
   PO_FrameCommandVM_LoadStreamAddress(vm,data+(address-begin),end-address>255?255:end-address,pc,address);
   vm->pending_stream_change=0;
  }
  if((i && result!=PO_FRAMECMD_RESULT_COMMAND && result!=PO_FRAMECMD_RESULT_BRANCH) || i==limit || !vm->active)return result;
  ++i;result=PO_FrameCommandVM_Frame(vm,ram,ram_size);
  load=vm->pending_stream_change;address=vm->pending_stream_addr;pc=vm->pending_pc;
 }
}
