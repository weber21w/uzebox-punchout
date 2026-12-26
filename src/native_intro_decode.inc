/* Prototype: apply lossless native-state deltas without materializing zeros.
 * The renderer and decoder share po_lines; offsets 276..285 are decoder state.
 */
static void native_begin(void){
    scene_read(0,sector,64);
    uint16_t source=word(sector+20),history=word(sector+28);
    native_state->left=dword(sector+58);
    native_state->base=word(sector+24);
    native_state->frames=0;native_state->run=0;
    po_stream_left=(native_state->left+255)>>8;
    inflate_start(source,history,(uint16_t)1<<sector[56]);
    po_bank=0;
}
static void native_step(void){
    uint16_t pos=0;
    while(pos<2345){
        if(!native_state->run){
            uint8_t token=inflate_byte();
            native_state->run=(token&127)+1;
            native_state->literal=token&128;
        }
        uint16_t left=2345-pos;
        uint8_t take=left<native_state->run?left:native_state->run;
        if(native_state->literal){
            scene_read(native_state->base+pos,po_lines+320,take);
            for(uint8_t i=0;i<take;++i)po_lines[320+i]+=inflate_byte();
            uint8_t epoch;
            do{epoch=po_epoch;SpiRamWriteFrom(0,native_state->base+pos,po_lines+320,take);}while(epoch!=po_epoch);
        }
        native_state->run-=take;pos+=take;
    }
    ++native_state->frames;
    po_scene=250;
}
