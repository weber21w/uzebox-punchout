#include "PlayableStorage.h"
#include <string.h>
#include "PunchOutFramePathVM.h"
#include "PunchOutFightBytecode.h"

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

static void Capture(PO_FramePathVM *vm, u8 *ram, u16 ram_size)
{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_90 = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_90);
	vm->last_92 = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_92);
	vm->last_04fd = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_04FD);
	vm->last_04fe = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_04FE);
	vm->last_04ff = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF);
	vm->last_a0 = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_A0);
	vm->last_a1 = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_A1);
#else
	(void)vm; (void)ram; (void)ram_size;
#endif
}

void PO_FramePathVM_Clear(PO_FramePathVM *vm)
{
	memset(vm, 0, sizeof(PO_FramePathVM));
}

void PO_FramePathVM_Reset(PO_FramePathVM *vm)
{
	PO_FramePathVM_Clear(vm);
	vm->enabled = 1;
}

u8 PO_FramePathVM_ArmContact(PO_FramePathVM *vm, u8 *ram, u16 ram_size)
{
	if(vm->enabled == 0)
	{
		return 0;
	}

	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_90, 0x01);
	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_92, 0x01);
	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FD, 0x00);
	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FE, 0x00);
	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF,
		(u8)(ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF) | 0x80));

#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_routine = PO_FRAMEPATH_ROUTINE_CONTACT_ARM;
	vm->last_result = PO_FRAMEPATH_RESULT_CONTACT_ARMED;
#endif
	Capture(vm, ram, ram_size);
	return 1;
}

u8 PO_FramePathVM_FrameC291(PO_FramePathVM *vm, u8 *ram, u16 ram_size)
{
#if PO_SPI_FIGHT_VM
    if(!vm->enabled) {
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
        vm->last_result=PO_FRAMEPATH_RESULT_IDLE;
#endif
        return PO_FRAMEPATH_RESULT_IDLE;
    }
    u8 res=PO_FightBytecodeRun(0,ram,ram_size);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
    vm->last_routine=PO_FRAMEPATH_ROUTINE_C291;
    vm->last_result=res;
#endif
    Capture(vm,ram,ram_size);return res;
#else
	u8 a, x, cmp, res;

	if(vm->enabled == 0)
	{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_FRAMEPATH_RESULT_IDLE;
#endif
		return PO_FRAMEPATH_RESULT_IDLE;
	}

#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_routine = PO_FRAMEPATH_ROUTINE_C291;
#endif
	a = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_90);
	if(a == 0)
	{
		res = PO_FRAMEPATH_RESULT_IDLE;
	}
	else if(a == 0x81)
	{
		if((ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_AC) & 0x80) == 0)
		{
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FE, 0x00);
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_AC, 0x00);
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF,
				(u8)(ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF) | 0x80));
		}
		res = PO_FRAMEPATH_RESULT_C291_TRIGGER;
	}
	else if(a != 0x01)
	{
		res = PO_FRAMEPATH_RESULT_IDLE;
	}
	else
	{
		cmp=ReadRam(ram,ram_size,PO_FRAMEPATH_RAM_D2)>>3;
		x=ReadRam(ram,ram_size,PO_FRAMEPATH_RAM_04FD);
		if(x) {
			if(--x==0x80)x=0;
			WriteRam(ram,ram_size,PO_FRAMEPATH_RAM_04FD,x);
			if(!x)WriteRam(ram,ram_size,PO_FRAMEPATH_RAM_04FF,cmp|0x80);
		} else if(ReadRam(ram,ram_size,PO_FRAMEPATH_RAM_AC) &&
				  !(ReadRam(ram,ram_size,PO_FRAMEPATH_RAM_AC)&0x80)) {
			x=ReadRam(ram,ram_size,PO_FRAMEPATH_RAM_04FE);
			if(x) {
				WriteRam(ram,ram_size,PO_FRAMEPATH_RAM_04FE,x-1);
				if(cmp!=(ReadRam(ram,ram_size,PO_FRAMEPATH_RAM_04FF)&0x7F)) {
					WriteRam(ram,ram_size,PO_FRAMEPATH_RAM_04FD,ReadRam(ram,ram_size,0x5B8));
					WriteRam(ram,ram_size,PO_FRAMEPATH_RAM_04FE,0);
				}
			} else if((ReadRam(ram,ram_size,0x50)&0x7F)==1 &&
					  cmp!=(ReadRam(ram,ram_size,PO_FRAMEPATH_RAM_04FF)&0x7F)) {
				x=ReadRam(ram,ram_size,0x5BC);
				if(x&0x80)WriteRam(ram,ram_size,PO_FRAMEPATH_RAM_04FD,ReadRam(ram,ram_size,0x5B8));
				else {
					WriteRam(ram,ram_size,PO_FRAMEPATH_RAM_04FE,x);
					WriteRam(ram,ram_size,PO_FRAMEPATH_RAM_04FF,cmp|0x80);
				}
			}
		}
		res = PO_FRAMEPATH_RESULT_C291_WAIT;
	}
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_result = res;
#endif
	Capture(vm, ram, ram_size);
	return res;
