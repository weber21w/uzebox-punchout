/* Logical NES-size API, using the port's existing 816-byte packed RAM. */
#define PO_NativeMacInput_Poll PO_NativeMacPackedInput_Poll
#define PO_NativeMacInput_SelectFight PO_NativeMacPackedInput_SelectFight
#include "NativeMacPackedInputBase.inc"
