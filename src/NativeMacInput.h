#pragma once
#include "PunchOutInput.h"

/* Same stable-sample RAM contract as the original C input adapter. These
 * leaf routines implement controller history and human fight selection;
 * the Mac script engine, attract mode and physical controller remain separate.
 */
void PO_NativeMacInput_Poll(u8 *ram, u16 ram_size, u8 buttons);
void PO_NativeMacInput_SelectFight(u8 *ram, u16 ram_size);
