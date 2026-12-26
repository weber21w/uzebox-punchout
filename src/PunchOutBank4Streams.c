#include <avr/pgmspace.h>
#include "PunchOutBank4Streams.h"
static const u8 pool0[] PROGMEM={241,128,32,47,149,149,149,152,151,149,149,149,47,149,152,151,152,151,152,151,149,36,149,149,151,152,151,152,151,149,22,3,4,151,4,152,129,96,128,129,48,80,15,153,31,3,128,32,129,16,64,15,154,240,128,32,47,155,152,151,152,151,152,151,155,44,155,152,151,155,155,152,151,155,241,40,155,152,151,152,151,152,151,155,31,0,129,96,128,129,48,80,15,153,240,241,128,16,40,149,149,149,152,151,149,149,149,36,149,152,151,152,151,152,151,149,36,149,152,149,152,151,152,151,149,19,3,128,32,4,151,4,152,128,96,129,48,80,1,153,129,128,160,15,153,129,128,160,15,153,31,3,240,248,240,16,64,0,8,7,5,6,5,3,4,3,2,12,1,2,3,4,8,0,0,0,1,1,129,129,4,0,6,8,0,0,172,154,0,2,0,0,0,1,0,0,1,16,225,115,188,154,0,12,0,224,154,31,0,0,5,248,5,248};
static const u8 pool1[] PROGMEM={241,128,16,4,149,4,149,129,16,64,129,32,8,20,3,14,152,14,152,24,1,128,16,1,150,31,7,5,154,5,154,5,154,1,150,1,150,1,150,128,80,240,129,64,32,1,149,240,241,1,153,6,152,242,189,3,3,128,8,240,241,128,16,4,152,4,151,129,8,48,24,1,4,149,4,149,129,16,64,129,32,8,31,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0};
static const u8 *GetStreamPtrByAddr(u16 a){
 if(a>=0x99B4 && a<0x9A8A)return pool0+a-0x99B4;
 if(a>=0x9B86 && a<0x9C36)return pool1+a-0x9B86;
 return 0;
}
u8 PO_Bank4PatternHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x04)
	{
		return 0;
	}
	return (matchup == 0x10 || matchup == 0x30) ? 1 : 0;
}

u16 PO_Bank4PatternGetInitialStreamAddr(u8 matchup)
{
	switch(matchup)
	{
		case 0x10: return 0x9B86;
		case 0x30: return 0x99B4;
		default: return 0;
	}
}

u8 PO_Bank4PatternHasStreamAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)!=0;}
u8 PO_Bank4PatternGetStreamLenByAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)?128:0;}
u8 PO_Bank4PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?pgm_read_byte(p):0;}
