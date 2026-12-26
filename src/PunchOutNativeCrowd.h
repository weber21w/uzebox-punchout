#pragma once
#include "PunchOutNativeContact.h"
/* Bank $07:$8A6F. Advances original crowd/effect state and its PPU queue.
 * The caller consumes the previous $0410 queue before the next update.
 * Returns 1 for invalid memory or 2 for a malformed command stream. */
u8 PO_NativeCrowd_Frame(u8 *ram,u16 size,void *context,PO_ContactRead read);
