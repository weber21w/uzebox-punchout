#include "PunchOutNativeGlyph.h"

u16 PO_NativeGlyph_LineState(PO_NativeGlyph *g,u8 band,u8 scroll,u8 *scratch,u8 high){
    if(!g || !scratch || g->actor>1 || g->bank>3 || high>1)return PO_NATIVE_GLYPH_UNKNOWN;
    u8 start,coarse=scroll>>3;
    if(!g->actor){
        if(band<11 || band>27)return PO_NATIVE_GLYPH_UNKNOWN;
        /* Row11 has an FD prefix only below coarse22; otherwise preserve
         * the post-sprite latch. Rows12..27 fetch a fixed FE at NT0 column0
         * before either Mac strip (columns3 or1).
         */
        if(band==11){if(coarse<22)high=0;}
        else high=1;
        start=band==27?33:35;
    }else if(band==24){
        /* NT1 columns0..23 are fixed FE. A viewport beginning within the
         * mutable strip instead inherits the actual post-sprite latch.
         */
        start=24;
        if(coarse<24)high=1;
    }else{
        if(band<17 || band>22)return PO_NATIVE_GLYPH_UNKNOWN;
        /* The fixed NT0 prefix sets FE; only the five Mac tiles can change
         * it before the referee starts at column8. Use caller scratch before
         * Load replaces it, keeping these five bytes off the AVR stack.
         */
        PO_NativeGlyph_ShadowRead((band-11)*5,scratch,5);
        high=1;
        for(u8 i=0;i<5;++i){
            if(scratch[i]==253)high=0;
            if(scratch[i]==254)high=1;
        }
        start=40;
    }
    if(!PO_NativeGlyph_Load(g,band,scratch))return PO_NATIVE_GLYPH_UNKNOWN;
    g->high=high;
    u8 skip=0;
    if(start>coarse && start-coarse>=34){
        g->first=g->count;g->count=0;return 0;
    }
    if(coarse>start){
        skip=coarse-start;
        if(skip>=g->count){g->first=g->count;g->count=0;return 0;}
        g->tiles+=skip;g->palettes+=skip;g->count-=skip;
    }
    u16 result=PO_NativeGlyph_Select(g);
    g->first+=skip;
    return result;
}

u16 PO_NativeGlyph_State(PO_NativeGlyph *g,u8 band,u8 scroll,u8 *scratch){
    return PO_NativeGlyph_LineState(g,band,scroll,scratch,band==11?0:1);
}
