#include <avr/pgmspace.h>
#include "PunchOutBank2Streams.h"
static const u8 pool0[] PROGMEM={241,143,4,150,135,31,2,241,12,150,31,1,241,2,150,31,1,241,136,12,151,12,151,31,1,132,8,151,8,151,241,132,240,240,240,240,16,32,0,119,17,17,119,51,51,119,51,51,6,1,1,9,3,12,0,0,0,1,1,129,129,4,0,6,8,0,0,41,148,0,3,0,0,0,1,0,0,0,8,223,106,51,148,0,12,0,123,148,31,0,0,4,249,5,109,5,248,155,156,157,158,158,161,156,157,195,148,18,149,143,143,171,148,178,179,181,182,178,179,181,182,144,139,134,129,144,129,144,129,1,1,8,2,24,3,127,5,255,1,14,0,7,8,8,8,8,8,8,10,10,10,14,2,8,7,7,7,7,7,7};
static const u8 pool1[] PROGMEM={241,143,143,8,150,135,31,2,241,143,243,5,1,151,1,152,244,4,143,31,2,241,132,15,151,31,2,1,153,241,140,240,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0};
static const u8 *GetStreamPtrByAddr(u16 a){
 if(a>=0x93A8 && a<0x9448)return pool0+a-0x93A8;
 if(a>=0x952D && a<0x95C8)return pool1+a-0x952D;
 return 0;
}
u8 PO_Bank2PatternHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x02)
	{
		return 0;
	}
	return (matchup == 0x00 || matchup == 0x10) ? 1 : 0;
}

u16 PO_Bank2PatternGetInitialStreamAddr(u8 matchup)
{
	if(matchup == 0x10)
	{
		return 0x952D;
	}
	return 0x93AF;
}

u8 PO_Bank2PatternHasStreamAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)!=0;}
u8 PO_Bank2PatternGetStreamLenByAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)?128:0;}
u8 PO_Bank2PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?pgm_read_byte(p):0;}
