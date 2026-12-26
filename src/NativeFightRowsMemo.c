/* Select instead of NativeFightRowsOverlay.c. The row semantics are identical;
 * only live glyph classification within an immutable preparation is memoized.
 */
#include "NativeFightRowsMemo.h"
#include "PunchOutNativeGlyphExtend.h"

extern u16 PO_NativeFightGlyph_MemoProbe(PO_NativeGlyph*,u8 band,u8 scroll,
    u8 *work,u8 high);
extern void PO_NativeFightGlyph_MemoStore(PO_NativeGlyph*,u8 band,u8 scroll,
    u8 *work,u8 high,u16 id,u8 epoch);

static u16 memo_glyph(PO_NativeGlyph *g,u8 band,u8 scroll,u8 *work,u8 high){
    u8 epoch=PO_NativeRowStorage_Epoch();
    u16 id=PO_NativeFightGlyph_MemoProbe(g,band,scroll,work,high);
    if(id==PO_NATIVE_GLYPH_UNKNOWN){
        id=PO_NativeGlyph_LineStateExtended(g,band,scroll,work,high);
        if(id!=PO_NATIVE_GLYPH_UNKNOWN)
            PO_NativeFightGlyph_MemoStore(g,band,scroll,work,high,id,epoch);
    }
    return id;
}

#undef PO_NATIVE_FIGHT_ROW_WORK_BYTES
#define PO_NATIVE_FIGHT_ROW_WORK_BYTES PO_NATIVE_FIGHT_MEMO_WORK_BYTES
#define PO_NativeFightRows_Build PO_NativeFightRows_MemoBuild
#define PO_NativeGlyph_LineStateExtended memo_glyph
#include "NativeFightRowsOverlay.c"
