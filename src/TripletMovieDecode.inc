/* UI TMI6 decoder. Consume cached headers in place; palette records never
 * need a synthetic 24-bit address flag or a copied six-byte header. */
static void tm_decode(void){
    if(!tm_state){
        if(tm_have<2)return;
        tm_cache(2);tm_due=word(sector+tm_cache_at);tm_consume(2);tm_state=1;
    }
    if(tm_state!=1 || !tm_have)return;
    tm_cache(tm_have<6?tm_have:6);const uint8_t *header=sector+tm_cache_at;
    uint8_t tag=header[0];
    if(!tag || tag==255){tm_consume(1);tm_state=tag==255?3:2;return;}
    if(tm_have<4)return;
    if((tag&127)==82){
        if(tm_have<6)return;
        uint8_t n=header[3]&127;if(!n || n>80)tm_fail(44);
        uint16_t target=word(header+1),source=word(header+4);uint8_t source_bank=header[3]>>7;
        tm_consume(6);uint8_t *copy=sector+256;
        tm_read(source_bank,source,copy,n);tm_write(tag>>7,target,copy,n);return;
    }
    uint8_t palette=tag==128,n=palette?header[1]:tag&127,bytes=palette?4:3;
    if(tm_have<(uint16_t)n+bytes)return;
    uint16_t offset=word(header+(palette?2:1));tm_consume(bytes);
    tm_cache(n);const uint8_t *data=sector+tm_cache_at;tm_consume(n);
    if(palette){if(offset+n>768)tm_fail(42);memcpy(po_palette+offset,data,n);}
    else tm_write(tag>>7,offset,data,n);
}
