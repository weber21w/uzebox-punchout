/* Execute the original contact translation so its result branches feed the
 * original Mac stream, rather than selecting independent recovery timers. */
extern u8 PO_MacMotionRead(void *context,u8 bank,u16 address);
static void FightHitRules(PunchOutCore *po){
    u8 *r=po->ram;
    u8 error=PO_NativeContact_Frame(r,PO_RAM_SIZE,po,PO_MacMotionRead);
    if(error){r[0xCF]=error;return;}
    if(r[5]==2 && po->round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT)
        PO_RoundFlow_StartMacKnockdown(&po->round_flow,r,PO_RAM_SIZE);
    else if(r[5]==1 && po->round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT)
        PO_RoundFlow_StartOpponentKnockdown(&po->round_flow,r,PO_RAM_SIZE);
    MacMotionMirrors(po);SyncGameplayFieldsFromRam(po);
}
