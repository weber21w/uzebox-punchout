#pragma once
#include "NativeReferee.h"

/* Exact Referee_Decode + physical SoloMac_Decode semantics in AVR assembly.
 * Real metadata decoding remains the original atomic predictor. Virtual
 * Mac/referee programs and every right clip preserve their original graphics.
 * No SPI writes/static SRAM. On failure, *to is unchanged.
 */
u8 PO_NativeActor_Decode(PO_NativeRowStorage*,u16 address,u8 bytes,
    u8 count,u8 index,PO_NativeRowProgram *to);

/* Same validated row API, glyph scratch reused only after classification.
 * Output overlapping work0..15 selects a private stack program instead.
 * MapperBatch_Begin and the existing448-byte workspace contract still apply.
 */
u8 PO_NativeFightRows_ActorBuild(PO_NativeRowStorage*,const PO_NativeRowSource*,
    u8 top,u8 tired,u16 fallback_id,u8 fallback_x,u8 *work,u16 capacity,
    PO_NativeDirectRow *to);
