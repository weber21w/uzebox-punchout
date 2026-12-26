#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutBank2Streams.h"
#define pool0 (*(const u8 (*)[160/sizeof(u8)])0x2049)
#define pool1 (*(const u8 (*)[155/sizeof(u8)])0x1fae)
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
u8 PO_Bank2PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?PO_TableByte(p):0;}
