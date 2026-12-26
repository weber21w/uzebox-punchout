"""Two-bank crowd composition from resident pose rows and native profiles."""
import struct


def compositor(fight,crowd,*,cooperative=False,early=False,cached=False,shared_late_rows=False,direct_pose8=False):
    source=(_cooperative_compositor if cooperative else _blocking_compositor)(fight,crowd)
    if shared_late_rows:
        source=source.replace(
            f'target+{2*fight[12]}+(uint16_t)(index-{fight[12]})*32',
            f'(pose==2?12416:target)+{2*fight[12]}+(uint16_t)(index-{fight[12]})*32')
    if early:
        assert not cooperative
        source=source.replace('uint16_t front=32512;','uint16_t front=32512;uint8_t profile;uint16_t lookup;',1)
        source=source.replace('        uint8_t profile;\n','',1)
        source=source.replace('        uint16_t lookup=','        lookup=',1)
        a=source.index('        while(!sync_phase')
        b=source.index('    uint8_t saved=SREG',a)
        tail=source[a:b]
        assert tail.endswith('    }\n')
        tail=tail[:-6].replace('if(profile!=CW->profile)','if((uint8_t)front && profile!=CW->profile)',1)
        source=source[:a]+'    }\n'+tail+source[b:]
    if cached:
        assert not cooperative
        # A zero directory entry is a miss. Only centered poses with a
        # matching vertical coordinate can use these native composites.
        at='        front=CW->front==43084?40460:43084;'
        source=source.replace(at,'''        uint16_t cached_at=0;
        if(!x && CW->base && pose<36 && (uint16_t)(top-31)<13)
            CrowdRead(1,CW->base+((uint16_t)pose*13+top-31)*2,&cached_at,2);
'''+at,1)
        source=source.replace('if(loaded!=epoch){','if(!cached_at && loaded!=epoch){',1)
        at='            if(row+48>=first && row+48<last){'
        source=source.replace(at,'''            uint16_t next=cached_at;
            if(cached_at){
                CrowdRead(1,next++,&left,1);
                count=left?22:0;
                if(count)CrowdRead(1,next,CW_OUT,count);
                next+=count;
            }else if(row+48>=first && row+48<last){''',1)
        source=source.replace('bound[0]=left;bound[1]=count;bound+=2;',
                              'bound[0]=left;bound[1]=count;bound+=2;cached_at=next;',1)
    if direct_pose8:
        source=source.replace('uint16_t cached_at=0;','uint16_t cached_at=0;uint8_t cached_bank=1;')
        needle='        front=CW->front==43084?40460:43084;'
        source=source.replace(needle,'''        uint8_t key=255;
        if(pose==7 && !x && (uint16_t)(top-60)<4)key=top-60;
        if(pose==26 && top>=51 && top<=61 && (top&1) && x==top-54)key=4+(top-51)/2;
        if(key!=255){CrowdRead(0,54016+(uint16_t)key*2,&cached_at,2);cached_bank=0;}
'''+needle)
        source=source.replace('CrowdRead(1,next','CrowdRead(cached_bank,next')
        poses=struct.unpack_from('<H',fight,10)[0]
        for offset in (64,512,512+poses*32,512+poses*32+3840):
            source=source.replace('CrowdRead(1,'+str(49152+offset),'CrowdRead(0,'+str(46080+offset))
            source=source.replace('lookup='+str(49152+offset),'lookup='+str(46080+offset))
        source=source.replace('CrowdRead(1,lookup','CrowdRead(0,lookup')
        assert not cooperative
        source=source.replace('else{\n                    CrowdRead(0,target+source_y',
                              'else if(pose!=8){\n                    CrowdRead(0,target+source_y',1)
        a=source.index('                uint8_t index=pose==34?y:po_lines[384+row];')
        b=source.index('                CrowdRead(0,address,CW_SPRITE,32);',a)
        block=source[a:b].replace('uint8_t origin=','origin=').replace('uint16_t address=','address=')
        source=source[:a]+'''                uint8_t origin,bank=0;uint16_t address;
                if((pose==4 || pose==7 || pose==8 || pose==26)){
                    CrowdRead(1,(pose==4?14700:pose==7?0:pose==8?4900:9800)+(uint16_t)y*3,po_lines+384,3);
                    address=word(po_lines+384);origin=po_lines[386]&127;bank=po_lines[386]>>7;
                }else{
'''+block+'''                }
                if(epoch!=po_epoch)goto retry_crowd_row;
'''+source[b:].replace('CrowdRead(0,address,CW_SPRITE,32);','CrowdRead(bank,address,CW_SPRITE,32);',1)
    return source


