#include "PunchOutNativeGlyphExtend.h"
#include "PlayableStorage.h"

extern volatile u8 po_error;

u8 PO_NativeGlyphExtension_Read(u16 offset){
    if(offset>=PO_NATIVE_GLYPH_EXTENSION_BYTES){po_error=32;return 0;}
    return PO_TableByte((const void *)(PO_NATIVE_GLYPH_EXTENSION_VIRTUAL+offset));
}
