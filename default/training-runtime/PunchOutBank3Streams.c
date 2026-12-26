#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutBank3Streams.h"
#define pool0 (*(const u8 (*)[284/sizeof(u8)])0x3121)
#define pool1 (*(const u8 (*)[228/sizeof(u8)])0x303d)
static const u8 *GetStreamPtrByAddr(u16 a){
 if(a>=0x9C46 && a<0x9D62)return pool0+a-0x9C46;
 if(a>=0x9E53 && a<0x9F37)return pool1+a-0x9E53;
 return 0;
}
u8 PO_Bank3PatternHasData(u8 body_bank, u8 matchup)
{
	if(body_bank != 0x03)
	{
		return 0;
	}
	return (matchup == 0x00 || matchup == 0x10 || matchup == 0x20 || matchup == 0x30) ? 1 : 0;
}

u16 PO_Bank3PatternGetInitialStreamAddr(u8 matchup)
{
	switch(matchup)
	{
		case 0x00: return 0x9C46;
		case 0x10: return 0x9E53;
		case 0x20: return 0x9C9F;
		case 0x30: return 0x9C5B;
		default: return 0;
	}
}

u8 PO_Bank3PatternHasStreamAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)!=0;}
u8 PO_Bank3PatternGetStreamLenByAddr(u8 matchup,u16 a) {(void)matchup;return GetStreamPtrByAddr(a)?128:0;}
u8 PO_Bank3PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?PO_TableByte(p):0;}