def _blocking_compositor(fight, crowd):
    height = fight[12]
    poses = struct.unpack_from('<H',fight,10)[0]
    profiles = 512+poses*32+3840
    return f'''
extern volatile uint8_t sync_phase,sync_pulse;
extern uint8_t po_crowd_lookup[];
extern void CompactCrowdEncode(uint8_t *,const uint8_t *,uint8_t,uint8_t);
extern void CompactCrowdBlend(uint8_t *,const uint8_t *,uint8_t,uint8_t);
static void compact_restore(uint16_t front,uint16_t offset,uint8_t left,uint8_t count){{
    if(!count)return;
    CrowdRead(0,32512+offset+left,CW_BG,count);
    CrowdWrite(0,front+offset+left,CW_BG,count);
}}
static void compact_crowd(uint8_t pose,uint16_t target,int16_t top,int8_t x){{
    if(CW->pose==pose && CW->x==x && CW->top==top)return;
    uint8_t bounds[2];
    CrowdRead(1,{114688-65536+64}+(uint16_t)pose*2,bounds,2);
    uint16_t front=32512;
    int16_t first=top+bounds[0],last=top+bounds[1];
    if(first<last && first<80 && last>48){{
        __asm__ __volatile__(".global crowd_build_start\\ncrowd_build_start:");
        uint8_t profile;
        CrowdRead(1,{114688-65536+512}+(uint16_t)pose*32+((top+128)>>3),&profile,1);
        uint16_t lookup={114688-65536+profiles}+(uint16_t)profile*896;
        front=CW->front==43084?40460:43084;
        /* Scanout clears bytes 0..447 only. The sector scratch tail
         * survives IRQs and is free while the compositor owns scratch. */
        uint8_t *bound=po_lines+448;
        CrowdRead(0,front+2560,bound,64);
        int16_t source_y=48-top;
        uint8_t loaded=po_epoch-1;
        for(uint8_t row=0;row<32;++row){{
retry_crowd_row:;
            uint8_t epoch=po_epoch;
            if(loaded!=epoch){{
                loaded=epoch;CrowdRead(1,lookup,po_lines,64);
                CrowdRead(1,lookup+64,po_crowd_lookup,256);
                /* Fetch a 32-row window. Unused entries outside the pose's
                 * opaque bounds are never interpreted as descriptors. */
                if(pose==34)CrowdRead(0,{35840+height*32}+source_y,po_lines+416,32);
                else{{
                    CrowdRead(0,target+source_y,po_lines+384,32);
                    CrowdRead(0,target+{height}+source_y,po_lines+416,32);
                }}
            }}
            uint8_t old=bound[0],previous_count=bound[1];
            uint16_t offset=(uint16_t)row*80;
            uint8_t left=0,count=0;
            int16_t y=row+48-top;
            if(row+48>=first && row+48<last){{
                uint8_t index=pose==34?y:po_lines[384+row];
                uint8_t origin=po_lines[416+row];
                if(epoch!=po_epoch)goto retry_crowd_row;
                uint16_t address=index<{height}?35840+(uint16_t)index*32:
                    target+{2*height}+(uint16_t)(index-{height})*32;
                CrowdRead(0,address,CW_SPRITE,32);
                left=PO_RingLayout(origin+24+x);
                count=(uint8_t)PO_RingLayout(origin+24+x+66)-left;
                uint8_t begin=left*3,even=begin&254;
                CrowdRead(1,{114688-65536+512+poses*32}+(uint16_t)row*120+(even>>1),
                          CW_BG,((begin-even)+count*3+1)>>1);
                uint8_t shift=origin+24+x-even;
                CompactCrowdBlend(CW_BG+(shift>>1),CW_SPRITE,32,shift&1);
                CompactCrowdEncode(CW_OUT,CW_BG+((begin-even)>>1),count,(begin-even)&1);
            }}
            if(epoch!=po_epoch)goto retry_crowd_row;
            uint8_t end=old+previous_count;
            if(!count)compact_restore(front,offset,old,previous_count);
            else{{
                if(old<left)compact_restore(front,offset,old,(end<left?end:left)-old);
                if(end>left+count){{
                    uint8_t start=old>left+count?old:left+count;
                    compact_restore(front,offset,start,end-start);
                }}
                CrowdWrite(0,front+offset+left,CW_OUT,count);
            }}
            if(epoch!=po_epoch)goto retry_crowd_row;
            bound[0]=left;bound[1]=count;bound+=2;
        }}
        CrowdWrite(0,front+2560,po_lines+448,64);
        __asm__ __volatile__(".global crowd_build_done\\ncrowd_build_done:");
        while(!sync_phase || sync_pulse<8 || sync_pulse>36){{}}
        if(profile!=CW->profile){{
            CrowdRead(1,lookup+320,CW_BG+64,192);
            CrowdRead(1,lookup+512,CW_BG-192,192);
            CrowdRead(1,lookup+704,po_palette+64,192);
            CrowdPaletteShadow();CW->profile=profile;
        }}
    }}
    uint8_t saved=SREG;cli();CW->front=front;SREG=saved;
    CW->pose=pose;CW->x=x;CW->top=top;
}}
'''


