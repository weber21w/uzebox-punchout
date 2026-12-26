/* Immutable crowd records are outside the eight mutable cache slots. The
 * extra-header directory is count + seven-byte (pose,x,top,address24) keys.
 * Zero entries is valid for opponents without precomputed records. */
static uint32_t crowd_seed(int16_t top){
    crowd_read(0,(uint16_t)PO_T3_EXTRA+394,CW_OUT,1);
    uint8_t count=CW_OUT[0];if(!count || count>16)return 0;
    uint8_t epoch;uint32_t found;
    do{
        epoch=po_epoch;found=0;
        /* One transfer avoids a separate SPI transaction for every key.
         * The raster clears po_lines, so consume and check the whole table
         * within the same epoch before accepting either a hit or a miss. */
        crowd_read(0,(uint16_t)PO_T3_EXTRA+395,po_lines,(uint16_t)count*7);
        const uint8_t *key=po_lines;
        for(uint8_t n=0;n<count;++n,key+=7){
            if(key[0]==po_pose && key[1]==(uint8_t)po_x && (int16_t)word(key+2)==top){
                found=word(key+4)|((uint32_t)key[6]<<16);break;
            }
        }
        __asm__ __volatile__("":::"memory");
    }while(epoch!=po_epoch);
    return found;
}
