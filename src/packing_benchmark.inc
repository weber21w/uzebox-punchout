/* Diagnostic harness only. No gameplay/scene routines are called here.
 * po_lines is disposable IRQ scratch: 256 output + 64 compressed input bytes.
 * All state and row/descriptor transfer buffers survive the raster interrupt.
 */
volatile uint8_t pb_request,pb_done,pb_fault,pb_mode,pb_pose,pb_height,pb_quiet;
volatile uint16_t pb_misses,pb_hits,pb_retries,pb_fields;
volatile uint32_t pb_virtual,pb_cache,pb_destination,pb_descriptor,pb_raw;
volatile uint32_t pb_map,pb_tag_base;
volatile uint8_t pb_slots,pb_next_slot;
volatile uint16_t pb_blocks;
volatile uint32_t pb_prepared;
volatile uint16_t pb_generation,pb_pressure_page;
volatile uint8_t pb_pressure_count;
volatile uint8_t pb_active_slot,pb_ready_slot,pb_ready,pb_pose_hit,pb_phase;
volatile uint8_t pb_generation_wraps;
uint8_t pb_active_pins[12] __attribute__((used,externally_visible));
uint8_t pb_build_pins[12] __attribute__((used,externally_visible));

extern uint8_t pb_pinned(uint8_t slot);
extern void pb_pin(uint8_t slot);
static uint16_t pb_tags[8];
static uint8_t pb_lru[8],pb_row[32],pb_input[32];
static uint32_t pb_stream;
static uint16_t pb_stream_left;
static uint8_t pb_stream_count,pb_stream_at;
static uint16_t pb_map_chunk;
extern uint8_t PB_Unpack(uint16_t size,uint16_t bytes,uint8_t epoch);
extern uint8_t PB_MapRows(uint8_t height,uint8_t epoch);

static void pb_map_changed(uint16_t index,uint8_t slot){
    if((index&0xffe0)==pb_map_chunk)pb_input[index&31]=slot;
}

extern void pb_read(uint32_t address,void *dst,uint16_t n);
extern void pb_write(uint32_t address,const void *src,uint8_t n);
extern uint8_t PB_ReadByte(uint32_t address);
extern void PB_WriteByte(uint32_t address,uint8_t value);

static void pb_evicted(void){
    if(++pb_generation)return;
    pb_generation=1;++pb_generation_wraps;
    if(!pb_prepared)return;
    /* A wrapped generation must never resurrect a stale prepared pointer.
     * Active and pending records remain valid because their pages are pinned. */
    for(uint8_t i=0;i<4;++i)
        if(i!=pb_active_slot && !(pb_ready && i==pb_ready_slot))
            PB_WriteByte(pb_prepared+(uint16_t)i*1536,0);
}

static uint8_t pb_block(uint16_t index){
    uint8_t slot=0;
    if(pb_slots>8){
        uint16_t chunk=index&0xffe0;
        if(chunk!=pb_map_chunk){pb_read(pb_map+chunk,pb_input,32);pb_map_chunk=chunk;}
        slot=pb_input[index&31];
        if(slot<pb_slots){++pb_hits;return slot;}
        uint8_t checked=0;
        do{slot=pb_next_slot++;if(pb_next_slot==pb_slots)pb_next_slot=0;
            if(!pb_pinned(slot))break;
        }while(++checked<pb_slots);
        if(checked==pb_slots){pb_fault=8;return 0;}
        uint16_t old;pb_read(pb_tag_base+(uint16_t)slot*2,&old,2);
        if(old!=65535){PB_WriteByte(pb_map+old,255);pb_map_changed(old,255);pb_evicted();}
        goto miss;
    }
    for(uint8_t i=0;i<8;++i)if(pb_tags[i]==index){
        ++pb_hits;slot=i;goto touch;}
    for(uint8_t i=0;i<8;++i)if(pb_lru[i]>=pb_lru[slot])slot=i;
miss:
    ++pb_misses;
    {
        uint8_t entry[8];pb_read(pb_virtual+12+(uint32_t)index*8,entry,8);
        uint32_t source=pb_virtual+dword(entry);uint16_t bytes=word(entry+4),flags=word(entry+6);
        uint16_t size=flags&0x7fff;
        for(;;){
            uint8_t epoch=po_epoch,flag=0,bits=0,count=0,at=0,bad=0;
            uint16_t out=0,used=0;
            if(flags&0x8000){
                SpiRamReadInto(source>>16,source,po_lines,size);out=size;
            }else if(bytes<=192){
                SpiRamReadInto(source>>16,source,po_lines+256,bytes);
                if(epoch!=po_epoch){++pb_retries;continue;}
                if(PB_Unpack(size,bytes,epoch))out=size;else bad=1;
            }
            while(out<size && !bad){
                if(!bits){
                    if(at==count){count=bytes-used<64?bytes-used:64;if(!count){bad=1;break;}
                        SpiRamReadInto((source+used)>>16,source+used,po_lines+256,count);used+=count;at=0;}
                    if(epoch!=po_epoch){bad=1;break;}
                    flag=po_lines[256+at++];bits=8;
                }
                if(flags&0x8000){
                    /* Literal blocks have no token flags. Copy in one safe read. */
                    SpiRamReadInto(source>>16,source,po_lines,size);out=size;break;
                }
                uint8_t token[3],need=flag&1?2:1;
                flag>>=1;--bits;
                for(uint8_t j=0;j<need;++j){
                    if(at==count){count=bytes-used<64?bytes-used:64;if(!count){bad=1;break;}
                        SpiRamReadInto((source+used)>>16,source+used,po_lines+256,count);used+=count;at=0;}
                    if(epoch!=po_epoch){bad=1;break;}token[j]=po_lines[256+at++];
                }
                if(bad)break;
                if(need==1){po_lines[out++]=token[0];continue;}
                uint16_t packed=word(token),distance=(packed&16383)+1,length=(packed>>14)+3;
                if(length==6){
                    if(at==count){count=bytes-used<64?bytes-used:64;if(!count){bad=1;break;}
                        SpiRamReadInto((source+used)>>16,source+used,po_lines+256,count);used+=count;at=0;}
                    if(epoch!=po_epoch){bad=1;break;}length+=po_lines[256+at++];
                }
                if(distance>out || out+length>size){bad=1;break;}
                while(length--){po_lines[out]=po_lines[out-distance];++out;}
            }
            if(epoch!=po_epoch){++pb_retries;continue;}
            if(bad || out!=size){pb_fault=1;return 0;}
            /* Destination is page aligned and cannot cross a bank. */
            SpiRamWriteFrom((pb_cache+(uint16_t)slot*256)>>16,pb_cache+(uint16_t)slot*256,po_lines,size);
            if(epoch!=po_epoch){++pb_retries;continue;}
            break;
        }
        if(pb_slots>8){pb_write(pb_tag_base+(uint16_t)slot*2,&index,2);PB_WriteByte(pb_map+index,slot);pb_map_changed(index,slot);return slot;}
        pb_tags[slot]=index;
    }
touch:
    {uint8_t age=pb_lru[slot];for(uint8_t i=0;i<8;++i)if(pb_lru[i]<age)++pb_lru[i];pb_lru[slot]=0;}
    return slot;
}

