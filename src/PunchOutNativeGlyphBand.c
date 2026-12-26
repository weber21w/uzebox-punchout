#include "PunchOutNativeGlyph.h"

u8 PO_NativeGlyph_Load(PO_NativeGlyph *g,u8 band,u8 *scratch){
    if(!g || !scratch || g->actor>1)return 0;
    u8 count;
    if(!g->actor){
        if(band<11 || band>27)return 0;
        count=band==27?8:5;
        if(band==27){
            PO_NativeGlyph_ShadowRead(197,scratch,2);
            PO_NativeGlyph_ShadowRead(80,scratch+2,5);
            PO_NativeGlyph_ShadowRead(199,scratch+7,1);
        }else PO_NativeGlyph_ShadowRead((band-11)*5,scratch,count);
    }else{
        if(band==24){
            count=8;PO_NativeGlyph_ShadowRead(203,scratch,count);
        }else{
            if(band<17 || band>22)return 0;
            count=17;PO_NativeGlyph_ShadowRead(95+(band-17)*17,scratch,count);
        }
    }
    u8 *palettes=scratch+17;
    for(u8 i=0;i<count;++i)palettes[i]=3;
    /* All fourteen original entrances share these fixed attribute bits.
     * The three mutable referee attributes are shadow entries200..202.
     * Columns10/11 retain the fixed low quadrant of original $23E2=F7.
     */
    if(g->actor && band>=17 && band<=19){
        u8 attributes[3];PO_NativeGlyph_ShadowRead(200,attributes,3);
        if(band==17)palettes[2]=palettes[3]=1;
        for(u8 i=4;i<16;++i){
            u8 shift=((band&2)<<1)|(i&2);
            palettes[i]=(attributes[(i-4)>>2]>>shift)&3;
        }
    }
    g->tiles=scratch;g->palettes=palettes;g->count=count;g->first=255;
    return 1;
}
