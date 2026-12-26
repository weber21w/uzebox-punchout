/* Preserve each $B069 call boundary; several records share one clock second. */
extern u8 PO_MacMotionRead(void *context,u8 bank,u16 address);
void PO_FightProfileFrame(PunchOutCore *po){
    u8 *r=po->ram;
    u16 remaining=(u16)po->clock_min*60+po->clock_sec;
    PO_RamWrite8(po,0x311,12+remaining);
    u8 initialize=r[0x30]!=po->round || !(r[0x31]|r[0x32]);
    if(initialize){
        for(u8 i=0;i<96;++i)PO_RamWrite8(po,0x5A0+i,
            PO_MacMotionRead(po,r[2],po->opponent_rom_ptr4+i));
        for(u8 i=0;i<4;++i)r[0x31+i]=PO_RamRead8(po,0x5E8+i);
        r[0x30]=po->round;r[0x36]=0;
    }
    /* Initialization occurs during the original entrance, before handoff.
     * Finish its untimed setup here; live fields execute exactly one call. */
    for(u8 count=0;count<32;++count){
        u8 lo=r[0x31],hi=r[0x32];
        u8 error=PO_NativeOpponent_Profile(r,PO_RAM_SIZE,po,PO_MacMotionRead);
        if(error){r[0xCF]=error;return;}
        if(!initialize || (r[0x31]==lo && r[0x32]==hi))return;
    }
    r[0xCF]=2;
}
