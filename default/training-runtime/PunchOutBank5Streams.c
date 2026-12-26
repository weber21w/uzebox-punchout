#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutBank5Streams.h"
#define pool0 (*(const u8 (*)[162/sizeof(u8)])0x4f81)
#define pool1 (*(const u8 (*)[128/sizeof(u8)])0x4f01)
#define pool2 (*(const u8 (*)[281/sizeof(u8)])0x4de8)
static const u8 *GetStreamPtrByAddr(u16 a){
 if(a>=0x99A1 && a<0x9A43)return pool0+a-0x99A1;
 if(a>=0x9A84 && a<0x9B04)return pool1+a-0x9A84;
 if(a>=0x9D71 && a<0x9E8A)return pool2+a-0x9D71;
 return 0;
}
u8 PO_Bank5PatternHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x04)
	{
		return 0;
	}
	return (matchup == 0x20 || matchup == 0x30 || matchup == 0x40) ? 1 : 0;
}

u16 PO_Bank5PatternGetInitialStreamAddr(u8 matchup)
{
	switch(matchup)
	{
		case 0x20: return 0x9DD2;
		case 0x30: return 0x9D8C;
		case 0x40: return 0x99A1;
		default: return 0;
	}
}

u8 PO_Bank5PatternHasStreamAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)!=0;}
u8 PO_Bank5PatternGetStreamLenByAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)?128:0;}
u8 PO_Bank5PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?PO_TableByte(p):0;}
