#pragma once

/* Private resident-frame VM, paired with PO_ATLAS_RENDERER=1 and diagnostics
 * disabled. Capture fields20..43 have no compiled consumers. Bytes20..39
 * become ready, match, aligned virtual address and16 immutable ROM bytes.
 * Clear/Reset invalidate by clearing the original44-byte VM. */
#define PO_FRAME_CACHE_READY 183
#define PO_FRAME_CACHE_AT 20
#define PO_FRAME_CACHE_DATA 24
#define PO_FRAME_CACHE_END 40

#ifndef __ASSEMBLER__
#include <stddef.h>
#include <PunchOutFrameCommandVM.h>
#if !defined(PO_ATLAS_RENDERER) || PO_ATLAS_RENDERER != 1 || !defined(PO_DIAGNOSTICS) || PO_DIAGNOSTICS != 0
#error Private frame cache requires atlas core with diagnostics disabled
#endif
_Static_assert(sizeof(PO_FrameCommandVM)==44,"frame VM ABI");
_Static_assert(offsetof(PO_FrameCommandVM,stream)==4,"frame stream ABI");
_Static_assert(offsetof(PO_FrameCommandVM,last_92)==PO_FRAME_CACHE_AT,"dead capture ABI");
_Static_assert(offsetof(PO_FrameCommandVM,last_9d)==43,"dead capture extent");
u8 PO_NativeFrameScript_Read(PO_FrameCommandVM *vm,u8 pc);
#endif
