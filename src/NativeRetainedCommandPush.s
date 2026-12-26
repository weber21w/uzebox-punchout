/* Complete-source variant of the paired assembly coordinator. All misses
 * remain private unresolved IDs until Finish has pinned the whole field.
 * Validation, owner guards, actor skew and postconditions are unchanged.
 * Select INSTEAD OF NativePairCommandPush.s. No metadata adapter is needed.
 */
#define PO_NativeDirectCommands_PlanMiss PO_NativeDirectCommands_DeferMiss
#include "NativePairCommandPush.s"
.section .text.PO_NativeDirectCommands_DeferMiss,"ax",@progbits
.global PO_NativeDirectCommands_DeferMiss
.type PO_NativeDirectCommands_DeferMiss,@function
PO_NativeDirectCommands_DeferMiss:
 ldi r24,2
 ret
.size PO_NativeDirectCommands_DeferMiss,.-PO_NativeDirectCommands_DeferMiss
