#pragma once
#include "PunchOutMacSequence.h"
#include "PlayableStorage.h"

/* Full bank-$0B command processor in ASM for the existing816-byte packed
 * state. Logical size and error/fallthrough semantics match the C sequence.
 * Script reads use the original PO_MacMotionRead sparse SPI callback.
 * PO_MAC_SEQUENCE_TRACE controls only the existing optional dispatch trace.
 */
u8 PO_NativePackedMacSequence_Frame(u8 *ram,u16 logical_size);
