#pragma once
#include "NativeMacInput.h"
#include "PlayableStorage.h"

/* Identical logical size gates and results; caller's RAM is PO_PACKED_BYTES
 * physical bytes in the existing zero-page/game-page/workspace layout. */
void PO_NativeMacPackedInput_Poll(u8 *ram, u16 logical_size, u8 buttons);
void PO_NativeMacPackedInput_SelectFight(u8 *ram, u16 logical_size);
