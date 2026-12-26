#pragma once
#include "NativeReferee.h"

/* Same Referee_Find/SoloMac_Find selection, priority/bounds and explicit-empty
 * header semantics in assembly. Unsafe/mixed/unrepresented inputs tail-call
 * the unchanged Extended_Find after the original length2 normalization.
 * Seven-byte atomic output when disjoint from mutable reader/cache, matching
 * the actual metadata API. No static RAM or SPI writes. Immutable inputs
 * and final admitted field ownership remain the producer's responsibility.
 */
u8 PO_NativeActor_Find(PO_NativeRowStorage*,const u8 *key,const u8 *foreground,
    u16 length,PO_NativeRowSelection *to);

u8 PO_NativeFightRows_AdmittedBuild(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u16 fallback_id,u8 fallback_x,u8 *work,u16 capacity,
    PO_NativeDirectRow *to);
