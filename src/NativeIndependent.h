#pragma once
#include "PunchOutNativeRowPredict.h"
/* PN54/NR54 prototype only. Image/metadata remain immutable for the reader's
 * initialized lifetime. Decode validates the complete offset table and the
 * selected independent program; other programs do not contribute predictors.
 * Output16 is atomic on failure. Caller owns disjoint state/cache/output.
 * Logical burst scratch is private, and can be partial on a failed read.
 */
u8 PO_NativeIndependent_Read(PO_NativeRowStorage*,u16 logical,u8 *to,u8 bytes);
u8 PO_NativeIndependent_Decode(PO_NativeRowStorage*,u16 address,u8 bytes,u8 count,u8 selected,PO_NativeRowProgram*);
