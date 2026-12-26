#include <string.h>
#include "PunchOutFramePathVM.h"
#include "PunchOutFightBytecode.h"

static u8 ReadRam(u8 *ram, u16 ram_size, u16 addr)
{
	if(addr >= ram_size)
	{
		return 0;
	}
	return ram[addr];
}

static void WriteRam(u8 *ram, u16 ram_size, u16 addr, u8 value)
{
	if(addr >= ram_size)
	{
		return;
	}
	ram[addr] = value;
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

	/*
	 * Contact completion feeds the same $90/$92 path seen at $C4BF-$C50E.
	 * Set $90=$01 so $B10A is allowed to consume the $36 request, set $92=$01
	 * so the $C4E7 DEC $92 gate fires on the next modeled frame, and mark
	 * $04FF negative so the $C4FE-$C51B side path is visible in debug.
	 */
	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_90, 0x01);
	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_92, 0x01);
	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FD, 0x00);
	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FE, 0x00);
	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF,
		(u8)(ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF) | 0x80));

	vm->last_routine = PO_FRAMEPATH_ROUTINE_CONTACT_ARM;
	vm->last_result = PO_FRAMEPATH_RESULT_CONTACT_ARMED;
	Capture(vm, ram, ram_size);
	return 1;
}

u8 PO_FramePathVM_FrameC291(PO_FramePathVM *vm, u8 *ram, u16 ram_size)
{
#if PO_SPI_FIGHT_VM
    if(!vm->enabled) { vm->last_result=PO_FRAMEPATH_RESULT_IDLE;return vm->last_result; }
    vm->last_routine=PO_FRAMEPATH_ROUTINE_C291;
    vm->last_result=PO_FightBytecodeRun(0,ram,ram_size);
    Capture(vm,ram,ram_size);return vm->last_result;
#else

	u8 a;
	u8 x;
	u8 cmp;

	if(vm->enabled == 0)
	{
		vm->last_result = PO_FRAMEPATH_RESULT_IDLE;
		return vm->last_result;
	}

	vm->last_routine = PO_FRAMEPATH_ROUTINE_C291;
	a = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_90);
	if(a == 0)
	{
		vm->last_result = PO_FRAMEPATH_RESULT_IDLE;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	if(a == 0x81)
	{
		/* $C27B shape: clear $04FE/$AC and set the high bit of $04FF. */
		if((ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_AC) & 0x80) == 0)
		{
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FE, 0x00);
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_AC, 0x00);
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF,
				(u8)(ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF) | 0x80));
		}
		vm->last_result = PO_FRAMEPATH_RESULT_C291_TRIGGER;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	if(a != 0x01)
	{
		vm->last_result = PO_FRAMEPATH_RESULT_IDLE;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

    /* $C29D..$C2F4: guard-height tracking and its profile delays. */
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
    vm->last_result=PO_FRAMEPATH_RESULT_C291_WAIT;
	Capture(vm, ram, ram_size);
	return vm->last_result;
#endif
}

u8 PO_FramePathVM_FrameC4E7(PO_FramePathVM *vm, u8 *ram, u16 ram_size)
{
#if PO_SPI_FIGHT_VM
    if(!vm->enabled) { vm->last_result=PO_FRAMEPATH_RESULT_IDLE;return vm->last_result; }
    vm->last_routine=PO_FRAMEPATH_ROUTINE_C4E7;
    vm->last_result=PO_FightBytecodeRun(1,ram,ram_size);
    Capture(vm,ram,ram_size);return vm->last_result;
#else

	u8 a;
	u8 x;
	u8 ff;

	if(vm->enabled == 0)
	{
		vm->last_result = PO_FRAMEPATH_RESULT_IDLE;
		return vm->last_result;
	}

	vm->last_routine = PO_FRAMEPATH_ROUTINE_C4E7;
	a = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_90);
	if(a == 0)
	{
		vm->last_result = PO_FRAMEPATH_RESULT_IDLE;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	if((a & 0x80) != 0)
	{
		WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_90, (u8)(a & 0x7F));
		vm->last_result = PO_FRAMEPATH_RESULT_C4E7_HIGH_CLEAR;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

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
		vm->last_result = PO_FRAMEPATH_RESULT_C4E7_WAIT;
		Capture(vm, ram, ram_size);
		return vm->last_result;
	}

	if(a == 0x01)
	{
		ff = ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF);
		if((ff & 0x80) != 0)
		{
			ff &= 0x7F;
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_04FF, ff);
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_A1, (u8)(0x82 - ff - ff));
			WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_A0, 0x81);
			/* $C51E..$C533 restores the idle guard after every height
			 * change. $C828 rows are head-open/body-block and the reverse. */
			WriteRam(ram, ram_size, 0xB4, 0);
			WriteRam(ram, ram_size, 0xB5, 0);
			for(x=0; x<4; ++x)
				WriteRam(ram, ram_size, 0xB6+x, (x>>1)==(ff&1)?0:8);
		}
	}

	/* $C535 increments $92 after the gate fires. */
	WriteRam(ram, ram_size, PO_FRAMEPATH_RAM_92,
		(u8)(ReadRam(ram, ram_size, PO_FRAMEPATH_RAM_92) + 1));
	vm->last_result = PO_FRAMEPATH_RESULT_C4E7_TRIGGER;
	Capture(vm, ram, ram_size);
	return vm->last_result;
#endif
}

u8 PO_FramePathVM_StartNeutral(PO_FramePathVM *vm,u8 *ram,u16 size){
    u8 height=ReadRam(ram,size,0x4FF)&127;
    WriteRam(ram,size,0xBA,0);WriteRam(ram,size,0x4FF,height);
    if(ReadRam(ram,size,0x5CC))WriteRam(ram,size,0x80,16);
    WriteRam(ram,size,0xA1,10-height-height);WriteRam(ram,size,0xA0,0x81);
    WriteRam(ram,size,0xB4,0);WriteRam(ram,size,0xB5,0);
    for(u8 i=0;i<4;++i)WriteRam(ram,size,0xB6+i,(i>>1)==(height&1)?0:8);
    WriteRam(ram,size,0x92,ReadRam(ram,size,0x92)+1);
    vm->last_routine=PO_FRAMEPATH_ROUTINE_C4E7;
    vm->last_result=PO_FRAMEPATH_RESULT_C4E7_TRIGGER;
    Capture(vm,ram,size);return vm->last_result;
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
