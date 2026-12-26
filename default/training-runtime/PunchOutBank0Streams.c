#include "PlayableStorage.h"
#include <avr/pgmspace.h>
#include "PunchOutBank0Streams.h"
#define pool0 (*(const u8 (*)[198/sizeof(u8)])0xd62)
#define pool1 (*(const u8 (*)[207/sizeof(u8)])0xc93)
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
u8 PO_Bank0PatternReadByteByAddr(u8 matchup,u16 a,u8 offset) {(void)matchup;const u8 *p=GetStreamPtrByAddr(a+offset);return p?PO_TableByte(p):0;}
u8 PO_Bank0PatternGetStreamLen(u8 matchup, u8 slot)
{
	return PO_Bank0PatternGetStreamLenByAddr(matchup, PO_Bank0PatternGetStreamAddr(matchup, slot));
}

u8 PO_Bank0PatternReadByte(u8 matchup, u8 slot, u8 offset)
{
	return PO_Bank0PatternReadByteByAddr(matchup, PO_Bank0PatternGetStreamAddr(matchup, slot), offset);
}
