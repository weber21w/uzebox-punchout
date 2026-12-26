#include <uzebox.h>
#include "PunchOutCore.h"
#include "PunchOutRenderStub.h"
#include "PunchOutMatchSelect.h"

static PunchOutCore g_po;
static PunchOutRenderState g_rs;
static u8 g_debug_match;

static u8 ReadUzeboxAsNesInput(void)
{
	u16 joy;
	u8 buttons;

	joy = ReadJoypad(0);
	buttons = 0;

	if((joy & BTN_A) != 0)
	{
		buttons |= PO_INPUT_A;
	}
	if((joy & BTN_B) != 0)
	{
		buttons |= PO_INPUT_B;
	}
	if((joy & BTN_SELECT) != 0)
	{
		buttons |= PO_INPUT_SELECT;
	}
	if((joy & BTN_START) != 0)
	{
		buttons |= PO_INPUT_START;
	}
	if((joy & BTN_UP) != 0)
	{
		buttons |= PO_INPUT_UP;
	}
	if((joy & BTN_DOWN) != 0)
	{
		buttons |= PO_INPUT_DOWN;
	}
	if((joy & BTN_LEFT) != 0)
	{
		buttons |= PO_INPUT_LEFT;
	}
	if((joy & BTN_RIGHT) != 0)
	{
		buttons |= PO_INPUT_RIGHT;
	}

	return buttons;
}

static void DebugMatchHotkey(void)
{
	if((g_po.input_now & (PO_INPUT_SELECT | PO_INPUT_START)) == (PO_INPUT_SELECT | PO_INPUT_START))
	{
		if((g_po.input_pressed & PO_INPUT_START) != 0)
		{
			g_debug_match = PO_MatchSelect_NextDebugMatch(g_debug_match);
			PO_StartMatch(&g_po, g_debug_match);
			PO_RenderStub_Init();
		}
	}
}

int main(void)
{
	PO_Init(&g_po);
	g_debug_match = PO_MATCH_GLASS_JOE;
	PO_RenderStub_Init();

	while(1)
	{
		WaitVsync(1);
		PO_SetInput(&g_po, ReadUzeboxAsNesInput());
		DebugMatchHotkey();
		PO_Frame(&g_po, &g_rs);
		PO_RenderStub_Draw(&g_rs);
	}

	return 0;
}
