#pragma once

#include <uzebox.h>

u8 PO_Bank2PatternHasData(u8 body_bank, u8 matchup);
u16 PO_Bank2PatternGetInitialStreamAddr(u8 matchup);
u8 PO_Bank2PatternHasStreamAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank2PatternGetStreamLenByAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank2PatternReadByteByAddr(u8 matchup, u16 stream_addr, u8 offset);