static void pb_vread(uint32_t address,void *dst,uint16_t n){
    if(pb_mode==1){pb_read(pb_raw+address,dst,n);return;}
    while(n && !pb_fault){uint8_t slot=pb_block(address>>8);
        uint16_t part=256-(uint8_t)address;if(part>n)part=n;
        pb_read(pb_cache+(uint16_t)slot*256+(uint8_t)address,dst,part);
        address+=part;dst=(uint8_t*)dst+part;n-=part;}
}

static uint8_t pb_byte(void){
    if(pb_stream_at==pb_stream_count){
        pb_stream_count=pb_stream_left<32?pb_stream_left:32;pb_stream_at=0;
        if(!pb_stream_count){pb_fault=2;return 0;}
        pb_vread(pb_stream,pb_input,pb_stream_count);pb_stream+=pb_stream_count;pb_stream_left-=pb_stream_count;
    }
    return pb_input[pb_stream_at++];
}

static void pb_cached_prepare(void){
    uint8_t header[4];pb_vread(320+(uint16_t)pb_pose*4,header,4);
    uint32_t src=pb_descriptor+word(header);uint16_t n=word(header+2),left=n;
    uint16_t at=0;
    while(left && !pb_fault){uint8_t count=left<32?left:32;
        pb_vread(src,pb_row,count);pb_write(pb_destination+1024+at,pb_row,count);
        src+=count;at+=count;left-=count;
    }
    uint8_t map_epoch;
decode_rows:
    {uint8_t epoch=po_epoch;pb_read(pb_destination+1024,po_lines,n);
        if(!PO_DecodePose(pb_height,epoch))goto decode_rows;}
    for(;;){uint8_t epoch=po_epoch;
        pb_read(pb_map,po_lines,pb_blocks);
        uint8_t mapped=PB_MapRows(pb_height,epoch);
        if(!mapped)goto decode_rows;
        if(mapped==1){map_epoch=epoch;break;}
        /* A miss leaves commands virtual. Populate all needed pages, then
         * retry the short descriptor/map operation with a fresh scratch epoch. */
        for(uint8_t y=0;y<pb_height && !pb_fault;++y){
            uint8_t *cmd=po_commands[y];uint32_t address=word(cmd)|((uint32_t)(cmd[2]>>7)<<16);address-=32768;
            pb_block(address>>8);if((uint8_t)address>224)pb_block((address>>8)+1);
        }
        if(pb_fault)return;
    }
    uint8_t patches=0;
    for(uint8_t y=0;y<pb_height && !pb_fault;++y){
        uint8_t *cmd=po_commands[y];
        if(cmd[0]>224){
            uint32_t address=word(cmd)|((uint32_t)(cmd[2]>>7)<<16);address-=32768;
            if(patches==32){pb_fault=6;return;}
            uint8_t first,second;
            for(;;){
                if(map_epoch!=po_epoch){map_epoch=po_epoch;pb_read(pb_map,po_lines,pb_blocks);}
                first=po_lines[address>>8];second=po_lines[(address>>8)+1];
                if(map_epoch==po_epoch)break;
            }
            if(first>=96 || second>=96){pb_fault=7;return;}
            uint8_t count=256-(uint8_t)address;
            pb_read(pb_cache+(uint16_t)first*256+(uint8_t)address,pb_row,count);
            pb_read(pb_cache+(uint16_t)second*256,pb_row+count,32-count);
            uint32_t physical=pb_destination+(uint16_t)patches++*32;
            pb_write(physical,pb_row,32);
            cmd[0]=physical;cmd[1]=physical>>8;cmd[2]=(cmd[2]&127)|((physical>>16)<<7);
        }
    }
}

