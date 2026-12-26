#include <stdint.h>
extern uint8_t po_lines[448],po_commands[152][6];extern volatile uint8_t po_epoch;
uint8_t PO_DecodePoseBaseline(uint8_t height,uint8_t epoch){
    volatile uint8_t *scratch=po_lines;
    /* Only SPI fields are decoded. Executable pointers stay valid throughout
     * an interruption; retry this short decoding stage, not the whole pose. */
    for(uint8_t channel=0;channel<3;++channel){
        uint8_t *dest=(uint8_t*)po_commands+channel,*end=dest+(uint16_t)height*6;
        while(dest<end){
            uint8_t token=*scratch++;
            if(token&128){
                uint8_t n=(token&127)+3;uint16_t distance=(uint16_t)*scratch++*6;
                if(epoch!=po_epoch)return 0;
                do{*dest=dest[-distance];dest+=6;}while(--n);
            }else{
                if(epoch!=po_epoch)return 0;
                do{*dest=*scratch++;dest+=6;}while(--token);
            }
        }
        uint8_t previous=0;
        for(dest=(uint8_t*)po_commands+channel;dest<end;dest+=6){previous+=*dest;*dest=previous;}
    }
    if(epoch!=po_epoch)return 0;
return 1;
}
