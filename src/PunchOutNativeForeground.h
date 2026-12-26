#pragma once
#include "PunchOutNativeRow.h"

/* Exact translation-independent source-pixel key. This does not replace the
 * priority-aware foreground key used when composing Mac/referee pixels.
 * Result: anchor X, phase shift, sprite count, left clip, right clip, then four bytes per
 * contributing sprite in OAM order: bank, tile, (phase<<2)|(attr&0xc3), X-anchor.
 * The pattern row is phase +/- ((fineY+phase_shift)&7) according to vertical flip.
 * The index compares bytes starting at count; anchor is only a translation.
 * A query never uses a source capture, frame number, or controller history.
 */
#define PO_NATIVE_FOREGROUND_MAX_BYTES 249

/* Returns 5+4*count, zero for no active foreground sprites, or ROW_BAD.
 * Invalid input/insufficient capacity leaves the output unchanged. The
 * caller owns stable OAM and scratch; source/output may not overlap.
 * No static SRAM or source pixels are allocated by this operation.
 */
u16 PO_NativeForeground_Key(const PO_NativeRowSource *source,u8 *to,u16 capacity);