def _cooperative_compositor(fight, crowd):
    height = fight[12]
    poses = struct.unpack_from('<H',fight,10)[0]
    profiles = 512+poses*32+3840
    return f'''
extern volatile uint8_t sync_phase,sync_pulse;
extern uint8_t po_crowd_lookup[];
extern void CompactCrowdEncode(uint8_t *,const uint8_t *,uint8_t,uint8_t);
extern void CompactCrowdBlend(uint8_t *,const uint8_t *,uint8_t,uint8_t);
static void compact_restore(uint16_t front,uint16_t offset,uint8_t left,uint8_t count){{
    if(!count)return;
    CrowdRead(0,32512+offset+left,CW_BG,count);
    CrowdWrite(0,front+offset+left,CW_BG,count);
}}
static uint8_t compact_slot(void){{
    uint8_t pulse=sync_pulse;
    /* sync_pulse counts down. Leave ample time before pulse zero advances
     * the logical field, and before the active raster takes over. */
    return sync_phase && ((pulse>=18 && pulse<=26) || pulse>=238);
}}
/* Reuse the compact renderer's unused cache counters as a pending job.
 * base=target, hits=top, misses=pose/x, first=next row, count=profile,
 * pad=0 idle/1 building/2 ready. Published identity stays unchanged. */
static uint8_t compact_crowd(uint8_t pose,uint16_t target,int16_t top,int8_t x){{
    if(!CW->pad){{
        if(CW->pose==pose && CW->x==x && CW->top==top)return 1;
        CW->base=target;CW->hits=top;CW->misses=pose|((uint16_t)(uint8_t)x<<8);
        CW->first=0;CW->pad=1;
    }}else{{
        target=CW->base;top=CW->hits;pose=CW->misses;x=CW->misses>>8;
    }}
    if(CW->pad==2)return 1;
    uint8_t bounds[2];
    CrowdRead(1,{114688-65536+64}+(uint16_t)pose*2,bounds,2);
    uint16_t front=32512;
    int16_t first=top+bounds[0],last=top+bounds[1];
    if(first<last && first<80 && last>48){{
        if(!compact_slot())return 0;
        if(!CW->first){{
            __asm__ __volatile__(".global crowd_build_start\\ncrowd_build_start:");
        }}
        CrowdRead(1,{114688-65536+512}+(uint16_t)pose*32+((top+128)>>3),&CW->count,1);
        uint8_t profile=CW->count;
        uint16_t lookup={114688-65536+profiles}+(uint16_t)profile*896;
        front=CW->front==43084?40460:43084;
        /* Scanout clears bytes 0..447 only. The sector scratch tail
         * survives IRQs and is free while the compositor owns scratch. */
        uint8_t *bound=po_lines+448;
        CrowdRead(0,front+2560,bound,64);
        int16_t source_y=48-top;
        uint8_t loaded=po_epoch-1;
        uint8_t row=CW->first;bound+=row*2;
        for(;row<32;++row){{
            if(!compact_slot())break;
retry_crowd_row:;
            uint8_t epoch=po_epoch;
            if(loaded!=epoch){{
                loaded=epoch;CrowdRead(1,lookup,po_lines,64);
                CrowdRead(1,lookup+64,po_crowd_lookup,256);
                /* Fetch a 32-row window. Unused entries outside the pose's
                 * opaque bounds are never interpreted as descriptors. */
                if(pose==34)CrowdRead(0,{35840+height*32}+source_y,po_lines+416,32);
                else{{
                    CrowdRead(0,target+source_y,po_lines+384,32);
                    CrowdRead(0,target+{height}+source_y,po_lines+416,32);
                }}
            }}
            uint8_t old=bound[0],previous_count=bound[1];
            uint16_t offset=(uint16_t)row*80;
            uint8_t left=0,count=0;
            int16_t y=row+48-top;
            if(row+48>=first && row+48<last){{
                uint8_t index=pose==34?y:po_lines[384+row];
                uint8_t origin=po_lines[416+row];
                if(epoch!=po_epoch)goto retry_crowd_row;
                uint16_t address=index<{height}?35840+(uint16_t)index*32:
                    target+{2*height}+(uint16_t)(index-{height})*32;
                CrowdRead(0,address,CW_SPRITE,32);
                left=PO_RingLayout(origin+24+x);
                count=(uint8_t)PO_RingLayout(origin+24+x+66)-left;
                uint8_t begin=left*3,even=begin&254;
                CrowdRead(1,{114688-65536+512+poses*32}+(uint16_t)row*120+(even>>1),
                          CW_BG,((begin-even)+count*3+1)>>1);
                uint8_t shift=origin+24+x-even;
                CompactCrowdBlend(CW_BG+(shift>>1),CW_SPRITE,32,shift&1);
                CompactCrowdEncode(CW_OUT,CW_BG+((begin-even)>>1),count,(begin-even)&1);
            }}
            if(epoch!=po_epoch)goto retry_crowd_row;
            uint8_t end=old+previous_count;
            if(!count)compact_restore(front,offset,old,previous_count);
            else{{
                if(old<left)compact_restore(front,offset,old,(end<left?end:left)-old);
                if(end>left+count){{
                    uint8_t start=old>left+count?old:left+count;
                    compact_restore(front,offset,start,end-start);
                }}
                CrowdWrite(0,front+offset+left,CW_OUT,count);
            }}
            if(epoch!=po_epoch)goto retry_crowd_row;
            bound[0]=left;bound[1]=count;bound+=2;
        }}
        CrowdWrite(0,front+2560,po_lines+448,64);
        CW->first=row;
        if(row<32)return 0;
        __asm__ __volatile__(".global crowd_build_done\\ncrowd_build_done:");
    }}else CW->count=255;
    CW->pad=2;return 1;
}}
static void compact_crowd_present(void){{
    if(CW->pad!=2)return;
    uint16_t front=32512;
    uint8_t profile=CW->count;
    if(profile!=255){{
        front=CW->front==43084?40460:43084;
        uint16_t lookup={114688-65536+profiles}+(uint16_t)profile*896;
        if(profile!=CW->profile){{
            CrowdRead(1,lookup+320,CW_BG+64,192);
            CrowdRead(1,lookup+512,CW_BG-192,192);
            CrowdRead(1,lookup+704,po_palette+64,192);
            CrowdPaletteShadow();CW->profile=profile;
        }}
    }}
    uint8_t saved=SREG;cli();CW->front=front;SREG=saved;
    CW->pose=CW->misses;CW->x=CW->misses>>8;CW->top=CW->hits;CW->pad=0;
}}
'''


