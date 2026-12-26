/* Four SPI-resident prepared poses. The scanned pose and the pose being built
 * own their decoded cache pages. A global eviction generation conservatively
 * invalidates other prepared records; active/build pin sets remain authoritative.
 * No preparation step writes po_commands. Commit copies only opponent fields.
 */
static uint8_t pf_slot,pf_plane,pf_y,pf_run,pf_distance,pf_match,pf_patches;
static uint8_t pf_low,pf_high,pf_flags;
extern void PB_ScatterRows(const uint8_t *source,uint8_t first,uint8_t count);
extern void PB_CommitPins(void);
extern void PB_PlaneMatch(uint32_t destination,uint8_t distance,uint8_t count);

static uint32_t pf_address(uint8_t slot){return pb_prepared+(uint16_t)slot*1536;}

static uint8_t pf_byte(void){
    if(pb_stream_at==pb_stream_count){
        pb_stream_count=pb_stream_left<32?pb_stream_left:32;pb_stream_at=0;
        if(!pb_stream_count){pb_fault=9;return 0;}
        pb_vread(pb_stream,pb_row,pb_stream_count);
        pb_stream+=pb_stream_count;pb_stream_left-=pb_stream_count;
    }
    return pb_row[pb_stream_at++];
}

static void pb_prefetch_start(void){
    pb_ready=pb_pose_hit=0;pb_ready_slot=255;pb_phase=0;
    memset(pb_build_pins,0,12);
    for(uint8_t i=0;i<4;++i){
        pb_read(pf_address(i),pb_row,32);
        if(pb_row[0]==165 && pb_row[1]==pb_pose && pb_row[2]==pb_height && word(pb_row+4)==pb_generation){
            memcpy(pb_build_pins,pb_row+8,12);
            pb_ready_slot=i;pb_ready=pb_pose_hit=1;pb_phase=2;return;
        }
    }
    /* Never overwrite the currently scanned pose's patch pixels. */
    pf_slot=(pb_active_slot+1)&3;
    PB_WriteByte(pf_address(pf_slot),0);
    pb_vread(320+(uint16_t)pb_pose*4,pb_row,4);
    pb_stream=pb_descriptor+word(pb_row);pb_stream_left=word(pb_row+2);
    pb_stream_at=pb_stream_count=0;
    pf_plane=pf_y=pf_run=pf_distance=pf_match=pf_patches=0;
    pf_low=pf_high=pf_flags=0;
}

static void pb_prefetch_step(void){
    if(pb_ready || pb_fault || pb_phase>=2)return;
    uint32_t base=pf_address(pf_slot);
    if(pb_phase==0){
        /* Sixteen descriptor bytes per service call; LZ refills can also load
         * one virtual block. State and descriptor input survive video IRQs. */
        for(uint8_t budget=16;budget && !pb_fault;){
            if(!pf_run){
                uint8_t token=pf_byte();pf_match=token&128;
                pf_run=pf_match?(token&127)+3:token;
                pf_distance=pf_match?pf_byte():0;
                if(!pf_run || (uint16_t)pf_y+pf_run>pb_height ||
                   (pf_match && (!pf_distance || pf_distance>pf_y))){pb_fault=10;return;}
            }
            uint8_t count=1;
            uint32_t destination=base+32+(uint16_t)pf_y*3+pf_plane;
            if(pf_match){
                count=budget;if(count>pf_run)count=pf_run;
                PB_PlaneMatch(destination,pf_distance,count);
            }else{
                uint8_t value=pf_byte();if(pb_fault)return;
                PB_WriteByte(destination,value);
            }
            pf_y+=count;pf_run-=count;budget-=count;
            if(pf_y==pb_height){
                pf_y=0;++pf_plane;
                if(pf_plane==3){
                    if(pb_stream_left || pb_stream_at!=pb_stream_count){pb_fault=11;return;}
                    pb_phase=1;return;
                }
            }
        }
        return;
    }
    /* Resolve one pixel row per call. Pin a first source page before loading
     * the second, so either cannot be evicted while building a boundary patch. */
    uint8_t delta[3];pb_read(base+32+(uint16_t)pf_y*3,delta,3);
    pf_low+=delta[0];pf_high+=delta[1];pf_flags+=delta[2];
    uint32_t address=pf_low+((uint16_t)pf_high<<8)+((uint32_t)(pf_flags>>7)<<16);
    if(address<32768){pb_fault=12;return;}
    address-=32768;
    uint8_t slot=pb_block(address>>8);if(pb_fault)return;pb_pin(slot);
    uint32_t physical=pb_cache+(uint16_t)slot*256+(uint8_t)address;
    if((uint8_t)address>224){
        if(pf_patches==32){pb_fault=13;return;}
        uint8_t second=pb_block((address>>8)+1);if(pb_fault)return;pb_pin(second);
        uint8_t count=256-(uint8_t)address;
        pb_read(physical,pb_row,count);
        pb_read(pb_cache+(uint16_t)second*256,pb_row+count,32-count);
        physical=base+512+(uint16_t)pf_patches++*32;
        pb_write(physical,pb_row,32);
    }
    delta[0]=physical;delta[1]=physical>>8;delta[2]=(pf_flags&127)|((physical>>16)<<7);
    pb_write(base+32+(uint16_t)pf_y*3,delta,3);
    if(++pf_y==pb_height){
        memset(pb_row,0,32);pb_row[0]=165;pb_row[1]=pb_pose;pb_row[2]=pb_height;
        pb_row[4]=pb_generation;pb_row[5]=pb_generation>>8;
        memcpy(pb_row+8,pb_build_pins,12);pb_write(base,pb_row,32);
        pb_ready=1;pb_ready_slot=pf_slot;pb_phase=2;
    }
}

static void pb_prefetch_commit(void){
    if(!pb_ready || pb_ready_slot>=4){pb_fault=14;return;}
    uint32_t source=pf_address(pb_ready_slot)+32;
    for(uint8_t y=0;y<pb_height;){
        uint8_t count=pb_height-y;if(count>10)count=10;
        pb_read(source,pb_row,count*3);source+=count*3;
        PB_ScatterRows(pb_row,y,count);y+=count;
    }
    PB_CommitPins();
    pb_active_slot=pb_ready_slot;pb_ready_slot=255;pb_ready=0;pb_phase=3;
}
