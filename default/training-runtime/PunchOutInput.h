#pragma once
#include <uzebox.h>

/* Native NES RAM interface. The caller supplies at least $349 bytes.
 * Poll once per logic tick, even when action processing is frozen.
 * SelectFight translates bank $0B:$8121, excluding the attract-mode branch.
 * This is deliberately separate from the provisional MacActionVM timers.
 */
void PO_Input_Poll(u8 *ram, u16 ram_size, u8 buttons);
void PO_Input_SelectFight(u8 *ram, u16 ram_size);
