#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutBank4Streams.h"
#define pool0 (*(const u8 (*)[214/sizeof(u8)])0x3edb)
#define pool1 (*(const u8 (*)[176/sizeof(u8)])0x3e2b)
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
u8 PO_Bank4PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?PO_TableByte(p):0;}