def cases(last_pose=17,*,cached=False,late=False,punching=False):
    return [(pose,top,x) for pose in ((34,33,35,1,0,last_pose,3,2,8) if punching else (34,33,35,1,0,last_pose,3,2) if late else (34,33,35,1,0,last_pose))
            for top in ((24,31,32,33,35,39,43,47,48,63) if cached else (24,48,63)) for x in (-9,0,24)]


def fixture_source(last_pose=17,*,cooperative=False,cached=False,late=False,punching=False):
    worker='            po_age=0;\n            while(1){\n                if(!compact_slot()){PO_AudioService();continue;}\n                uint16_t field=GetVsyncCounter();\n                uint8_t ready=compact_crowd(pose,target,top,pgm_read_byte(crowd_xs+k));\n                if(GetVsyncCounter()!=field){po_error=88;return 0;}\n                ++po_age;\n                if(ready)break;\n                PO_AudioService();\n            }\n            while(!compact_slot())PO_AudioService();\n            compact_crowd_present();\n' if cooperative else 'compact_crowd(pose,target,top,pgm_read_byte(crowd_xs+k));'
    return f'''
    static const uint8_t crowd_poses[] PROGMEM={{34,33,35,1,0,{last_pose}{',3,2' if late else ''}{',8' if punching else ''}}};
    static const uint8_t crowd_tops[] PROGMEM={{{'24,31,32,33,35,39,43,47,48,63' if cached else '24,48,63'}}};
    static const int8_t crowd_xs[] PROGMEM={{-9,0,24}};
    for(uint8_t i=0;i<sizeof crowd_poses;++i){{
        uint8_t pose=pgm_read_byte(crowd_poses+i);
        uint16_t target={'(pose==4 || pose==7 || pose==8 || pose==26)?46592:' if punching else ''}{'pose==2?24576:pose==3?12416:' if late else ''}pose==33?2048:pose==35?6656:pose==1?16384:pose==0?20480:8704;
        for(uint8_t j=0;j<sizeof crowd_tops;++j){{
          uint8_t top=pgm_read_byte(crowd_tops+j);
          for(uint8_t k=0;k<sizeof crowd_xs;++k){{
            {worker}
        __asm__ __volatile__(".global crowd_case_ready\\ncrowd_case_ready:":::"memory");
          }}
        }}
    }}
'''


