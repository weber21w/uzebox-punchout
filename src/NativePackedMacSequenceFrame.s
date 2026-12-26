/* Use the complete ASM sequence inside the already verified packed stage. */
#define PO_NativePackedMac_Frame PO_NativePackedMacSequence_MacFrame
#define PO_MacSequence_Frame PO_NativePackedMacSequence_Frame
#include "NativePackedMacFrame.s"
