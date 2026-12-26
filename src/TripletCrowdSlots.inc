/* Eight resident slots, searched by the complete key and replaced by age.
 * CW.base's low byte remains the inverse-color shift. Its high byte holds
 * the last slot plus one, so same-front reuse can refresh that slot cheaply.
 * Header byte six is the update timestamp; byte seven stays reserved. */
static void crowd_stamp(uint16_t slot){
    CW_OUT[6]=(uint8_t)po_ticks;crowd_write(0,slot+6,CW_OUT+6,1);
    CW->base=((uint16_t)(PO_TripletCrowdSlotIndex(slot)+1)<<8)|(uint8_t)CW->base;
}
static uint32_t crowd_slot(int16_t top){
#ifdef PO_T3_STATIC_CROWD
    uint32_t seed=crowd_seed(top);
    if(seed){crowd_read(seed>>16,seed,CW_OUT,8);return seed|0xC0000000UL;}
#endif
    uint16_t selected=PO_TripletCrowdSlot(0);
    uint8_t oldest=0,empty=0,now=po_ticks,start=CW->base>>8;
    if(start)--start;
    for(uint8_t n=0;n<8;++n){
        uint16_t slot=PO_TripletCrowdSlot((start+n)&7);
        crowd_read(0,slot,CW_OUT,8);
        if(CW_OUT[0]==165){
            if(CW_OUT[1]==po_pose && CW_OUT[2]==(uint8_t)po_x && (int16_t)word(CW_OUT+3)==top)return slot|0x80000000UL;
            if(CW_OUT[7]&128)continue; /* Immutable loader-provided seed. */
            uint8_t age=now-CW_OUT[6];
            if(!empty && age>=oldest){oldest=age;selected=slot;}
        }else if(!empty){empty=1;selected=slot;}
    }
    return selected;
}
