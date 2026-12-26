#pragma once
#include "NativeMapperBatch.h"
#include "PunchOutNativeRow.h"
#include "NativeActorDecode.h"

/* Versioned mapper plus foreground candidate groups. Same432/448 arena:
 * final mapper high bits398..427; 18 body-band masks370..387 replace dead
 * override bits only AFTER finalization. Header428 has0xC0|height. No new
 * static/SPI allocation. Mandatory Begin for every immutable OAM/shadow/image.
 */
u8 PO_NativeFieldBatch_Begin(u8 *work,u16 capacity,const u8 *oam,
    u8 height,u8 top,u8 bottom);
u8 PO_NativeFieldBatch_LineHigh(const u8 *work,const u8 *oam,u8 y,
    u8 height,u8 top,u8 bottom);

/* Exact SoloMac foreground key (explicit2-byte empty header), natural OAM
 * order/all61 port sprites. Full307-byte destination required; source/output
 * and live cache/output must be disjoint. Source.scroll is the resolved
 * sprite-zero viewport, not necessarily Begin's bottom viewport.
 * Invalid arguments/cache on entry returnFFFF without output changes. The
 * caller still checks final field admission: like the original raw foreground
 * scanner, this function can be interrupted after writing private scratch.
 */
u16 PO_NativeFieldForeground(const PO_NativeRowSource*,u8 *to,u16 capacity,
    const u8 *work);

u8 PO_NativeFightRows_FieldBuild(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u16 fallback_id,u8 fallback_x,u8 *work,u16 capacity,
    PO_NativeDirectRow *to);