#include "packing_prefetch.inc"

static void pb_prepare(void){
    uint8_t header[4];
    if(pb_mode==8){pb_read(pb_raw,pb_row,pb_height);return;}
    if(pb_mode==4){pb_prefetch_start();return;}
    if(pb_mode==5){
        uint16_t misses=pb_misses;
        for(uint8_t budget=0;budget<8 && !pb_ready && !pb_fault;++budget){
            pb_prefetch_step();if(pb_misses!=misses)break;
        }
        return;
    }
    if(pb_mode==6){pb_prefetch_commit();return;}
    if(pb_mode==7){
        uint8_t count=pb_pressure_count?pb_pressure_count:1;
        for(uint8_t i=0;i<count && !pb_fault;++i)pb_block(pb_pressure_page+i);
        return;
    }
    if(pb_mode==3){pb_cached_prepare();return;}
    if(pb_mode==2){
        for(;;){uint8_t epoch=po_epoch;
            pb_read(pb_raw+320+(uint16_t)pb_pose*4,header,4);
            pb_read(pb_raw+pb_descriptor+word(header),po_lines,word(header+2));
            if(PO_DecodePose(pb_height,epoch))return;
        }
    }
    pb_vread(320+(uint16_t)pb_pose*4,header,4);
    pb_stream=pb_descriptor+word(header);pb_stream_left=word(header+2);pb_stream_count=pb_stream_at=0;
    uint32_t metadata=pb_destination+(uint16_t)pb_height*29;
    /* Raw delta bytes are kept interleaved at the far end of the inactive
     * pose. Forward 32-byte row writes cannot overwrite unread 3-byte records. */
    for(uint8_t plane=0;plane<3 && !pb_fault;++plane){
        uint8_t y=0;
        while(y<pb_height && !pb_fault){
            uint8_t token=pb_byte(),distance=0;uint16_t n=token;
            if(token&128){n=(token&127)+3;distance=pb_byte();}
            if(!n || y+n>pb_height || ((token&128) && (!distance || distance>y))){pb_fault=3;return;}
            while(n--){uint8_t value;
                if(token&128)pb_read(metadata+(uint16_t)(y-distance)*3+plane,&value,1);
                else value=pb_byte();
                pb_write(metadata+(uint16_t)y*3+plane,&value,1);++y;
            }
        }
    }
    if(pb_stream_left || pb_stream_at!=pb_stream_count){pb_fault=4;return;}
    uint8_t low=0,high=0,flags=0;
    for(uint8_t y=0;y<pb_height && !pb_fault;++y){
        uint8_t delta[3];pb_read(metadata+(uint16_t)y*3,delta,3);
        low+=delta[0];high+=delta[1];flags+=delta[2];
        uint32_t address=(uint16_t)(low|((uint16_t)high<<8))|((uint32_t)(flags>>7)<<16);
        if(address<32768){pb_fault=5;return;}
        pb_vread(address-32768,pb_row,32);
        pb_write(pb_destination+(uint16_t)y*32,pb_row,32);
    }
}

int main(void){
    mark_stack();SpiRamInitGetSize();po_enabled=0;po_loading=1;
    SetRenderingParameters(16,232);WaitVsync(1);
    for(uint8_t i=0;i<8;++i){pb_tags[i]=65535;pb_lru[i]=i;}
    pb_done=1;pb_generation=1;pb_active_slot=pb_ready_slot=255;
    for(;;){
        if(!pb_request)continue;
        uint8_t request=pb_request;pb_request=0;pb_done=0;pb_fault=0;
        if(request==1)for(uint8_t i=0;i<8;++i){pb_tags[i]=65535;pb_lru[i]=i;}
        pb_misses=pb_hits=pb_retries=0;
        pb_map_chunk=65535;
        uint16_t start=GetVsyncCounter();
        uint8_t saved=SREG;if(pb_quiet)cli();
        __asm__ __volatile__(".global pb_begin\npb_begin:":::"memory");
        pb_prepare();
        __asm__ __volatile__(".global pb_end\npb_end:":::"memory");
        SREG=saved;
        pb_fields=GetVsyncCounter()-start;pb_done=1;
    }
}
