/* Isolated reuse test: PIA0 at SPI 0, unchanged PFA4 at SPI 32768.
 * Place each entrance pose in the existing fight scanout's supported area.
 * Upper-ring/background composition is deliberately not implemented here.
 */
static void shared_intro_prepare(void){
    scene_read(8,sector,2);
    uint16_t directory=word(sector);
    scene_read(directory+(uint16_t)po_pose*22,sector,22);
    uint8_t rows=sector[1];uint16_t source=word(sector+2),count=word(sector+4);
    po_blue=sector[6];
    for(uint16_t i=0;i<256;++i)po_palette[i]=sector[6+(i>>4)];
shared_retry:
    scene_read(source,po_lines,count);
    uint8_t epoch=po_epoch;volatile uint8_t *scratch=po_lines;
    for(uint8_t channel=0;channel<3;++channel){
        uint8_t *dest=(uint8_t*)po_commands+channel,*end=dest+(uint16_t)rows*6;
        while(dest<end){
            uint8_t token=*scratch++;
            if(token&128){
                uint8_t n=(token&127)+3;uint16_t distance=(uint16_t)*scratch++*6;
                if(epoch!=po_epoch)goto shared_retry;
                do{*dest=dest[-distance];dest+=6;}while(--n);
            }else{
                if(epoch!=po_epoch)goto shared_retry;
                do{*dest=*scratch++;dest+=6;}while(--token);
            }
        }
        uint8_t previous=0;
        for(dest=(uint8_t*)po_commands+channel;dest<end;dest+=6){previous+=*dest;*dest=previous;}
    }
    if(epoch!=po_epoch)goto shared_retry;
    scene_read(32768UL+24,sector,4);uint32_t empty=dword(sector);
    uint16_t blank=pgm_read_word(po_mac_rows);
    for(uint8_t y=0;y<152;++y){
        uint8_t *cmd=(uint8_t*)po_commands+(uint16_t)y*6;
        if(y>=rows){cmd[0]=empty;cmd[1]=empty>>8;cmd[2]=64|((empty>>16)<<7);}
        else{uint8_t flags=cmd[2];int8_t x=(flags&127)-(flags&64?128:0);cmd[2]=(flags&128)|(x+64);}
        uint8_t saved=SREG;cli();cmd[3]=blank;cmd[4]=blank>>8;SREG=saved;cmd[5]=88;
    }
    memset(po_lines,po_blue,sizeof(po_lines));
    do{epoch=po_epoch;ring_init();}while(epoch!=po_epoch);
    po_mac_color=0;po_scene=0;po_loading=0;po_enabled=1;
}
