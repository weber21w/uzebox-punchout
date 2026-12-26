static void ring_restore(void);
/* Rendering is disabled while the old common source is repurposed. */
static void ring_init(uint32_t source,uint32_t destination){
    po_ring_base=destination;
    inflate_start(source+4,destination,0);po_anim=source+4;po_bank=destination>>16;
    for(uint8_t n=0;n<PO_RING_BLOCKS;++n)inflate_block();
    ring_restore();
}
static void ring_restore(void){
    uint8_t *palette=(uint8_t *)(((uint16_t)&po_storage+255)&0xff00);
    po_ring_palette=(uint16_t)palette>>8;
    memcpy_P(palette,po_ring_first,PO_RING_COLORS);
    memcpy_P(palette+256,po_ring_second,PO_RING_COLORS);
    memcpy_P(palette+144,po_ring_third,PO_RING_COLORS);
    po_mac_fade[0]=114;po_mac_fade[1]=183;po_mac_fade[2]=23;po_mac_fade[3]=255;
    memset(ring_last,255,25);
}