#endif
}

u8 PO_FramePathVM_FrameC4E7(PO_FramePathVM *vm, u8 *ram, u16 ram_size)
{
#if PO_SPI_FIGHT_VM
    if(!vm->enabled) {
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
        vm->last_result=PO_FRAMEPATH_RESULT_IDLE;
#endif
        return PO_FRAMEPATH_RESULT_IDLE;
    }
    u8 res=PO_FightBytecodeRun(1,ram,ram_size);
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
    vm->last_routine=PO_FRAMEPATH_ROUTINE_C4E7;
    vm->last_result=res;
#endif
    Capture(vm,ram,ram_size);return res;
#else
	u8 a, x, ff, res;

	if(vm->enabled == 0)
	{
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
		vm->last_result = PO_FRAMEPATH_RESULT_IDLE;
#endif
		return PO_FRAMEPATH_RESULT_IDLE;
	}

#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_routine = PO_FRAMEPATH_ROUTINE_C4E7;
#endif
	a = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_90);
	if(a == 0)
	{
		res = PO_FRAMEPATH_RESULT_IDLE;
	}
	else if((a & 0x80) != 0)
	{
		WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_90, (u8)(a & 0x7F));
		res = PO_FRAMEPATH_RESULT_C4E7_HIGH_CLEAR;
	}
	else
	{
		x = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_4A);
		if(x != 0)
		{
			x--;
			if(x == 0)
			{
				WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_4B, 0x00);
				WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_4C, 0x00);
			}
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_4A, x);
		}

		x = (u8)(ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_92) - 1);
		WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_92, x);
		if(x != 0)
		{
			res = PO_FRAMEPATH_RESULT_C4E7_WAIT;
		}
		else
		{
			if(a == 0x01)
			{
				ff = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF);
				if((ff & 0x80) != 0)
				{
					ff &= 0x7F;
					WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF, ff);
					WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_A1, (u8)(0x82 - ff - ff));
					WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_A0, 0x81);
					WriteRam(ram, ram_size, 0xB4, 0);
					WriteRam(ram, ram_size, 0xB5, 0);
					for(x=0; x<4; ++x)
						WriteRam(ram, ram_size, 0xB6+x, (x>>1)==(ff&1)?0:8);
				}
			}
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_92,
				(u8)(ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_92) + 1));
			res = PO_FRAMEPATH_RESULT_C4E7_TRIGGER;
		}
	}
#if !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS
	vm->last_result = res;
#endif
	Capture(vm, ram, ram_size);
	return res;
#endif
}

void PO_FramePathVM_Frame(PO_FramePathVM *vm, u8 *ram, u16 ram_size)
{
	if(vm->enabled == 0)
	{
		return;
	}

	PO_FramePathVM_FrameC291(vm, ram, ram_size);
	PO_FramePathVM_FrameC4E7(vm, ram, ram_size);
}