def expected(fight,crowd,ring,pose,top,x,previous_profile):
    from probe_128k_handoff_prep import pose_pixels

    poses=struct.unpack_from('<H',fight,10)[0]
    first,last=crowd[64+pose*2:66+pose*2]
    if first==last or top+first>=80 or top+last<=48:
        return ring[3840:6400],previous_profile
    profile=crowd[512+pose*32+((top+128)>>3)]
    table=crowd[512+poses*32+3840+profile*896:][:896]
    packed=crowd[512+poses*32:][:3840]
    pixels=[v for byte in packed for v in (byte>>4,byte&15)]
    sprite=pose_pixels(fight,pose)
    height=fight[12]
    for row in range(32):
        y=row+48-top
        if not 0<=y<height:
            continue
        left=sprite[height*32+y]+24+x
        for col,v in enumerate(v for byte in sprite[y*32:y*32+32] for v in (byte>>4,byte&15)):
            if v and 0<=left+col<240:
                pixels[row*240+left+col]=v
    encoded=bytearray(ring[3840:6400])
    colors=crowd[16:16+crowd[11]]
    for row in range(32):
        y=row+48-top
        if first<=y<last:
            left=sprite[height*32+y]+24+x
            for col in range(left//3,(left+66)//3):
                a,b,c=pixels[row*240+col*3:row*240+col*3+3]
                code=table[64+((a|(b<<4))+table[(c<<2)|(a>>2)])%256]
                encoded[row*80+col]=code+64
    for i,v in enumerate(encoded):
        rgb=bytes(table[320+plane*192+v-64] for plane in range(3))
        assert rgb==bytes(colors[k] for k in pixels[i*3:i*3+3])
    return bytes(encoded),profile
