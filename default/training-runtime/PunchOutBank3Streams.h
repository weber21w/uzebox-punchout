#pragma once

#include <uzebox.h>

u8 PO_Bank3PatternHasData(u8 body_bank, u8 matchup);
u16 PO_Bank3PatternGetInitialStreamAddr(u8 matchup);
u8 PO_Bank3PatternHasStreamAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank3PatternGetStreamLenByAddr(u8 matchup, u16 stream_addr);
u8 PO_Bank3PatternReadByteByAddr(u8 matchup, u16 stream_addr, u8 offset);
