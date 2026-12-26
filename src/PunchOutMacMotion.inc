/* Native bank-$0B sequencing, with compatibility mirrors for the existing UI. */
static void MacMotionClock(PunchOutCore *po){
    PO_NativeFight_Clock(po->ram,PO_RAM_SIZE);
}
static void MacMotionMirrors(PunchOutCore *po){
    static const u8 actions[22] PROGMEM={0,0,0,2,2,1,1,4,10,6,5,8,7,9,3,0,10,10,10,10,10,10};
    u8 state=po->ram[0x50]&127;
    po->mac_vm.action=state<22?pgm_read_byte(actions+state):0;
    if(po->round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT)po->mac_vm.action=PO_MAC_KNOCKDOWN;
    po->mac_action=po->mac_vm.action;
    po->mac_action_timer=po->mac_vm.timer=po->ram[0x52];
    po->mac_punch_connected=po->mac_vm.punch_connected=!(po->ram[0x58]&128) && po->ram[0x58];
}
static void MacMotionSequence(PunchOutCore *po){
    u8 *r=po->ram;r[0x60]=0;
    u8 error=PO_MacSequence_Frame(r,PO_RAM_SIZE);
#if PO_NATIVE_VIDEO
    if(!error)error=PO_NativeFight_MacPose(r,PO_RAM_SIZE);
#endif
    if(error){r[0xCF]=error;return;}
#if !PO_NATIVE_VIDEO
    if(r[0x60]&128)r[0x60]=1;
#endif
    MacMotionMirrors(po);
}
static void MacFrame(PunchOutCore *po){
    PO_Input_SelectFight(po->ram,PO_RAM_SIZE);
    MacMotionSequence(po);
}
/* $B457..$B52E: native shared-queue get-up polling and refill selection. */
extern u8 PO_MacMotionRead(void *context,u8 bank,u16 address);
static void MacMotionGetupInput(PunchOutCore *po){
    u8 *r=po->ram;
    PO_GetupInput state={PO_RamRead8(po,0x3C3),PO_RamRead8(po,0x3C4),r[0x70]};
    u8 event=PO_GetupInput_Frame(&state,r,PO_RamRead8(po,0x5D2));
    PO_RamWrite8(po,0x3C3,state.remaining);PO_RamWrite8(po,0x3C4,state.decay);r[0x70]=state.pose;
    if(event&PO_GETUP_INPUT_REFILL){
        u16 address=PO_RamRead8(po,0x5D0)|((u16)PO_RamRead8(po,0x5D1)<<8);
        u8 index=r[0xC1]-0x99+PO_RamRead8(po,0x3C1);
        u8 value=PO_MacMotionRead(po,r[2],address+index);
        PO_RamWrite8(po,0x39E,PO_RamRead8(po,0x398));PO_RamWrite8(po,0x397,(value&15)*8);
        u8 hearts=((value>>4)&3)*3;
        PO_RamWrite8(po,0x321,0);PO_RamWrite8(po,0x322,hearts?hearts:1);
        PO_RamWrite8(po,0x3C5,value>>7);
        if(value&64)PO_RamWrite8(po,0x3CB,1);
        r[0x36]=2;PO_RamWrite8(po,0x3C1,PO_RamRead8(po,0x3C1)+10);
    }
    if(event&PO_GETUP_INPUT_DRAW){
        r[0x61]=state.pose;
#if PO_NATIVE_VIDEO
        /* $B4EC/$B4F0 submits and resolves the get-up pose immediately.
         * A bare ready flag would reuse the preceding pose's tile pointers. */
        r[0x60]=0x81;
        u8 error=PO_NativeFight_MacPose(r,PO_RAM_SIZE);
        if(error)r[0xCF]=error;
#else
        r[0x60]=1;
#endif
    }
}
