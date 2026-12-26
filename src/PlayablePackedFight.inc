/* Include after the video scratch declarations. The generated span table maps
 * packed offsets to SPI addresses after the entrance has retired. */
#define PACKED_CACHE_PAGES 8
#ifndef PO_PACKED_LITERAL_ONLY
static uint16_t packed_cached_pages[PACKED_CACHE_PAGES];
static uint8_t packed_cache_next;
#endif
#ifdef PO_PACKED_FAST_DECODE
extern uint8_t PB_UnpackFight(uint16_t size,uint16_t bytes,uint8_t epoch);
#endif
#ifdef PO_PREPARE_OPENING_UPDATE
static uint8_t packed_direct_only;
#endif
#ifdef PO_TRACE_PACKED_FIGHT
volatile uint16_t packed_cache_misses;
volatile uint8_t packed_table_pages[4];
#endif

static void packed_read(uint32_t offset,uint8_t *dst,uint16_t count){
    for(uint8_t i=0;i<sizeof packed_spans/sizeof *packed_spans && count;++i){
        uint16_t length=pgm_read_word(&packed_spans[i].length);
        if(offset>=length){offset-=length;continue;}
        uint32_t address=pgm_read_dword(&packed_spans[i].address)+offset;
        uint16_t n=length-offset;
        if(n>count)n=count;
        scene_read(address,dst,n);
        dst+=n;count-=n;offset=0;
    }
}

static uint8_t packed_decode(uint32_t source,uint16_t bytes,uint16_t size,uint8_t epoch){
    /* Refill in chunks to fit the raster's existing 448-byte scratch. */
    uint16_t loaded=0,at=0,out=0;
    uint8_t tokens=0,flags=0,available=0;
    while(out<size){
        if(!available){
            uint16_t n=bytes-loaded;
            if(n>64)n=64;
            if(!n)return 0;
            packed_read(source+loaded,po_lines+256,n);
            if(epoch!=po_epoch)return 0;
            loaded+=n;available=n;at=0;
        }
        uint8_t value=po_lines[256+at++];--available;
        if(!tokens){flags=value;tokens=8;continue;}
        if(!(flags&1)){po_lines[out++]=value;}
        else{
            uint8_t token[2];
            /* Match length is in the second byte, fetched before the optional third. */
            uint8_t need=1;
            for(uint8_t i=0;i<need;++i){
                if(!available){
                    uint16_t n=bytes-loaded;
                    if(n>64)n=64;
                    if(!n)return 0;
                    packed_read(source+loaded,po_lines+256,n);
                    if(epoch!=po_epoch)return 0;
                    loaded+=n;available=n;at=0;
                }
                token[i]=po_lines[256+at++];--available;
                if(i==0 && (token[0]>>6)==3)need=2;
            }
            uint16_t distance=(((uint16_t)(token[0]&63)<<8)|value)+1;
            uint16_t length=(token[0]>>6)+3;
            if(length==6)length+=token[1];
            if(distance>out || length>size-out)return 0;
            while(length--){po_lines[out]=po_lines[out-distance];++out;}
        }
        flags>>=1;--tokens;
    }
    return loaded-available==bytes;
}

void PO_ReadPackedFight(uint32_t address,void *data,uint16_t count){
    uint8_t *dst=data;
    if(address<32768 || address-32768+count>PACKED_FIGHT_SIZE)goto invalid;
    address-=32768;
#ifdef PACKED_TABLE_START
#ifndef PO_PACKED_VM_ONLY
    if(address+count<=PACKED_HEADER_BYTES){
        packed_read(PACKED_HEADER_OFFSET+address,dst,count);
        return;
    }
#endif
    if(address>=PACKED_TABLE_START){
        scene_read(PACKED_TABLE_ADDRESS+address-PACKED_TABLE_START,dst,count);
        return;
    }
#endif
#ifdef PO_PACKED_LITERAL_ONLY
    /* This mode only uses the literal header and VM spans above. Reclaim
     * the unused page-cache state, and reject unprepared graphics reads. */
    goto invalid;
#else
#ifdef PO_PREPARE_OPENING_UPDATE
    /* The inflater owns po_lines and the history pages during the entrance. */
    if(packed_direct_only)goto invalid;
#endif
    while(count){
        uint16_t page=address>>8;
#ifdef PO_TRACE_PACKED_FIGHT
        if(page>=304 && page<336)
            packed_table_pages[(page-304)>>3]|=1<<(page&7);
#endif
        uint16_t n=256-(uint8_t)address;
        if(n>count)n=count;
        uint8_t slot=0;
        while(slot<PACKED_CACHE_PAGES && packed_cached_pages[slot]!=page+1)++slot;
        if(slot==PACKED_CACHE_PAGES){
#ifdef PO_TRACE_PACKED_FIGHT
            ++packed_cache_misses;
#endif
            slot=packed_cache_next++ & (PACKED_CACHE_PAGES-1);
            uint8_t entry[8];
            packed_read(PACKED_FIGHT_OFFSET+12+page*8,entry,sizeof entry);
            uint32_t source=PACKED_FIGHT_OFFSET+dword(entry);
            uint16_t bytes=word(entry+4),flags=word(entry+6),size=flags&32767;
            if(!size || size>256 || !bytes || bytes>256 || ((flags&32768) && bytes!=size))
                goto invalid;
            for(;;){
                uint8_t epoch=po_epoch;
                uint8_t ok=1;
                if(flags&32768)packed_read(source,po_lines,size);
                else {
#ifdef PO_PACKED_FAST_DECODE
                    if(bytes<=192){
                        packed_read(source,po_lines+256,bytes);
                        ok=epoch==po_epoch && PB_UnpackFight(size,bytes,epoch);
                    }else
#endif
                        ok=packed_decode(source,bytes,size,epoch);
                }
                if(epoch!=po_epoch)continue;
                if(!ok)goto invalid;
                SpiRamWriteFrom(1,PACKED_CACHE-65536+(uint16_t)slot*256,po_lines,size);
                if(epoch==po_epoch)break;
            }
            packed_cached_pages[slot]=page+1;
        }
        scene_read(PACKED_CACHE+(uint16_t)slot*256+(uint8_t)address,dst,n);
        dst+=n;address+=n;count-=n;
    }
    return;
#endif
invalid:
    po_error=30;
    memset(dst,0,count);
}
