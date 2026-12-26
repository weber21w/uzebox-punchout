#include "PunchOutInput.h"

/* $B001-$B020: a changed value clears bit 7; a second identical
 * nonzero sample arms it. Bit 0 prevents rearming until release.
 * Direction changes without release therefore do not create a new event.
 */
static void UpdateGroup(u8 *ram, u8 offset, u8 value)
{
	u8 *status = &ram[0xD2 + offset];
	u8 *history = status + 1;
	if(value != *status)
	{
		*status = value;
		*history &= 0x7F;
	}
	else if(value == 0)
	{
		*history &= 0x7E;
	}
	else if((*history & 1) == 0)
	{
		*history |= 0x81;
	}
}

void PO_Input_Poll(u8 *ram, u16 ram_size, u8 buttons)
{
	u8 offset;
	if(ram_size < 0xDC) return;
	/* Uzebox supplies a stable sample; NES DMC-conflict polling is hardware
	 * specific. Everything after $AFC4 uses the original RAM semantics. */
	ram[0xD0] = buttons;
	UpdateGroup(ram, 0, buttons & 0x0F);
	UpdateGroup(ram, 2, buttons & 0x80);
	UpdateGroup(ram, 4, buttons & 0x40);
	UpdateGroup(ram, 6, buttons & 0x10);
	UpdateGroup(ram, 8, buttons & 0x20);
	if((ram[0x50] & 0x7F) == 7)
	{
		/* $AFF7: blocking suppresses A/B/Start/Select pending events. */
		for(offset = 2; offset <= 8; offset += 2)
			ram[0xD3 + offset] &= 0x7F;
	}
}

static u8 Consume(u8 *ram, u16 address)
{
	if((ram[address] & 0x80) == 0) return 0;
	ram[address] &= 0x7F;
	return 1;
}

void PO_Input_SelectFight(u8 *ram, u16 ram_size)
{
	u8 direction, history, action;
	if(ram_size < 0x349) return;
	/* $8121-$812B: disabled, round-locked, or busy animation. */
	if(ram[0x50] == 0 || ram[0x50] >= 0x40 || (ram[0x51] & 0x80)) return;
	if(ram[0xBC] != 0)
	{
		/* $8134: A, then B, then Start, before directional actions. */
		action = 0;
		if(Consume(ram, 0xD5)) action = 0x89;
		else if(Consume(ram, 0xD7)) action = 0x8A;
		if(action != 0)
		{
			ram[0x6B] = (ram[0xD2] & 8) != 0;
			ram[0x50] = action + (ram[0x6B] ? 2 : 0);
			return;
		}
		if(ram[0x342] != 0 && Consume(ram, 0xD9))
		{
			ram[0x341] = 0xFF;
			if(ram[0x348] != 0) ram[0x348]--;
			ram[0x50] = 0x8D;
			ram[0x6B] = 0;
			return;
		}
	}
	else if(Consume(ram, 0xD5) || Consume(ram, 0xD7) || Consume(ram, 0xD9))
	{
		/* $81C8: rejected punch advances the current animation stream. */
		ram[0x53] = 0x0A;
		ram[0x6B] = 0;
		return;
	}

	history = ram[0xD3];
	if(history & 0x80)
	{
		history &= 0x7F;
		direction = ram[0xD2];
	}
	else
	{
		if(ram[0x6B] == 0) return;
		direction = ram[0xD0];
	}
	/* $8190 and $81B9: Right, Left, Down(block). Up alone is no action. */
	action = (direction & 1) ? 0x83 :
		((direction & 2) ? 0x85 : ((direction & 4) ? 0x87 : 0));
	if(action != 0)
	{
		ram[0x50] = action;
		ram[0xD3] = history;
	}
	ram[0x6B] = 0;
}
