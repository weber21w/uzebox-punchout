#pragma once

#include <uzebox.h>

u8 PO_Bank1PatternHasData(u8 body_bank, u8 matchup);
u16 PO_Bank1PatternGetInitialStreamAddr(u8 matchup);
u8 PO_Bank1PatternHasStreamAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank1PatternGetStreamLenByAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank1PatternReadByteByAddr(u8 matchup, u16 stream_addr, u8 offset);
