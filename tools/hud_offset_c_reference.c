/* Former crowd HUD conversion passes, retained for linked AVR comparison. */
#include <stdint.h>
extern void PO_RingGlyphLegacy(uint8_t *,uint16_t,uint8_t);
void PO_RingGlyphWrapped(uint8_t *pixels,uint16_t glyph,uint8_t shift){
    uint8_t count=3+(shift==2);
    for(uint8_t i=0;i<count;++i)pixels[i]-=64;
    PO_RingGlyphLegacy(pixels,glyph,shift);
    for(uint8_t i=0;i<count;++i)pixels[i]+=64;
}
