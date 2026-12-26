/* Preserved pre-assembly HUD row loop for isolated AVR cycle comparison. */
#include <stdint.h>
#include <avr/pgmspace.h>
extern const uint8_t po_ring_codes[] PROGMEM;
extern const uint8_t po_ring_inverse[] PROGMEM;
void PO_RingGlyphBaseline(uint8_t *pixels,uint16_t glyph,uint8_t shift){
    uint8_t colors0=glyph>>8,colors1=glyph;
    uint8_t j=0,n=shift,code=shift?pgm_read_byte(po_ring_codes+pixels[0])/(shift==1?25:5):0;
    for(uint8_t i=0;i<8;++i){
        uint8_t packed;
        if(i<4){packed=colors0;colors0<<=2;}
        else{packed=colors1;colors1<<=2;}
        code=code*5+(packed>>6);
        if(++n==3){pixels[j++]=pgm_read_byte(po_ring_inverse+code);n=code=0;}
    }
    if(n){
        uint8_t factor=n==1?25:5;
        code=code*factor+pgm_read_byte(po_ring_codes+pixels[j])%factor;
        pixels[j]=pgm_read_byte(po_ring_inverse+code);
    }
}
