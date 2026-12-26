#pragma once
#include <uzebox.h>

/* Explicit integration switch. The existing playable frontend has not yet
 * supplied these ownership hooks or allocated their resident assets. */
#ifndef PO_NATIVE_VIDEO
#define PO_NATIVE_VIDEO 0
#endif
#if PO_NATIVE_VIDEO && !PO_ROM_MAC_MOTION
#error PO_NATIVE_VIDEO requires original-ROM Mac mechanics
#endif

/* Frontend-owned persistent working OAM. It must not alias live packed RAM,
 * the old crowd hash, a published raster source, or an IRQ-owned buffer. */
u8 *PO_NativeVideo_Working(void);

/* Called once after match setup. Load exact entrance-handoff OAM and graphics
 * geometry/queue registers from embedded assets. Do not replace gameplay RAM
 * or resynchronize a running bout. The production asset layout is still TBD. */
u8 PO_NativeVideo_Handoff(u8 match,u8 *ram,u16 logical_size);

/* Called after original early-field queue consumption, before gameplay and
 * before either C890 call can mutate working OAM. Complete command preparation
 * or copy the required display state before returning: retaining a pointer
 * into working OAM for a later raster is invalid. This hook must preserve RAM.
 * The native tile sink has already consumed this field's Mac drawing queue.
 * The frontend still owns HUD/crowd/palette/mapper/raster publication and must
 * establish original visible-state ordering and its whole-field budget. */
u8 PO_NativeVideo_Present(const u8 *ram,u16 logical_size);
