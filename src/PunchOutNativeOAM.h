#ifndef PO_NATIVE_OAM_H
#define PO_NATIVE_OAM_H
#include "PunchOutNativeContact.h"
#ifndef PO_NATIVE_OAM_PACKED
#define PO_NATIVE_OAM_PACKED 0
#endif

/* Original $C890 working-OAM producer. RAM has logical native addresses;
 * OAM is a distinct caller-owned persistent256-byte page. With
 * PO_NATIVE_OAM_PACKED=1, RAM physically occupies PO_PACKED_BYTES (816) and
 * uses PlayableStorage's exact native address map. Unretained RAM accesses
 * fail with3 instead of returning an approximate value. logical_size still
 * describes the original$800-byte address space. Do not reset OAM
 * between calls: several record families transform the preceding pose.
 * The ROM-only callback must not mutate RAM/OAM and must supply exact bytes.
 * Data reads below$2000 use native RAM/OAM mirroring, not the callback.
 * The 6502 hardware-stack page is not reproduced by native C calls.
 *
 * Returns0 on success,1 on invalid arguments,2 on malformed control loop,
 * 3 on unsupported data access. Failure may follow earlier working mutations.
 * This does not perform original DMA, publish visible OAM, snapshot palette/
 * mapper state, protect a working buffer or integrate with the game frame.
 * Source RAM/OAM/context must survive video interrupts. No static SRAM.
 */
u8 PO_NativeOAM_Update(u8 *ram,u16 logical_size,u8 *oam,void *context,PO_ContactRead read);
#endif
