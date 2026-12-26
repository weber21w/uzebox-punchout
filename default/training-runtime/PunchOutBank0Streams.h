#pragma once

#include <uzebox.h>

#define PO_BANK0_STREAM_SLOT_COUNT	2

u8 PO_Bank0PatternHasData(u8 body_bank, u8 matchup);
u16 PO_Bank0PatternGetInitialStreamAddr(u8 matchup);
u16 PO_Bank0PatternGetStreamAddr(u8 matchup, u8 slot);
u8 PO_Bank0PatternGetStreamLen(u8 matchup, u8 slot);
u8 PO_Bank0PatternReadByte(u8 matchup, u8 slot, u8 offset);

u8 PO_Bank0PatternHasStreamAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank0PatternGetStreamLenByAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank0PatternReadByteByAddr(u8 matchup, u16 stream_addr, u8 offset);
