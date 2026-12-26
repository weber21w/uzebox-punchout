#include "PunchOutNativeGlyphExtend.h"

#define GLYPH_READ PO_NativeGlyphExtension_Read
#define GLYPH_SELECTOR select_extension
#define GLYPH_LINKAGE static
#define GLYPH_LIMIT PO_NATIVE_GLYPH_EXTENSION_BYTES
#include "PunchOutNativeGlyphSelect.inc"

u8 PO_NativeGlyph_ExtensionValid(void){
    u16 original=PO_NativeGlyph_Read(0)|((u16)PO_NativeGlyph_Read(1)<<8);
    u16 extra=PO_NativeGlyphExtension_Read(0)|((u16)PO_NativeGlyphExtension_Read(1)<<8);
    return original && original<=512 && extra && extra<=512-original;
}

u16 PO_NativeGlyph_SelectExtended(PO_NativeGlyph *g){
    u16 id=PO_NativeGlyph_Select(g);
    if(id!=PO_NATIVE_GLYPH_UNKNOWN || !g || !g->tiles || !g->palettes ||
       g->count>17 || g->bank>3 || g->high>1 || g->actor>1)return id;
    if(!PO_NativeGlyph_ExtensionValid())return PO_NATIVE_GLYPH_UNKNOWN;
    return select_extension(g);
}

u16 PO_NativeGlyph_LineStateExtended(PO_NativeGlyph *g,u8 band,u8 scroll,u8 *scratch,u8 high){
    u16 id=PO_NativeGlyph_LineState(g,band,scroll,scratch,high);
    if(id!=PO_NATIVE_GLYPH_UNKNOWN || !g || !scratch || g->actor>1 || g->bank>3 || high>1 ||
       (!g->actor && (band<11 || band>27)) ||
       (g->actor && band!=24 && (band<17 || band>22)))return id;
    /* Valid LineState calls have loaded/viewport-adjusted these pointers.
     * Select normalizes relative to that view; restore the physical bias.
     */
    u8 skip=g->tiles-scratch;
    if(!PO_NativeGlyph_ExtensionValid())return PO_NATIVE_GLYPH_UNKNOWN;
    id=select_extension(g);g->first+=skip;return id;
}

u16 PO_NativeGlyph_StateExtended(PO_NativeGlyph *g,u8 band,u8 scroll,u8 *scratch){
    return PO_NativeGlyph_LineStateExtended(g,band,scroll,scratch,band==11?0:1);
}
