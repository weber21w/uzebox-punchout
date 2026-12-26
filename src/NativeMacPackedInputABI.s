/* Drop-in packed-runtime object: link this instead of PunchOutInput.c.
 * The aliases add no trampoline, call or flash bytes. */
#include "NativeMacPackedInput.s"
.global PO_Input_Poll
.type PO_Input_Poll,@function
.set PO_Input_Poll,PO_NativeMacPackedInput_Poll
.global PO_Input_SelectFight
.type PO_Input_SelectFight,@function
.set PO_Input_SelectFight,PO_NativeMacPackedInput_SelectFight
