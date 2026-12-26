/* Link instead of the packed C sequence object in the actual game core.
 * Existing MacMotionSequence callers keep their clear/pose/mirror scheduling.
 */
#include "NativePackedMacSequence.s"
.global PO_MacSequence_Frame
.type PO_MacSequence_Frame,@function
.set PO_MacSequence_Frame,PO_NativePackedMacSequence_Frame
