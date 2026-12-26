#include <avr/pgmspace.h>
#include "PunchOutBank0Streams.h"
static const u8 pool0[] PROGMEM={241,128,255,31,1,241,128,64,26,15,4,149,143,4,150,135,4,149,31,23,4,149,143,4,149,143,4,149,135,24,1,128,128,31,1,1,153,1,149,240,241,128,32,26,15,4,149,135,4,149,131,4,150,31,23,4,149,135,4,150,135,4,149,135,24,1,128,32,31,1,241,130,12,149,8,149,8,149,31,1,240,240,240,7,40,0,16,7,3,7,5,2,7,4,2,7,1,1,4,4,15,0,0,0,1,1,129,129,1,0,6,8,131,149,142,149,96,3,0,0,0,1,0,0,0,2,223,122,170,149,0,95,0,58,150,31,0,0,4,249,5,109,5,248,155,156,158,158,159,161,156,156,202,150,69,151,22,143,154,150,197,198,199,200,200,199,198,197,133,134,130,131,130,131,133,134,240,248,248,16,64,0,21,16,5,16,8,3,8,8,2,12,1,7,3,3,1,0};
static const u8 pool1[] PROGMEM={241,128,16,1,152,129,32,8,129,16,4,31,1,241,1,149,1,149,1,149,31,1,241,1,153,2,151,242,189,3,3,240,241,128,16,243,3,1,150,242,189,4,22,136,1,149,128,1,24,14,128,64,31,3,244,5,31,12,241,243,8,1,153,2,151,242,189,3,12,240,244,5,240,241,1,152,4,152,240,241,128,16,1,152,129,32,8,129,16,4,242,188,1,1,2,150,31,15,241,1,150,1,149,1,149,1,150,31,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0};
static const u8 *GetStreamPtrByAddr(u16 a){
 if(a>=0x9473 && a<0x9539)return pool0+a-0x9473;
 if(a>=0x9782 && a<0x9851)return pool1+a-0x9782;
 return 0;
}
u8 PO_Bank0PatternHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x00)
	{
		return 0;
	}
	return (matchup == 0x00 || matchup == 0x10 || matchup == 0x20) ? 1 : 0;
}

u16 PO_Bank0PatternGetInitialStreamAddr(u8 matchup)
{
	if(matchup == 0x10)
	{
		return 0x9782;
	}
	if(matchup == 0x20)
	{
		return 0x97A2;
	}
	return 0x9473;
}

u16 PO_Bank0PatternGetStreamAddr(u8 matchup, u8 slot)
{
	slot &= 1;
	if(matchup == 0x10)
	{
		return slot == 0 ? 0x9782 : 0x9798;
	}
	if(matchup == 0x20)
	{
		return slot == 0 ? 0x97A2 : 0x949A;
	}
	return slot == 0 ? 0x9473 : 0x949A;
}

u8 PO_Bank0PatternHasStreamAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)!=0;}
u8 PO_Bank0PatternGetStreamLenByAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)?128:0;}
u8 PO_Bank0PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?pgm_read_byte(p):0;}
u8 PO_Bank0PatternGetStreamLen(u8 matchup, u8 slot)
{
	return PO_Bank0PatternGetStreamLenByAddr(matchup, PO_Bank0PatternGetStreamAddr(matchup, slot));
}

u8 PO_Bank0PatternReadByte(u8 matchup, u8 slot, u8 offset)
{
	return PO_Bank0PatternReadByteByAddr(matchup, PO_Bank0PatternGetStreamAddr(matchup, slot), offset);
}
