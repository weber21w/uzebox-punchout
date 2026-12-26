#pragma once
#include "PunchOutNativeGlyph.h"

/* Optional second exact catalog. Its IDs append to the old namespace; old
 * catalog bytes, IDs, and existing row operands stay unchanged. The virtual
 * range leaves six pages before the fixed E000 ROM window. No static SRAM.
 * Load an image explicitly containing this extension before using this API.
 */
#define PO_NATIVE_GLYPH_EXTENSION_VIRTUAL 0xDA00
#define PO_NATIVE_GLYPH_EXTENSION_BYTES 1536
u8 PO_NativeGlyphExtension_Read(u16 offset);
u8 PO_NativeGlyph_ExtensionValid(void);
u16 PO_NativeGlyph_SelectExtended(PO_NativeGlyph *glyph);
u16 PO_NativeGlyph_LineStateExtended(PO_NativeGlyph *glyph,u8 band,u8 scroll,
                                    u8 *scratch,u8 incoming_high);
u16 PO_NativeGlyph_StateExtended(PO_NativeGlyph *glyph,u8 band,u8 scroll,u8 *scratch);
