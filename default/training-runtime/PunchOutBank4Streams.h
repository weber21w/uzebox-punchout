#pragma once

#include <uzebox.h>

u8 PO_Bank4PatternHasData(u8 body_bank, u8 matchup);
u16 PO_Bank4PatternGetInitialStreamAddr(u8 matchup);
u8 PO_Bank4PatternHasStreamAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank4PatternGetStreamLenByAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank4PatternReadByteByAddr(u8 matchup, u16 stream_addr, u8 offset);
