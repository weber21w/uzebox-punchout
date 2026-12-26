#pragma once

#include <uzebox.h>

u8 PO_Bank5PatternHasData(u8 body_bank, u8 matchup);
u16 PO_Bank5PatternGetInitialStreamAddr(u8 matchup);
u8 PO_Bank5PatternHasStreamAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank5PatternGetStreamLenByAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank5PatternReadByteByAddr(u8 matchup, u16 stream_addr, u8 offset);
