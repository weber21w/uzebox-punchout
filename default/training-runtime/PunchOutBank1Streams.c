#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutBank1Streams.h"
#define pool0 (*(const u8 (*)[236/sizeof(u8)])0x144c)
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
u8 PO_Bank1PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?PO_TableByte(p):0;}
