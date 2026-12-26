#include <avr/pgmspace.h>
#include "PunchOutBank1Streams.h"
static const u8 pool0[] PROGMEM={241,1,129,128,96,33,149,152,149,152,149,150,151,150,26,57,33,149,152,149,152,149,150,151,150,135,33,149,152,149,152,149,150,151,150,33,149,152,149,152,149,150,151,150,135,33,149,152,149,152,149,150,151,150,131,31,5,33,149,152,149,152,149,150,151,150,131,33,149,152,149,152,149,150,151,150,135,33,149,152,149,152,149,150,151,150,135,33,149,152,149,152,149,150,151,150,131,31,5,1,153,1,151,1,152,1,151,240,6,154,6,152,8,149,240,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0};
static const u8 *GetStreamPtrByAddr(u16 a){
 if(a>=0x8D58 && a<0x8E44)return pool0+a-0x8D58;
 return 0;
}
u8 PO_Bank1PatternHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x01)
	{
		return 0;
	}
	return matchup == 0x00 ? 1 : 0;
}

u16 PO_Bank1PatternGetInitialStreamAddr(u8 matchup)
{
	(void)matchup;
	return 0x8D58;
}

u8 PO_Bank1PatternHasStreamAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)!=0;}
u8 PO_Bank1PatternGetStreamLenByAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)?128:0;}
u8 PO_Bank1PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?pgm_read_byte(p):0;}
