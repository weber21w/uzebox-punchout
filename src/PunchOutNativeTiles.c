#include "PunchOutNativeTiles.h"
#include "PunchOutNativeTileStorage.h"

u8 PO_NativeTiles_ShadowIndex(u16 address) {
    u16 delta=address-0x2163;
    if(delta<19*32 && (delta&31)<5) return (delta>>5)*5+(delta&31);
    delta=address-0x2228;
    if(delta<6*32 && (delta&31)<17) return 95+(delta>>5)*17+(delta&31);
    delta=address-0x2361;
    if(delta<2) return 197+delta;
    if(address==0x2368) return 199;
    delta=address-0x23E3;
    if(delta<3) return 200+delta;
    delta=address-0x2718;
    if(delta<8) return 203+delta;
    return 255;
}

u8 PO_NativeTiles_Consume(u8 *r, u16 size) {
    u16 source, address, increment;
    u8 index=0, control=0;
    if(!r || size<0x6A) return PO_NATIVE_TILES_BAD_MEMORY;
    if(!r[0x60] || (r[0x60]&0x80)) return PO_NATIVE_TILES_OK;
    r[0x60]=0;
    source=r[0x66]|((u16)r[0x67]<<8);
    address=(r[0x63]|((u16)r[0x64]<<8))&0x3FFF;
    increment=(r[0x10]&4)?32:1;
    /* A genuine stream terminates within one 256-byte Y-index window. An
     * invalid stream may have emitted writes before LIMIT; it is not retried.
     */
    for(u16 steps=0;steps<256;++steps) {
        u8 value=PO_NativeTiles_Read(source+index++);
        if(control) {
            control=0;
            if(value==0xFD) {
                r[0x69]=PO_NativeTiles_Read(source+index);
                return PO_NATIVE_TILES_OK;
            }
            if(value==0xFE) {
                u8 count=PO_NativeTiles_Read(source+index++);
                u8 carry=0;
                value=PO_NativeTiles_Read(source+index++);
                /* Match the entry points into $80AE..$80F4, including ADC's
                 * carry across tile FF. Valid ROM runs use counts 4..15.
                 */
                if(count<4) count=4;
                if(count>15) count=15;
                do {
                    u16 sum;
                    PO_NativeTiles_Write(address,value);
                    address=(address+increment)&0x3FFF;
                    sum=(u16)value+1+carry;
                    value=sum;carry=sum>>8;
                } while(--count);
                continue;
            }
            /* INC $63 deliberately does not carry into $64. */
            ++r[0x63];
            address=(r[0x63]|((u16)r[0x64]<<8))&0x3FFF;
        }
        if(value) {
            PO_NativeTiles_Write(address,value);
            address=(address+increment)&0x3FFF;
        } else control=1;
    }
    return PO_NATIVE_TILES_LIMIT;
}
