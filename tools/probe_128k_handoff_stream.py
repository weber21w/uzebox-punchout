"""Stage the packed fight assets from the same UZE during timed round playback."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

from compact_bout_intros import packed_length
from probe_128k_handoff_prep import attach_prep, prepare_graphics, timed_main
from probe_128k_round_buffers import CAPACITY
from probe_128k_round_scanout import link_and_pack
from probe_128k_timed_returns import FRONT, ROOT, SECTOR, STRIDE, exercise, instrument, payload_for, resource
from prototype_128k_fight import VirtualPF, block_pack
from resident_lz import unpack
from defensive_mac_assets import POSES as DEFENSIVE_MAC_POSES
from avr_tools import tool
import subprocess

STREAM = r'''
extern volatile uint8_t sync_pulse,sync_phase;
volatile uint8_t stream_error,stream_start_pulse,stream_end_pulse;
volatile uint16_t stream_left,stream_last;
static uint16_t stream_field=65535,stream_scratch,stream_reclaimed;
static uint32_t stream_low;
static uint8_t stream_reclaimed_left,stream_positioned;

static void stream_step(void){
    uint16_t age=GetVsyncCounter()-crop_start;
    if(!stream_left || stream_error || stream_field==age)return;
    /* The active raster has returned. Start near the beginning of the
     * remaining horizontal blank lines to leave room for SD and SPI RAM. */
    uint8_t pulse=sync_pulse;
    if(!sync_phase || pulse<24 || pulse>36)return;
    uint32_t to;
    if(stream_reclaimed_left){
        if(prep_left && prep_source<(uint32_t)stream_reclaimed+512)return;
        to=65536UL+stream_reclaimed;
    }else{
        to=stream_low;
        if((uint32_t)po_anim<to+512)return;
    }

    stream_field=age;
    stream_start_pulse=pulse;
    uint8_t epoch=po_epoch;
    uint8_t fighting=!po_buffered;
    if(fighting)fs.bufp=po_lines;
    else{
        SpiRamWriteFrom(1,stream_scratch,sector,512);
        if(epoch!=po_epoch){stream_error=1;return;}
    }
    uint8_t error=0,advance_only=0;
    if(!stream_positioned){
        /* A fragmented FAT chain can require an extra sector read. Give
         * that operation its own blanking slot at cluster boundaries. */
        advance_only=(uint8_t)(fs.csec+1)==fs.csize;
        error=FS_Next_Sector(&fs);
        if(error)error+=16;
        else stream_positioned=1;
    }
    if(!error && !advance_only && epoch==po_epoch){
        error=FS_Read_Sector(&fs);
        if(!error && epoch==po_epoch)SpiRamWriteFrom(to>>16,to,fs.bufp,512);
    }
    if(fighting)fs.bufp=sector;
    else SpiRamReadInto(1,stream_scratch,sector,512);
    stream_end_pulse=sync_pulse;
    if(error || epoch!=po_epoch){stream_error=error ? error+2 : 32;return;}
    if(advance_only)return;
    stream_positioned=0;

    if(stream_reclaimed_left){--stream_reclaimed_left;stream_reclaimed+=512;}
    else stream_low+=512;
    --stream_left;
    stream_last=GetVsyncCounter()-crop_start;
}
'''


def main_source(expand_source=None, *, hud_target=None, prefix='', pre_update=None, pose_prefetch=None, punching=False):
    source = timed_main()
    init = '    prep_first=65535;'
    call = '           (!po_stream_left || po_ready==(po_window>>8)))prep_step();'
    assert source.count(init) == source.count(call) == 1
    source = source.replace(init, init + r'''
    stream_low=word(sector+16);
    stream_scratch=word(sector+18);
    stream_left=word(sector+20);
    stream_reclaimed_left=sector[23];
    stream_reclaimed=word(sector+24);''')
    start = source.index('int main(void){')
    source = source[:start] + STREAM + source[start:].replace(call, call + r'''
        if(po_buffer_ready==1 && (!po_stream_left || po_ready==(po_window>>8)))stream_step();''')
    if hud_target is not None:
        source = 'volatile uint16_t opening_hud_field;\n' + source
        block = r'''
        if(!opening_hud_field && !prep_left && !prep_error &&
           po_buffer_ready==1 && po_anim_due>po_age+2 && sync_phase &&
           sync_pulse>=24 && sync_pulse<=28){
            uint8_t buffered=po_buffered;
            po_ring_base=HUD_TARGET;
            core.mac_hearts=20;core.mac_stars=2;
            core.mac_stamina=63;core.opponent_stamina=41;
            core.clock_min=3;core.clock_sec=0;
            po_buffered=0;
            memset(ring_last,255,25);
            hud();
            po_buffered=buffered;
            opening_hud_field=GetVsyncCounter()-crop_start;
        }
'''
        source = source.replace('stream_step();', 'stream_step();' + block.replace('HUD_TARGET', str(hud_target)))
    if pre_update is not None:
        call = 'stream_step();'
        assert source.count(call) == 1
        source = source.replace(call, call + '''
        if(!opening_update_prepared && !stream_left && !stream_error &&
           opening_hud_field && po_buffer_ready==1 &&
           po_anim_due>=(uint16_t)(GetVsyncCounter()-crop_start+3)){
''' + pre_update + '''
            opening_update_prepared=GetVsyncCounter()-crop_start;
        }
''')
    if expand_source is not None:
        marker = '    for(;;){PO_AudioService();WaitVsync(1);}'
        source = ('volatile uint16_t handoff_expand_field;\n' + source).replace(
            marker, expand_source + marker)
    if pose_prefetch is not None:
        address, size = pose_prefetch
        marker = '            opening_update_prepared=GetVsyncCounter()-crop_start;'
        assert source.count(marker) == 1
        source = source.replace(marker, marker + f'\n            stream_low={address};stream_left={size//SECTOR};')
        call = 'if(po_buffer_ready==1 && (!po_stream_left'
        assert source.count(call) == 1
        source = source.replace(call, 'if((po_buffer_ready==1 || (opening_update_prepared && po_buffer_ready==2)) && (!po_stream_left')
    return prefix + source


def aligned(size):
    return (size + SECTOR - 1) // SECTOR * SECTOR


def pack_stream(wire, window, target, graphics, movie_end, prep_start, assets):
    padded = assets.ljust(aligned(len(assets)), b'\0')
    scratch = CAPACITY - window - SECTOR
    tail = len(wire)
    assert 65536 <= prep_start <= tail <= scratch < 131072
    tail_size = min(len(padded), scratch - tail)
    reclaimed_size = min(len(padded) - tail_size, tail - prep_start)
    low = aligned(target + len(graphics))
    low_size = len(padded) - tail_size - reclaimed_size
    assert not low_size or low + low_size <= movie_end, (low, low_size, movie_end)
    # The free high-bank span can be loaded with the scene before its clock starts.
    struct.pack_into('<H', wire, 0, (tail + tail_size)//SECTOR)
    struct.pack_into('<HHHxBH', wire, 16, low, scratch-65536,
                     (len(padded)-tail_size)//SECTOR, reclaimed_size//SECTOR, prep_start-65536)
    wire.extend(padded)
    first_end, second_end = tail_size, tail_size + reclaimed_size
    return tuple((address, data) for address, data in
                 ((tail, padded[:first_end]), (prep_start, padded[first_end:second_end]),
                  (low, padded[second_end:])) if data)


def pack_assets(cartridge, match, *, common_first=False, direct_tables=False, literal_selector=False,control_packet=b'',punching=None):
    shipping = resource(cartridge, match)
    prefix_end = struct.unpack_from('<I', shipping, 40)[0] - 32768
    common_start = struct.unpack_from('<I', shipping, 44)[0] - 32768
    common_size = shipping[20] * 256
    common = shipping[common_start:]
    common = common[:packed_length(common, common_size)]
    assert len(unpack(common, common_size)) == common_size
    crowd = resource(cartridge, 96 + match)
    crowd_end = struct.unpack_from('<I', crowd, 36)[0]
    assert crowd[:4] == b'PCR1' and 512 <= crowd_end <= len(crowd)
    parts = []
    layout = {}
    fight_part = ('fight', shipping[:prefix_end])
    common_parts = (('common', None), ('crowd', crowd[:crowd_end]))
    order = (*common_parts, fight_part) if common_first else (fight_part, *common_parts)
    for name, raw in order:
        if raw is None:
            packed, raw_size = common, common_size
        else:
            literal_pages = ()
            if name == 'fight' and direct_tables:
                first = min(start for _, _, start in table_ranges(raw))
                literal_pages = (*range(2 if literal_selector else 1), *range(first//256, (len(raw)+255)//256))
            packed, raw_size = block_pack(raw, literal_pages=literal_pages), len(raw)
            assert VirtualPF(packed).read(0, raw_size) == raw
        layout[name] = dict(offset=sum(map(len, parts)), packed_bytes=len(packed),
                            unpacked_bytes=raw_size)
        parts.append(packed)
    packed=bytearray(b''.join(parts))
    if control_packet:
        assert common_first and direct_tables and literal_selector
        end=layout['fight']['offset']
        packed[end-len(control_packet):end]=control_packet
    if punching:
        assert control_packet and len(punching['early'])==7808 and len(punching['prefix'])==2020
        packed[:7808]=punching['early']
        packed[7808:7808+len(punching['entry'])]=punching['entry']
        packed[10240:10240+2020]=punching['prefix']
        from punching_assets import reaction_packets,selection_packet
        packed[33888:33888+len(punching['mac'])]=punching['mac']
        packed[37472:37984]=selection_packet()
        packed[39424:59024]=reaction_packets(cartridge)
        packed[19968:19968+7693]=resource(cartridge,107)[:7693]
        from compact_crowd_cache import punch_packet as punch_crowd
        extra=punch_crowd(cartridge,punching['ring']);packed[27904:27904+len(extra)]=extra
    return bytes(packed), layout


def opening_mac(cartridge, match, pose=0):
    """Extract shipping Mac row commands, including their origin."""
    fight = resource(cartridge, match)
    start = struct.unpack_from('<I', fight, 44)[0] - 32768
    size = fight[20] * 256
    packed = fight[start:]
    common = unpack(packed[:packed_length(packed, size)], size)
    offset, origin, height = struct.unpack_from('<HBB', common,pose*4)
    header = (ROOT / 'default/crowd-playable/assets.h').read_text()
    plane_size = int(re.search(r'^#define PO_MAC_PLANE_SIZE (\d+)$', header, re.M)[1])
    rows = b''.join(common[at:at + height] for at in
                    range(offset, offset + 3 * plane_size, plane_size))
    assert len(rows) == 3 * height
    return bytes((origin, height)) + rows


def mac_publish_probe(address, mac, relocated=False):
    origin, height = mac[:2]
    if relocated:
        return f'''
    scene_read({address+2}UL,po_lines,{3*height});
    PO_PublishMac({origin},{height},0,0);
    handoff_expand_field=GetVsyncCounter()-crop_start;
    __asm__ __volatile__(".global handoff_mac_ready\\nhandoff_mac_ready:":::"memory");
'''
    return f'''
    scene_read({address}UL,po_lines,{3*height+2});
    memmove(po_lines,po_lines+2,{3*height});
    extern const uint16_t handoff_mac_rows[] PROGMEM;
    for(uint8_t y=0;y<{height};++y){{
        uint16_t row=pgm_read_word(handoff_mac_rows+y);
        po_lines[y]=row;
        po_lines[{height}+y]=row>>8;
    }}
    PO_PublishMac({origin},{height},0,0);
    handoff_expand_field=GetVsyncCounter()-crop_start;
    __asm__ __volatile__(".global handoff_mac_ready\\nhandoff_mac_ready:":::"memory");
'''


def mac_row_ids(height, pose=0):
    release = ROOT / 'default/crowd-playable'
    start = json.loads((release/'mac-animation.json').read_text())['poses'][pose]['start']
    rows = json.loads((release/'mac-descriptors.json').read_text())
    return [row for row, _ in rows[start:start+height]]


FALL_MAC_POSES=(0,8,10,11,14,15,16,17,18,19,20)
FALL_MAC_ADDRESS=3992


def count_pose_record(cartridge):
    from probe_128k_handoff_prep import pose_pixels
    from probe_128k_pose_streams import pose_row_delta,pack_pose_blocks
    fight=resource(cartridge,11);height=fight[12]
    pixels=pose_pixels(fight,4)
    indexes,delta=pose_row_delta(pose_pixels(fight,34),pixels,height)
    raw=bytes(indexes)+pixels[height*32:]+delta
    assert len(raw)==1944
    assert all(index<height or 2*height+(index-height+1)*32<=len(raw) for index in indexes)
    raw=raw.ljust(3544,b'\0')
    blocks=pack_pose_blocks(raw)
    assert len(blocks)==14
    record=b''.join(bytes((255 if size&32768 else len(data),))+data for data,size in blocks)
    assert len(record)<=1024
    return raw,record.ljust(1024,b'\0')


def fall_mac_packet(cartridge,symbols=None,*,count_pose=False):
    """Direct Mac directory/planes in the gap after resident pose 33."""
    data=bytearray(21*4)
    for pose in FALL_MAC_POSES:
        record=opening_mac(cartridge,11,pose)
        origin,height=record[:2]
        struct.pack_into('<HBB',data,pose*4,FALL_MAC_ADDRESS+len(data),origin,height)
        planes=bytearray(record[2:])
        if symbols is not None:
            for y,row in enumerate(mac_row_ids(height,pose)):
                address=symbols[f'po_mac_row_{row}']//2
                planes[y]=address&255;planes[height+y]=address>>8
        data.extend(planes)
    data=bytes(data).ljust(aligned(len(data)),b'\0')
    if count_pose:data+=count_pose_record(cartridge)[1]
    assert FALL_MAC_ADDRESS+len(data)<=6656
    return data


def fight_raster_probe(cartridge, target, detail, reference=None, *, updated=False):
    from compressed_pickle import load

    fight = resource(cartridge, 11)
    capture = load(ROOT/'build/complete-round-returns/m11-r2.bin')['handoff_ram']
    height = detail['pose_rows']
    pixels = target + 7168
    crowd = pixels + detail['pose_bytes']
    top = fight[13] + fight[14] + capture[0xb1] - 182
    x = capture[0xb0] - 135
    if reference is not None:
        x = struct.unpack('b', bytes((reference['po_x'],)))[0]
        y = struct.unpack('<h', struct.pack('<H', reference['po_y']))[0]
        top = fight[13] + fight[14] + y
    if reference is None:
        palette = fight[48:64] + fight[-324:]
        palette_width = 108
    else:
        # crowd_prepare installs profile zero even when the clean strip wins.
        crowd_data = resource(cartridge, 96+11)
        profiles = 512+struct.unpack_from('<H', fight, 10)[0]*32+3840
        palette_width = 192
        palette = fight[48:64] + crowd_data[profiles+320:profiles+896]
    assert len(palette) == 16+3*palette_width
    color_values=list(dict.fromkeys(palette))
    palette_declaration=f"static const uint8_t colors[] PROGMEM={{{','.join(map(str,palette))}}};"
    copy='memcpy_P'
    if len(color_values)<=16:
        encoded=bytes((color_values.index(a)<<4)|color_values.index(b)
                      for a,b in zip(palette[::2],palette[1::2]))
        palette_declaration=f"static const uint8_t colors[] PROGMEM={{{','.join(map(str,encoded))}}};"
        copy='copy_fight_colors'
        color_decoder=f'''
const uint8_t fight_color_values[] PROGMEM __attribute__((aligned(16)))={{{','.join(map(str,color_values))}}};
extern void copy_fight_colors(uint8_t *,const uint8_t *,uint8_t);
'''
    else:
        color_decoder=''
    stride=2 if copy=='copy_fight_colors' else 1
    select_pose = ''
    if updated:
        select_pose = f'''
    uint8_t selector;
    PO_ReadPackedFight(32768UL+64+core.fight_graphics.a1,&selector,1);
    if(!core.fight_graphics.valid || selector!={detail['pose']})return 0;
'''
        top = f'{fight[13]+fight[14]}+(int16_t)core.fight_graphics.b1-182'
        low, high = struct.unpack('bb', fight[16:18])
        x = f'clamp((int16_t)core.fight_graphics.b0-135,{low},{high})'
    return color_decoder,f'''
    {select_pose}
    {palette_declaration}
    {copy}(sector+48,colors,16);
    CrowdPaletteFill();
    CrowdPaletteBody();
    uint8_t *lookup=(uint8_t*)(((uint16_t)&po_storage+383)&0xff00);
    {copy}(lookup+64,colors+{16//stride},{palette_width});
    {copy}(lookup-192,colors+{(16+palette_width)//stride},{palette_width});
    {copy}(po_palette+64,colors+{(16+2*palette_width)//stride},{palette_width});
    CrowdPaletteShadow();
    po_ring_palette=(uint16_t)lookup>>8;
    po_ring_base={target};
    CW->front={crowd};
    po_blue=pgm_read_byte(po_floors+11);
    po_mac_fade[0]=114;po_mac_fade[1]=183;po_mac_fade[2]=23;po_mac_fade[3]=255;
    scene_read({pixels+height*32}UL,po_lines,{height});
    for(uint8_t y=0;y<{height};++y){{
        uint16_t address={pixels}+(uint16_t)y*32;
        po_commands[y][0]=address;
        po_commands[y][1]=address>>8;
        po_commands[y][2]=po_lines[y];
    }}
    memset(po_lines,0,32);
    SpiRamWriteFrom(1,65024,po_lines,32);
    PO_PublishOpponent({top},{height},{x},130560UL);
    SetRenderingParameters(31,192);
    po_scene=0;
'''


def opening_hud_source(source):
    source = stream_instrument(source)
    source = source.replace('CrowdRead(1,address,data,size);', 'CrowdRead(0,address,data,size);', 1)
    source = source.replace('SpiRamWriteFrom(1,address,pixels,count);',
                            'SpiRamWriteFrom(0,address,pixels,count);', 1)
    return source


def stream_instrument(source):
    # Fight-time SD reads use a full sector in scratch. The original 448
    # bytes suffice for scanout/decoding but not the final 64 SD bytes.
    source=source.replace('uint8_t po_lines[448]', 'uint8_t po_lines[512]')
    return instrument(source)


def table_ranges(fight):
    address = struct.unpack_from('<I', fight, 28)[0] - 32768
    while True:
        lo, hi, page = struct.unpack_from('<HHH', fight, address)
        if not hi:
            return
        yield lo, hi, page*8 - 32768
        address += 6


def packed_tables_probe(fight, streamed, region, direct_tables, flash_directory=False):
    cache, output = 122880, 114688
    ranges = list(table_ranges(fight))
    expected = b''.join(fight[at:at+hi-lo] for lo,hi,at in ranges)
    assert all(a+len(b) <= output for a,b in streamed)
    assert output+len(expected) <= cache
    spans = ','.join(f'{{{a}UL,{len(b)}}}' for a,b in streamed)
    entries = ','.join(f'{{{lo},{hi}}}' for lo,hi,_ in ranges)
    direct = ''
    if direct_tables:
        first = min(at for _,_,at in ranges)//256
        blob = b''.join(data for _,data in streamed)
        block = region['offset']
        def literal_offset(page):
            off, size, flags = struct.unpack_from('<IHH', blob, block+12+page*8)
            assert flags == size|32768
            return off
        tail = literal_offset(first)
        header_bytes=256
        off,size,flags=struct.unpack_from('<IHH',blob,block+12+8)
        if flags==size|32768 and off==literal_offset(0)+256:
            header_bytes=512
        offset=block+literal_offset(0)+64
        for address,span in streamed:
            if offset<len(span):
                selector_address=address+offset;break
            offset-=len(span)
        else:raise AssertionError('Selector outside packed spans')
        assert selector_address>=65536 and offset+256<=len(span)
        assert all(literal_offset(page) == tail+(page-first)*256
                   for page in range(first, (region['unpacked_bytes']+255)//256))
        final_span_offset = sum(len(data) for _,data in streamed[:-1])
        assert block+tail >= final_span_offset
        table_address = streamed[-1][0]+block+tail-final_span_offset
        direct = f'''
#define PACKED_HEADER_OFFSET {block+literal_offset(0)}UL
#define PACKED_HEADER_BYTES {header_bytes}
#define PACKED_TABLE_START {first*256}UL
#define PACKED_TABLE_ADDRESS {table_address}UL
#define PACKED_SELECTOR_ADDRESS {selector_address-65536}
'''
    prefix = f'''
#define PACKED_FIGHT_OFFSET {region['offset']}
#define PACKED_FIGHT_SIZE {region['unpacked_bytes']}UL
#define PACKED_CACHE {cache}UL
{direct}
static const struct {{uint32_t address;uint16_t length;}} packed_spans[] PROGMEM={{{spans}}};
#include "{ROOT/'src/PlayablePackedFight.inc'}"
#ifdef PO_PACKED_VM_ONLY
static uint8_t compact_fight_selector(uint8_t selector){{
    uint8_t value;CrowdRead(1,PACKED_SELECTOR_ADDRESS+selector,&value,1);return value;
}}
#endif
volatile uint16_t packed_table_field;
'''
    if flash_directory:
        directory = ','.join(f'{{{lo},{hi},{(at+32768)//8}}}' for lo,hi,at in sorted(ranges))
        prefix += f'''
static const uint16_t packed_table_directory[][3] PROGMEM={{{directory}}};
uint8_t PO_FindPackedTable(uint16_t address,uint16_t *entry){{
    uint8_t lo=0,hi=sizeof packed_table_directory/sizeof *packed_table_directory;
    while(lo<hi){{
        uint8_t i=lo+(hi-lo)/2;
        const uint16_t *row=packed_table_directory[i];
        uint16_t start=pgm_read_word(row),end=pgm_read_word(row+1);
        if(address<start)hi=i;
        else if(address>=end)lo=i+1;
        else{{
            entry[0]=start;entry[1]=end;entry[2]=pgm_read_word(row+2);
            return 1;
        }}
    }}
    return 0;
}}
'''
    code = f'''
    /* Keep scanout active while exercising the same table API as PO_Frame. */
    WaitVsync(1);
    static const uint16_t ranges[][2] PROGMEM={{{entries}}};
    uint16_t output={output-65536};
    po_opponent=11;
    PO_TableReset();
    for(uint8_t i=0;i<sizeof ranges/sizeof *ranges;++i){{
        uint16_t lo=pgm_read_word(&ranges[i][0]),hi=pgm_read_word(&ranges[i][1]);
        while(lo<hi){{
            uint8_t data[16],n=hi-lo<sizeof data?hi-lo:sizeof data;
            PO_TableCopy(data,(const void*)lo,n);
            uint8_t epoch;
            do{{epoch=po_epoch;SpiRamWriteFrom(1,output,data,n);}}while(epoch!=po_epoch);
            lo+=n;output+=n;
        }}
    }}
    packed_table_field=GetVsyncCounter()-crop_start;
    __asm__ __volatile__(".global packed_table_done\\npacked_table_done:":::"memory");
'''
    return prefix, code, (output, expected)


def cold_pose_probe(fight):
    from build_crowd_assets import descriptors

    height = fight[12]
    pose = 35
    start, length = struct.unpack_from('<HH', fight, 320+pose*4)
    directory = struct.unpack_from('<I', fight, 32)[0] - 32768
    rows = descriptors(fight[directory+start:directory+start+length], height)
    pages = list(dict.fromkeys(
        ((lo | hi<<8 | (flags&128)<<9) - 32768)//256 for lo,hi,flags in rows
    ))[:8]
    output = 120320
    assert output+len(pages)*256 <= 122880
    code = f'''
    static const uint16_t pages[] PROGMEM={{{','.join(map(str,pages))}}};
    WaitVsync(1);
    __asm__ __volatile__(".global cold_pose_begin\\ncold_pose_begin:":::"memory");
    for(uint8_t i=0;i<sizeof pages/sizeof *pages;++i){{
        uint32_t source=32768UL+(uint32_t)pgm_read_word(pages+i)*256;
        for(uint16_t at=0;at<256;at+=32){{
            uint8_t data[32],epoch;
            PO_ReadPackedFight(source+at,data,sizeof data);
            do{{epoch=po_epoch;SpiRamWriteFrom(1,{output-65536}+i*256+at,data,sizeof data);}}
            while(epoch!=po_epoch);
        }}
    }}
    __asm__ __volatile__(".global cold_pose_end\\ncold_pose_end:":::"memory");
'''
    return code,(output,b''.join(fight[p*256:p*256+256] for p in pages))


def pose_inflate_probe(fight):
    from probe_128k_handoff_prep import pose_pixels
    from probe_128k_pose_streams import pack_pose

    packed, raw = pack_pose(pose_pixels(fight,35))
    source, target = 120320, 0
    assert source+len(packed)+512 <= 122880
    code = f'''
    static const uint8_t pose_stream[] PROGMEM={{{','.join(map(str,packed))}}};
    uint16_t shown=GetVsyncCounter();
    while((uint16_t)(GetVsyncCounter()-shown)<6){{}}
    /* This measures the decoder's foreground cost with exclusive scratch. */
    SetRenderingParameters(31,0);
    uint16_t blank=GetVsyncCounter();
    while(GetVsyncCounter()==blank){{}}
    for(uint16_t i=0;i<sizeof pose_stream;){{
        uint8_t n=sizeof pose_stream-i>64?64:sizeof pose_stream-i;
        memcpy_P(po_lines,pose_stream+i,n);
        SpiRamWriteFrom(1,{source-65536}+i,po_lines,n);
        i+=n;
    }}
    inflate_start({source-65536},{target},0);
    __asm__ __volatile__(".global pose_inflate_begin\\npose_inflate_begin:":::"memory");
    for(uint8_t block=0;block<{len(raw)//256};++block)inflate_block();
    __asm__ __volatile__(".global pose_inflate_end\\npose_inflate_end:":::"memory");
'''
    return code,(target,raw)


def scheduled_pose_probe(fight, reference, *, pose=35, anchor_address=None,
                         cartridge_payload=False, prefetch_address=None, requests=(),
                         target=2048, update_offset=0, load_while_updating=False):
    from probe_128k_handoff_prep import pose_pixels
    from probe_128k_pose_streams import pack_pose_blocks, pose_row_delta

    height = fight[12]
    raw = pose_pixels(fight,pose)
    data = raw
    select = f'''
    scene_read({target+height*32}UL,po_lines,{height});
    '''
    row_address = f'{target}+(uint16_t)y*32'
    row_origin = 'po_lines[y]'
    addresses = [target+y*32 for y in range(height)]
    if anchor_address is not None:
        anchor = pose_pixels(fight,reference['po_pose'])
        indexes, data = pose_row_delta(anchor,raw,height)
        assert max(indexes) <= 255
        data = bytes(indexes) + raw[height*32:] + data
        new_rows = target+2*height
        addresses = [anchor_address+index*32 if index<height else new_rows+(index-height)*32
                     for index in indexes]
        select = f'scene_read({target}UL,po_lines,{2*height});'
        row_address = (f'index<{height}?{anchor_address}+(uint16_t)index*32:'
                       f'{new_rows}+(uint16_t)(index-{height})*32')
        row_origin = f'po_lines[{height}+y]'
    blocks = pack_pose_blocks(data)
    stream, directory = bytearray(), []
    for packed, size in blocks:
        directory.append(f'{{{len(stream)},{len(packed)},{size}}}')
        stream.extend(packed)
    payload = b''
    if cartridge_payload:
        source = 120320 if prefetch_address is None else prefetch_address
        payload = b''.join(bytes((255 if size&32768 else len(packed),))+packed
                           for packed,size in blocks)
        payload = payload.ljust(aligned(len(payload)), b'\0')
        assert source+len(payload) <= 122880
        bank, local = divmod(source,65536)
        end = local+len(payload)
        setup = f'''
    stream_low={source}UL;
    po_anim={source+len(payload)}UL;
    stream_left={len(payload)//SECTOR};
    while(stream_left && !stream_error)stream_step();
    if(stream_error)return 0;
    __asm__ __volatile__(".global scheduled_pose_loaded\\nscheduled_pose_loaded:":::"memory");
'''
        if prefetch_address is not None:
            setup = '    if(stream_left || stream_error)return 0;\n'
        if load_while_updating:
            setup = f'    stream_low={source}UL;po_anim={source+len(payload)}UL;stream_left={len(payload)//SECTOR};\n'
        setup += f'    uint16_t at={local};\n'
        block_read = f'''
        uint8_t count;
        if(at>={end})return 0;
        CrowdRead({bank},at,&count,1);
        uint16_t size=block+1=={len(blocks)}?{len(data)-(len(blocks)-1)*256}:256;
        if(at+1+(count==255?size:count)>{end})return 0;
        if(count==255)CrowdRead({bank},at+1,po_lines,size);
        else{{
            if(!count || count>192)return 0;
            CrowdRead({bank},at+1,po_lines+256,count);
            if(!PB_UnpackFight(size,count,epoch))continue;
        }}
'''
        advance = 'at+=1+(count==255?size:count);'
    else:
        setup = ''
        block_read = '''
        uint16_t at=pgm_read_word(&pose_blocks[block][0]);
        uint16_t count=pgm_read_word(&pose_blocks[block][1]);
        uint16_t size=pgm_read_word(&pose_blocks[block][2]);
        if(size&32768){
            size&=32767;
            memcpy_P(po_lines,next_pose+at,count);
        }else{
            memcpy_P(po_lines+256,next_pose+at,count);
            if(!PB_UnpackFight(size,count,epoch))continue;
        }
'''
        advance = ''
    top = fight[13]+fight[14]+struct.unpack('<h',struct.pack('<H',reference['po_y']))[0]
    x = struct.unpack('b',bytes((reference['po_x'],)))[0]
    live = ''
    begin_decode = f'for(uint8_t block=0;block<{len(blocks)};){{'
    finish_decode = '}'
    hold = 'uint16_t shown=GetVsyncCounter();while((uint16_t)(GetVsyncCounter()-shown)<6){}'
    if requests:
        # Drive the same game-core update and selector lookup as a fight.
        # Keep the opening raster while checking this short request sequence.
        hold = ''
        begin_decode = f'''
    static const uint8_t requests[] PROGMEM={{{','.join(map(str,requests))}}};
    po_buffered=0;
    uint16_t update_field=crop_start+crop_actual+{update_offset};
    uint8_t block=0;
    for(uint8_t update=0;update<sizeof requests;++update){{
        while(GetVsyncCounter()==update_field){{}}
        ++update_field;
        PO_SetInput(&core,buttons(ReadJoypad(0)));
        PO_Frame(&core,0);
        if(GetVsyncCounter()!=update_field)return 0;
        hud();
        uint8_t selected;
        PO_ReadPackedFight(32768UL+64+core.fight_graphics.a1,&selected,1);
        if(!core.fight_graphics.valid || selected!=pgm_read_byte(requests+update))return 0;
        __asm__ __volatile__(".global scheduled_update_verified\\nscheduled_update_verified:\\nnop":::"memory");
        while(block<{len(blocks)} && GetVsyncCounter()==update_field){{
'''
        if load_while_updating:
            begin_decode += 'if(stream_left){stream_step();if(stream_error)return 0;continue;}\n'
        finish_decode = f'''
        }}
    }}
    if(block!={len(blocks)})return 0;
'''
        live = '''
    __asm__ __volatile__(".global scheduled_request_verified\\nscheduled_request_verified:":::"memory");
'''
    code = f'''
    static const uint8_t next_pose[] PROGMEM={{{','.join(map(str,stream))}}};
    static const uint16_t pose_blocks[][3] PROGMEM={{{','.join(directory)}}};
    {hold}
    __asm__ __volatile__(".global scheduled_pose_begin\\nscheduled_pose_begin:":::"memory");
    {setup}
    {begin_decode}
        /* Use both sides of the active raster. Leave at least eight
         * scanlines before VSYNC and at least fifteen before scanout. */
        uint8_t pulse=sync_pulse;
        if(!sync_phase || pulse<8 || (pulse>26 && pulse<238))continue;
        uint8_t epoch=po_epoch;
        {block_read}
        if(epoch!=po_epoch)continue;
        SpiRamWriteFrom(0,{target}+(uint16_t)block*256,po_lines,size);
        if(epoch==po_epoch){{++block;{advance}}}
    {finish_decode}
    __asm__ __volatile__(".global scheduled_pose_ready\\nscheduled_pose_ready:":::"memory");
    {live}
    while(!sync_phase || sync_pulse<8 || sync_pulse>36){{}}
    {select}
    for(uint8_t y=0;y<{height};++y){{
        {'uint8_t index=po_lines[y];' if anchor_address is not None else ''}
        uint16_t address={row_address};
        po_commands[y][0]=address;
        po_commands[y][1]=address>>8;
        po_commands[y][2]={row_origin};
    }}
    PO_PublishOpponent({top},{height},{x},130560UL);
    __asm__ __volatile__(".global scheduled_pose_published\\nscheduled_pose_published:":::"memory");
'''
    commands = bytearray()
    pixels = bytearray()
    for line in (*range(81,232),80):
        y = line-top
        if 0 <= y < height:
            commands.extend(struct.pack('<HB',addresses[y],raw[height*32+y]+x))
            pixels.extend(raw[y*32:y*32+32])
        else:
            commands.extend(struct.pack('<HB',65024,192))
            pixels.extend(bytes(32))
    return code, (target, data, bytes(commands), bytes(pixels)), payload


def idle_cycle_probe(fight, reference, trace, anchor_address, *, attack=False, impact_mac=None,
                     live_crowd=None, return_mac=None, followup=False, cooperative=False,
                     retain_punch=False, fall_mac=b'', count_pose=False, advance=False,
                     crowd_cache=b'',late_bout=None,defensive_mac=None,punching=None):
    """Advance neutral gameplay while preparing cartridge-backed windup poses."""
    height = fight[12]
    anchor_pose = reference['po_pose']
    poses = (anchor_pose,33,35,0,1) if attack else (anchor_pose,33,35)
    if impact_mac is not None:
        poses += (17,)
    if followup:
        poses += (21,)
    if count_pose:
        poses += (4,)
        if not punching:assert all(r['pose']!=17 or r['tick']<371 for r in trace)
    if late_bout:
        poses+=(3,2,None)
    if punching:poses+=(7,8,26,)
    assert all(row['pose'] in poses for row in trace[9:])
    if return_mac is not None:
        supported=(FALL_MAC_POSES if fall_mac else (0,8))
        if late_bout:supported+=(*late_bout['mac_poses'],None)
        if defensive_mac:
            from defensive_mac_assets import POSES
            supported+=POSES
        if punching:
            from punching_assets import MAC_POSES
            supported+=MAC_POSES
        assert all(row['mac'] in supported for row in trace[9:]),'Reference requests an unsupported Mac animation'
    low, high = struct.unpack('bb',fight[16:18])
    prefix = ''
    payload = b''
    prepared = ()
    replacement = None
    punch_target=12416 if retain_punch else 8704
    setup, service, select, mac_publish = '', '', 'uint16_t target=pose==33?2048:6656;', ''
    if attack:
        from probe_128k_handoff_prep import pose_pixels
        from probe_128k_pose_streams import pack_pose_blocks, pose_row_delta

        decoded = []
        encoded = bytearray()
        for pose,target in ((1,16384),(0,20480)):
            raw = pose_pixels(fight,pose)
            indexes,delta = pose_row_delta(pose_pixels(fight,anchor_pose),raw,height)
            assert max(indexes)<=255
            data = bytes(indexes)+raw[height*32:]+delta
            decoded.append(data)
            for block,size in pack_pose_blocks(data):
                encoded.extend(bytes((255 if size&32768 else len(block),))+block)
        assert len(decoded[0])==len(decoded[1])
        size = len(decoded[0])
        blocks = (size+255)//256
        payload = bytes(encoded).ljust(aligned(len(encoded)),b'\0')
        first_payload_size = len(payload)
        assert 12288+len(payload)<=16384
        assert 16384+size<=20480 and 20480+size<=28672
        prepared = ((16384,decoded[0]),(20480,decoded[1]))
        third_setup, third_start = '', ''
        last_block, block_index = f'{blocks-1}', f'attack_block%{blocks}'
        block_size = str(size-(blocks-1)*256)
        bound = str(12288+len(payload))
        destination = f'(attack_block<{blocks}?16384:20480)'
        total_blocks = 2*blocks
        if impact_mac is not None:
            # The gap above pose 35 fits the punch. Stage its record at zero
            # after the first two records have finished, without retiring
            # any idle pose or touching the retained audio near 27 KiB.
            raw = pose_pixels(fight,17)
            indexes,delta = pose_row_delta(pose_pixels(fight,anchor_pose),raw,height)
            assert max(indexes)<=255
            data = bytes(indexes)+raw[height*32:]+delta
            third_blocks = pack_pose_blocks(data)
            third = b''.join(bytes((255 if n&32768 else len(b),))+b for b,n in third_blocks)
            third = third.ljust(aligned(len(third)),b'\0')
            idle_bytes=2*height+len(pose_row_delta(pose_pixels(fight,anchor_pose),pose_pixels(fight,35),height)[1])
            assert len(third)<=2048 and 6656+idle_bytes<=8704
            assert punch_target+len(data)<=(16384 if retain_punch else 12288)
            # The windup stream at 12288 has been fully consumed when block
            # 32 starts. Its tail can retain punch 17 while 21 uses 8704.
            prepared += ((punch_target,data),)
            total_blocks += len(third_blocks)
            third_setup = 'uint8_t third_started=0;'
            third_start = f'''
            if(attack_block=={2*blocks} && !third_started){{
                third_started=1;attack_at=0;stream_low=0;po_anim={len(third)}UL;
                stream_left={len(third)//SECTOR};
            }}
'''
            block_index = f'attack_block<{2*blocks}?attack_block%{blocks}:attack_block-{2*blocks}'
            last_block = f'(attack_block<{2*blocks}?{blocks-1}:{len(third_blocks)-1})'
            block_size = f'(attack_block<{2*blocks}?{size-(blocks-1)*256}:{len(data)-(len(third_blocks)-1)*256})'
            bound = f'(attack_block<{2*blocks}?{12288+len(payload)}:{len(third)})'
            destination = f'(attack_block<{blocks}?16384:attack_block<{2*blocks}?20480:{punch_target})'
            payload += third
            if live_crowd is not None:
                assert len(live_crowd)<=8192
                prepared += ((114688,live_crowd),)
                raw=live_crowd.ljust(8192,b'\0')
                payload += raw
                third_start += '''
            if(attack_block==46 && third_started==1){
                third_started=2;stream_low=114688UL;po_anim=122880UL;stream_left=16;
            }
'''
                if followup:
                    raw=pose_pixels(fight,21)
                    indexes,delta=pose_row_delta(pose_pixels(fight,anchor_pose),raw,height)
                    following=bytes(indexes)+raw[height*32:]+delta
                    assert len(following)==len(data) and max(indexes)<=255
                    following_blocks=pack_pose_blocks(following)
                    record=b''.join(bytes((255 if n&32768 else len(b),))+b for b,n in following_blocks)
                    record=record.ljust(aligned(len(record)),b'\0')
                    assert len(record)<=2048 and len(following_blocks)==14
                    payload+=record
                    replacement=(8704,following)
                    third_start+='''
            if(attack_block==46 && third_started==2 && i>=98){
                third_started=3;attack_block=32;attack_at=0;
                stream_low=0;po_anim=2048UL;stream_left=4;
            }
'''
                    if retain_punch:
                        destination=f'(attack_block<{blocks}?16384:attack_block<{2*blocks}?20480:third_started==3?8704:{punch_target})'
                    if fall_mac:
                        _,extra33=pose_row_delta(pose_pixels(fight,anchor_pose),pose_pixels(fight,33),height)
                        assert 2048+2*height+len(extra33)<=FALL_MAC_ADDRESS
                        payload+=fall_mac
                        third_start+=f'''
            if(attack_block==46 && third_started==3 && i>=191){{
                third_started=4;stream_low={FALL_MAC_ADDRESS}UL;
                po_anim={FALL_MAC_ADDRESS+len(fall_mac)}UL;stream_left={len(fall_mac)//SECTOR};
            }}
'''
                        if count_pose:
                            third_start+='''
            if(attack_block==46 && third_started==4 && !stream_left && i>=361){
                third_started=5;attack_block=32;attack_at=5528;
            }
'''
                            bound=f'(third_started==5?6552:{bound})'
                            if crowd_cache:
                                payload+=crowd_cache
                                third_start+=f'''
            if(attack_block==46 && third_started==5 && !stream_left){{
                third_started=6;stream_low=101888UL;po_anim={101888+len(crowd_cache)}UL;
                stream_left={len(crowd_cache)//SECTOR};
            }}
'''
            if late_bout:
                assert count_pose and crowd_cache
                payload+=late_bout['payload']
                third_start+=f'''
            if(third_started==6 && !stream_left){{
                third_started=7;stream_low=122880UL;po_anim=124416UL;stream_left=3;
            }}
            if(third_started==7 && !stream_left){{
                third_started=8;stream_low=24576UL;po_anim=25600UL;stream_left=2;
            }}
            if(third_started==8 && !stream_left){{
                third_started=9;stream_low=124416UL;po_anim=130560UL;stream_left=12;
            }}
            if(third_started==9 && !stream_left && i>=457){{
                third_started=10;attack_block=32;attack_at=0;
                stream_low=0;po_anim={len(late_bout['pose_packed'])}UL;stream_left={len(late_bout['pose_packed'])//512};
            }}
'''
                bound=f'(third_started==10?{len(late_bout["pose_packed"])}:{bound})'
            if punching:
                third_start=third_start.replace('i>=361','1').replace('third_started=5;attack_block=32;attack_at=5528;','third_started=5;attack_block=46;')
                begin=third_start.index('            if(third_started==6 && !stream_left)')
                end=third_start.index('            if(third_started==8 && !stream_left)',begin)
                third_start=third_start[:begin]+'''            if(third_started==6 && !stream_left){
                third_started=8;stream_low=24576UL;po_anim=25600UL;stream_left=2;
            }
'''+third_start[end:]
                third_start=third_start.replace('i>=457','core.mac_action==PO_MAC_KNOCKDOWN')
            origin,mheight = impact_mac[:2]
            prefix += 'extern const uint8_t handoff_hit_rows[] PROGMEM;\n'
            mac_publish = f'''
        uint8_t mac=core.mac_action==PO_MAC_HITSTUN && core.mac_action_timer>12?8:0;
        if(mac!=last_mac){{
            if(mac!=8){{po_error=87;return 0;}}
            for(uint8_t y=0;y<{mheight};++y){{
                uint16_t row=pgm_read_word(handoff_hit_rows+(uint16_t)y*3);
                po_lines[y]=row;po_lines[{mheight}+y]=row>>8;
                po_lines[{2*mheight}+y]=pgm_read_byte(handoff_hit_rows+(uint16_t)y*3+2);
            }}
            PO_PublishMac({origin},{mheight},0,0);last_mac=mac;
        }}
'''
            if return_mac is not None:
                address,idle=return_mac
                assert idle[1]==mheight
                mac_publish=f'''
        uint8_t mac=core.mac_action==PO_MAC_HITSTUN && core.mac_action_timer>12?8:0;
        if(mac!=last_mac){{
            scene_read(mac?{address-(2+3*mheight)+2}UL:{address+2}UL,po_lines,{3*mheight});
            PO_PublishMac(mac?{origin}:{idle[0]},{mheight},0,0);last_mac=mac;
        }}
'''
                if fall_mac:
                    mac_publish=f'''
        uint8_t mac=core.mac_action==PO_MAC_HITSTUN && core.mac_action_timer>12?8:0;
        if(core.mac_action==PO_MAC_KNOCKDOWN){{
            uint8_t age=core.round_flow.hold_frames;
            if(age>44){{po_error=87;return 0;}}
            mac=age?pgm_read_byte(po_mac_fall+age):last_mac;
        }}
        if(mac!=last_mac){{
            uint16_t from=mac?{address-(2+3*mheight)+2}:{address+2};
            uint8_t top=mac?{origin}:{idle[0]},height={mheight};
            if({('(third_started>4 || (third_started==4 && !stream_left))' if crowd_cache else 'third_started>=4 && !stream_left' if count_pose else 'third_started==4 && !stream_left')}){{
                scene_read({FALL_MAC_ADDRESS}+(uint16_t)mac*4,po_lines,4);
                from=word(po_lines);top=po_lines[2];height=po_lines[3];
                if(!height){{po_error=87;return 0;}}
            }}else if(mac!=0 && mac!=8){{po_error=87;return 0;}}
            scene_read(from,po_lines,(uint16_t)height*3);
            PO_PublishMac(top,height,0,{'mac==11' if count_pose else '0'});last_mac=mac;
        }}
'''
        if late_bout:
            selector='''
        if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT && core.round_flow.hold_frames==44){
            uint8_t count=core.round_flow.count,timer=core.round_flow.timer;
            if(count)mac=timer<15?67:68+count;
            else if(timer<=96){uint8_t age=232-timer;mac=age<176?46+(age-136)/2:67;}
        }
'''
            mac_publish=mac_publish.replace('        if(mac!=last_mac){',selector+'        if(mac!=last_mac){',1)
            mac_publish=mac_publish.replace(f'scene_read({FALL_MAC_ADDRESS}+(uint16_t)mac*4,po_lines,4);',
                f'if(mac>=46)CrowdRead(1,58880+(uint16_t)(mac-46)*4,po_lines,4);else scene_read({FALL_MAC_ADDRESS}+(uint16_t)mac*4,po_lines,4);')
            mac_publish=mac_publish.replace('scene_read(from,po_lines,(uint16_t)height*3);',
                f'if(mac>=46)for(uint8_t c=0;c<3;++c)CrowdRead(1,from+(uint16_t)c*{late_bout["mac_stride"]},po_lines+(uint16_t)c*height,height);else scene_read(from,po_lines,(uint16_t)height*3);')
            mac_publish=mac_publish.replace('mac==11','core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT && core.round_flow.hold_frames==44')
        if defensive_mac:
            mac_publish=mac_publish.replace('uint8_t mac=core.mac_action==PO_MAC_HITSTUN && core.mac_action_timer>12?8:0;',
                '''uint8_t mac=0;
        if(core.mac_action>=PO_MAC_DODGE_LEFT && core.mac_action<=PO_MAC_DUCK)mac=core.mac_action+4;
        else if(core.mac_action==PO_MAC_BLOCK)mac=core.mac_action_timer>18?84:core.mac_action_timer>14?82:83;
        else if(core.mac_action==PO_MAC_HITSTUN)mac=core.mac_action_timer>12?8:0;''')
            # Native block-hit recovery reuses poses 84/83. Do not treat it
            # as the unguarded hurt animation selected above.
            marker='        if(core.mac_action==PO_MAC_KNOCKDOWN)'
            mac_publish=mac_publish.replace(marker,
                '        if(core.mac_action==PO_MAC_HITSTUN && (PO_RamRead8(&core,0x50)&127)==8)mac=(PO_RamRead8(&core,0x50)&128)?last_mac:core.mac_action_timer>4?84:83;\n'+marker)
            marker='        if(mac!=last_mac){'
            mac_publish=mac_publish.replace(marker,
                '        uint8_t defensive=mac==5 || mac==6 || mac==7 || mac==9 || mac>=82;\n'+marker)
            directory=f'if(defensive)CrowdRead(1,{defensive_mac["address"]-65536}+(uint16_t)(mac<10?mac-5:mac-77)*4,po_lines,4);else '
            mac_publish=mac_publish.replace('if((third_started>4 || (third_started==4 && !stream_left))){',
                'if(defensive || (third_started>4 || (third_started==4 && !stream_left))){')
            mac_publish=mac_publish.replace('if(mac>=46)CrowdRead(1,58880',directory+'if(mac>=46)CrowdRead(1,58880')
            normal_read='if(mac>=46)for(uint8_t c=0;c<3;++c)'
            decode='''if(defensive){
                CrowdRead(1,from,po_lines,(uint16_t)height*2+((uint16_t)height*5+7)/8);
                for(uint8_t y=height;y;){
                    --y;uint16_t bit=(uint16_t)y*5;
                    uint8_t *p=po_lines+(uint16_t)height*2+(bit>>3);
                    po_lines[(uint16_t)height*2+y]=72+((word(p)>>(bit&7))&31);
                }
            }else '''
            mac_publish=mac_publish.replace(normal_read,decode+normal_read)
            mac_publish=mac_publish.replace('PO_PublishMac(top,height,0,',
                                           'PO_PublishMac(top,height,mac==5?-18:mac==6?18:0,')
        if punching:
            marker='        uint8_t defensive='
            at=mac_publish.index(marker)
            mac_publish=mac_publish[:at]+'''        uint8_t punch=core.mac_action>=PO_MAC_LEFT_BODY && core.mac_action<=PO_MAC_STAR_PUNCH;
        int8_t punch_x=0;
        if(punch){
            uint8_t t=core.mac_action_timer,action=core.mac_action-PO_MAC_LEFT_BODY;
            
            uint16_t at;
            if(action==4){
                if(core.mac_vm.punch_connected==2){
                    mac=99+t;CrowdRead(0,64046+t,(uint8_t*)&punch_x,1);goto punch_selected;
                }
                at=63968+t;
            }else{
                uint8_t contact=core.mac_vm.punch_connected?1+(PO_RamRead8(&core,0x51)&1):0;
                at=63584+(uint16_t)action*96+(uint16_t)contact*32+t;
            }
            CrowdRead(0,at,&mac,1);
        }
        punch_selected:;
''' +mac_publish[at:]
            mac_publish=mac_publish.replace('if(defensive || (third_started>4', 'if(punch || defensive || (third_started>4')
            mac_publish=mac_publish.replace('if(defensive)CrowdRead(1,',
                'if(punch)CrowdRead(0,60000+(uint16_t)mac*4,po_lines,4);else if(defensive)CrowdRead(1,')
            mac_publish=mac_publish.replace('mac==5?-18:mac==6?18:0','punch?punch_x:mac==5?-18:mac==6?18:0')
            mac_publish=mac_publish.replace('if(defensive){\n                CrowdRead(1,from,',
                'if(punch || defensive){\n                CrowdRead(!punch,from,')
        setup = f'''
    uint16_t attack_at=12288;
    uint8_t attack_block=0;
    {'CW->base=0;' if crowd_cache else ''}
    {third_setup}
    
    stream_low=12288UL;po_anim={12288+first_payload_size}UL;stream_left={first_payload_size//SECTOR};
'''
        stream_call='stream_step();'
        pulse_check='sync_phase && pulse>=8 && (pulse<=26 || pulse>=238)'
        if followup:
            # A late foreground transfer can consume the next update's
            # pre-render budget. Restrict replacement work to earlier slots.
            pulse_check+=f" && (third_started{'<3' if count_pose else '!=3'} || (pulse>=12 && pulse<=26))"
        if count_pose:
            # All decode jobs use the same conservative post-raster window;
            # avoid retaining a second scheduling branch for older jobs.
            pulse_check='sync_phase && pulse>=12 && pulse<=26'
        copy_service=''


        service = f'''
            {copy_service}
            {third_start}
            if(stream_left){{{stream_call}if(stream_error){{po_error=83;return 0;}}}}
            else if(attack_block<{total_blocks}){{
                uint8_t pulse=sync_pulse;
                if({pulse_check}){{
                    uint8_t epoch=po_epoch,count;
                    CrowdRead(0,attack_at,&count,1);
                    uint8_t block={block_index};
                    uint16_t size=block=={last_block}?{block_size}:256;
                    if(!count || (count!=255 && count>192)){{po_error=84;return 0;}}
                    uint16_t bytes=count==255?size:count;
                    if(attack_at+1+bytes>{bound}){{po_error=85;return 0;}}
                    if(count==255)CrowdRead(0,attack_at+1,po_lines,size);
                    else{{
                        CrowdRead(0,attack_at+1,po_lines+256,count);
                        if(!PB_UnpackFight(size,count,epoch))continue;
                    }}
                    if(epoch!=po_epoch)continue;
                    SpiRamWriteFrom(0,{destination}+(uint16_t)block*256,po_lines,size);
                    if(epoch==po_epoch){{++attack_block;attack_at+=1+bytes;}}
                }}
            }}
            {'if(third_started==6 && !stream_left)CW->base=36352;' if crowd_cache else ''}
'''
        select = f'''
        if((pose<=1 && attack_block<{2*blocks}) || ((pose==17{' || pose==21' if followup else ''}{' || pose==4' if count_pose else ''}) && attack_block!={total_blocks})){{po_error=86;return 0;}}
        {'if((pose==17 && third_started>=5) || (pose==4 && third_started<5)){po_error=86;return 0;}' if count_pose else ''}
        {'if((pose==4 && third_started>=10) || ((pose==2 || pose==3) && (third_started!=10 || attack_block!=46))){po_error=86;return 0;}' if late_bout else ''}
        
        uint16_t target={'pose==7?33792:pose==8?46592:' if punching else ''}{'pose==2?24576:' if late_bout else ''}pose==33?2048:pose==35?6656:pose==1?16384:pose==0?20480:{'pose==21?8704:12416' if count_pose else 'pose==17?12416:8704' if retain_punch else '8704'};
'''
        if punching:
            third_start=third_start.replace('third_started=5;attack_block=32;attack_at=5528;','third_started=5;attack_block=46;')
            select=select.replace(f'(pose<=1 && attack_block<{2*blocks})',f'((pose==1 && attack_block<{blocks}) || (pose==0 && attack_block<{2*blocks}))')
            select=select.replace('((pose==17 || pose==21 || pose==4) && attack_block!=46)',
                '(((pose==17 && third_started==1) || (pose==21 && third_started==3) || (pose==4 && third_started==5)) && attack_block!=46)')
            select=select.replace('(pose==4 && third_started<5)','0').replace('(pose==4 && third_started>=10)','0').replace('(pose==4 && third_started==5)','0')
            select=select.replace('(pose==17 && third_started>=5)',
                                  '(pose==17 && (!third_started || third_started>=10)) || (pose==21 && third_started<3)')
    requests = ','.join(str(row['pose']) for row in trace[9:])
    request_declaration=f'static const uint8_t idle_requests[] PROGMEM={{{requests}}};'
    request_count='sizeof idle_requests'
    request_check='!core.fight_graphics.valid || pose!=pgm_read_byte(idle_requests+i)'
    if live_crowd is not None:
        # The debugger compares complete core states and every displayed row.
        # Keep the request oracle on the host for this larger diagnostic.
        request_declaration=''
        request_count=str(len(trace[9:]))
        request_check='!core.fight_graphics.valid'
    if punching:request_count='1200'
    display_top='display_top' if cooperative else f'{fight[13]+fight[14]}+(int16_t)core.fight_graphics.b1-182'
    display_x='display_x' if cooperative else f'clamp((int16_t)core.fight_graphics.b0-135,{low},{high})'
    late_offsets=font_code=''
    if late_bout:
        late_offsets='\n'.join(
            f'__asm__ __volatile__(".global idle_core_{name}_offset\\n.set idle_core_{name}_offset,%c0"::"n"(__builtin_offsetof(PunchOutCore,round_flow.{field})));'
            for name,field in (('phase','phase'),('count','count'),('timer','timer'),('hold','hold_frames')))
        font_code='''if(speech && ((i+10)&16)){
            uint16_t a=24856;
            for(uint8_t y=216;y<224;++y,a+=32){
                po_commands[y-81][0]=a;po_commands[y-81][1]=a>>8;po_commands[y-81][2]=44;
            }
        }'''
    code = f'''
    {request_declaration}
    {late_offsets}
    __asm__ __volatile__(".global idle_core_b0_offset\\n.set idle_core_b0_offset,%c0\\n.global idle_core_b1_offset\\n.set idle_core_b1_offset,%c1"::
        "n"(__builtin_offsetof(PunchOutCore,fight_graphics.b0)),
        "n"(__builtin_offsetof(PunchOutCore,fight_graphics.b1)));
    po_buffered=0;
    uint16_t idle_field=crop_start+crop_actual+9;
    {'CW->pad=0;' if cooperative else ''}
    {'uint8_t last_pose=255;int8_t last_x=0;int16_t last_y=-32768;' if cooperative else 'uint8_t last_pose=35,last_x=core.fight_graphics.b0,last_y=core.fight_graphics.b1;'}
    {'uint8_t last_mac=0;' if impact_mac is not None else ''}
    {setup}
    for({'uint16_t' if len(trace[9:])>255 else 'uint8_t'} i=0;i<{request_count};++i){{
        {'uint8_t held=buttons(ReadJoypad(0));' if defensive_mac else ''}
        {('if(i<441)goto idle_wait_boundary;idle_core_update:;' if advance else f'while(GetVsyncCounter()==idle_field){{{service}' + ('if(CW->pad==1 && compact_slot())compact_crowd(0,0,0,0);' if cooperative else '') + 'PO_AudioService();}++idle_field;')}
        PO_SetInput(&core,{'held' if defensive_mac else 'buttons(ReadJoypad(0))'});
        PO_Frame(&core,0);
        {'' if advance else 'if(GetVsyncCounter()!=idle_field){po_error=80;return 0;}'}
        {'if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT_OVER)goto idle_completed;' if late_bout else ''}
        hud();
        {'uint8_t speech=core.round_flow.phase==PO_ROUND_FLOW_PHASE_MAC_COUNT && core.round_flow.hold_frames==44 && (core.round_flow.count || core.round_flow.timer<=18);' if late_bout else ''}
        {f'if(i<441)goto idle_render;idle_wait_boundary:;while(GetVsyncCounter()==idle_field){{{service}PO_AudioService();}}++idle_field;if(i<441)goto idle_core_update;idle_render:;' if advance else ''}
        uint8_t pose;
        PO_ReadPackedFight(32768UL+64+core.fight_graphics.a1,&pose,1);
        if({request_check}){{
            po_error=81;return 0;
        }}
        {'' if count_pose else 'while(!sync_phase || sync_pulse<8 || sync_pulse>36){PO_AudioService();}'}
        {select}
        {f'int16_t display_top={fight[13]+fight[14]}+(int16_t)core.fight_graphics.b1-182;int8_t display_x=clamp((int16_t)core.fight_graphics.b0-135,{low},{high});' if cooperative else ''}
        {('if(third_started>=2 && !stream_left){if(!compact_crowd(pose,target,display_top,display_x))goto idle_published;compact_crowd_present();pose=CW->pose;target=CW->base;display_top=CW->top;display_x=CW->x;}' if cooperative else f'if({"CW->base || " if late_bout else ""}(third_started>=2 && !stream_left))compact_crowd(pose,target,63+(int16_t)core.fight_graphics.b1-182,clamp((int16_t)core.fight_graphics.b0-135,-9,24));') if live_crowd is not None else ''}
        {'while(!sync_phase || sync_pulse<8 || sync_pulse>36){PO_AudioService();}' if count_pose else ''}
        if(pose==last_pose && {'display_x' if cooperative else 'core.fight_graphics.b0'}==last_x &&
           {'display_top' if cooperative else 'core.fight_graphics.b1'}==last_y {'&& !speech' if late_bout else ''})goto idle_published;
        {'if(pose==4 || pose==7 || pose==8 || pose==26){scene_read(pose==4?80236UL:pose==7?65536UL:pose==8?70436UL:75336UL,po_lines,420);uint8_t *from=po_lines,*to=(uint8_t*)po_commands;for(uint8_t y=0;y<140;++y,to+=6){to[0]=*from++;to[1]=*from++;to[2]=*from++;}}else{' if punching else ''}
        if(pose=={anchor_pose})
            scene_read({anchor_address+height*32}UL,po_lines+{height},{height});
        else scene_read(target,po_lines,{2*height});
        for(uint8_t y=0;y<{height};++y){{
            uint8_t index=pose=={anchor_pose}?y:po_lines[y];
            uint16_t address=index<{height}?{anchor_address}+(uint16_t)index*32:
                             {'(pose==2?12416:target)' if late_bout else 'target'}+{2*height}+(uint16_t)(index-{height})*32;
            po_commands[y][0]=address;po_commands[y][1]=address>>8;
            po_commands[y][2]=po_lines[{height}+y];
        }}
        {'}' if punching else ''}
        PO_PublishOpponent({display_top},
                           {height},{display_x},
                           130560UL);
        last_pose=pose;last_x={'display_x' if cooperative else 'core.fight_graphics.b0'};last_y={'display_top' if cooperative else 'core.fight_graphics.b1'};
idle_published:;
        {font_code}
        {mac_publish}
        if(GetVsyncCounter()!=idle_field){{po_age=(uint16_t)i+10;po_error=82;return 0;}}
        {'idle_completed:;' if late_bout else ''}
        __asm__ __volatile__(".global idle_pose_published\\nidle_pose_published:":::"memory");
        {'PO_RamWrite8(&core,0xF0,0);PO_RamWrite8(&core,0xF1,0);' if impact_mac is not None else ''}
        {'if(core.round_flow.phase==PO_ROUND_FLOW_PHASE_FIGHT_OVER)break;' if punching else ''}
    }}
'''
    if punching:code=code.replace('if(CW->base || (third_started>=2 && !stream_left))compact_crowd','compact_crowd')
    return prefix, code, trace[9:], payload, prepared, replacement


def opening_update_probe(reference, *, early=False, compact=False,packed_entry=False):
    before = (reference/'pre-update.bin').read_bytes()
    after = (reference/'post-update.bin').read_bytes()
    assert len(before) == len(after) == 0x494
    prefix = 'volatile uint16_t opening_update_field;\n'
    if early:
        prefix += 'volatile uint16_t opening_update_prepared;\n'
    # The clock is restored by scene_start after PO_Frame. Use the shipping
    # entry clock here so the comparison starts at the same boundary.
    clock = ''.join(f'core.ram[{i}]={after[i]};' for i in (258,260,261,262,263))
    begin = 'packed_direct_only=1;' if early else ''
    end = 'packed_direct_only=0;' if early else ''
    entry = before
    restore = 'memcpy_P(&core,before,sizeof core);'
    if compact:
        entry = bytearray()
        at = 0
        while at<len(before):
            start=at
            while at<len(before) and not before[at] and at-start<255:
                at+=1
            zeros=at-start
            start=at
            while at<len(before) and (before[at] or (at+1<len(before) and before[at+1])) and at-start<255:
                at+=1
            entry.extend((zeros,at-start))
            entry.extend(before[start:at])
        restore = '''
    memset(&core,0,sizeof core);
    for(uint16_t at=0,to=0;to<sizeof core;){
        to+=pgm_read_byte(before+at++);
        uint8_t count=pgm_read_byte(before+at++);
        memcpy_P((uint8_t*)&core+to,before+at,count);at+=count;to+=count;
    }
'''
    if packed_entry:
        restore='scene_read(109696UL,&core,sizeof core);'
    entry_declaration='' if packed_entry else f"static const uint8_t before[] PROGMEM={{{','.join(map(str,entry))}}};"
    prepare = f'''
    {entry_declaration}
    _Static_assert(sizeof core=={len(before)},"reference core layout");
    {restore}
    po_opponent=11;
    PO_TableReset();
    {begin}
    PO_Frame(&core,0);
    {end}
    {clock}
    core.clock_min={after[830]};core.clock_sec={after[831]};core.clock_frame={after[832]};
'''
    publish = '''
    opening_update_field=GetVsyncCounter()-crop_start;
    __asm__ __volatile__(".global opening_update_done\\nopening_update_done:":::"memory");
'''
    if early:
        publish = '    if(!opening_update_prepared)return 0;\n' + publish
    return prefix, publish if early else prepare+publish, after, prepare if early else None


def expected_mac_commands(out, mac, row_ids, *, hide=False,x=0):
    symbols = dict((parts[-1], int(parts[0], 16))
                   for line in (out / 'symbols.txt').read_text().splitlines()
                   if len(parts := line.split()) >= 3)
    subprocess.run([tool('avr-objcopy'), '-O', 'binary', '-j', '.text',
                    str(out/'Playable.elf'), str(out/'mac-probe-flash.bin')], check=True)
    flash = (out/'mac-probe-flash.bin').read_bytes()
    blank = flash[symbols['po_mac_rows']:symbols['po_mac_rows']+2]
    origin, height = mac[:2]
    rows = mac[2:]
    commands = bytearray()
    for y in range(81, 233):
        row = y - origin
        if 0 <= row < height and not (hide and y>=190):
            target = symbols[f'po_mac_row_{row_ids[row]}']//2
            commands.extend((target&255, target>>8, (rows[row+height*2]+16+x)&255))
        else:
            commands.extend(blank + bytes((88,)))
    return bytes(commands)


def expansion_probe(cartridge, match, target, graphics, streamed, regions):
    """Measure expansion into the fight layout after the movie retires."""
    fight = resource(cartridge, match)
    common = regions['common']
    size = common['unpacked_bytes']
    source = common['offset']
    for address, data in streamed:
        if source < len(data):
            assert source + common['packed_bytes'] + 512 <= len(data)
            source += address
            break
        source -= len(data)
    else:
        raise AssertionError('common asset missing')
    ring_size = 7168
    ring_at = 122880
    crowd_at = 114688
    crowd = regions['crowd']
    last_address, last_data = streamed[-1]
    crowd_offset = crowd['offset'] - sum(len(data) for _, data in streamed[:-1])
    assert 0 <= crowd_offset <= len(last_data) - crowd['packed_bytes']
    crowd_source = last_address + crowd_offset
    crowd_raw = VirtualPF(last_data[crowd_offset:crowd_offset+crowd['packed_bytes']])
    assert crowd_at + crowd_raw.size <= ring_at
    assert target < size <= target + ring_size
    assert size <= source and all(a+n <= crowd_at for a, n in
                                  ((a, len(d)) for a, d in streamed))
    assert ring_at + ring_size <= CAPACITY
    start = struct.unpack_from('<I', fight, 44)[0] - 32768
    raw = unpack(fight[start:start + common['packed_bytes']], size)
    code = f'''
    SetRenderingParameters(32,0);
    for(uint16_t at=0;at<{ring_size};at+=256){{
        SpiRamReadInto(0,{target}+at,po_lines,256);
        SpiRamWriteFrom(1,{ring_at-65536}+at,po_lines,256);
    }}
    inflate_start({source & 65535},0,0);
    po_anim={source}UL;
    for(uint8_t block=0;block<{size//256};++block)inflate_block();
    for(uint16_t index=0;index<{crowd_raw.count};++index){{
        uint32_t entry={crowd_source + 12}UL+index*8;
        scene_read(entry,sector,8);
        uint32_t input={crowd_source}UL+dword(sector);
        uint16_t bytes=word(sector+4),flags=word(sector+6),count=flags&32767;
        uint32_t output={crowd_at}UL+index*256;
        scene_read(input,sector,bytes);
        if(flags&32768){{
            SpiRamWriteFrom(output>>16,output,sector,count);
            continue;
        }}
        uint16_t at=0,out=0;
        while(out<count){{
            if(at>=bytes)return 0;
            uint8_t flags=sector[at++];
            for(uint8_t bit=0;bit<8 && out<count;++bit,flags>>=1){{
                if(at>=bytes)return 0;
                if(!(flags&1)){{po_lines[out++]=sector[at++];continue;}}
                if(at+2>bytes)return 0;
                uint16_t token=word(sector+at);at+=2;
                uint16_t distance=(token&16383)+1,n=(token>>14)+3;
                if(n==6){{if(at>=bytes)return 0;n+=sector[at++];}}
                if(distance>out || out+n>count)return 0;
                while(n--){{po_lines[out]=po_lines[out-distance];++out;}}
            }}
        }}
        if(at!=bytes)return 0;
        SpiRamWriteFrom(output>>16,output,po_lines,count);
    }}
    handoff_expand_field=GetVsyncCounter()-crop_start;
    __asm__ __volatile__(".global handoff_expand_done\\nhandoff_expand_done:":::"memory");
'''
    spans = ((0, raw), (ring_at, graphics[:ring_size]),
             (crowd_at, crowd_raw.read(0, crowd_raw.size)),
             (target + ring_size, graphics[ring_size:]), *streamed)
    occupied = sorted((address, address + len(data)) for address, data in spans)
    assert all(end <= next_start for (_, end), (next_start, _) in zip(occupied, occupied[1:]))
    return code, spans


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--match', type=int, choices=range(14), default=11)
    parser.add_argument('--round', type=int, choices=(2, 3), default=2)
    parser.add_argument('--port', type=int, default=19019)
    parser.add_argument('--verify-all-frames', action='store_true')
    parser.add_argument('--sd-preset', choices=('FAST', 'NORMAL', 'SLOW'))
    parser.add_argument('--measure-expansion', action='store_true',
                        help='measure the Sandman round-two fight layout after the marker')
    parser.add_argument('--prepare-opening-mac', action='store_true',
                        help='prepare the idle Mac row commands along with ring and opponent graphics')
    parser.add_argument('--common-first', action='store_true',
                        help='stage common and crowd data ahead of the rest of the fight')
    parser.add_argument('--scan-opening-fight', action='store_true')
    parser.add_argument('--opening-reference', type=Path)
    parser.add_argument('--check-packed-tables', action='store_true')
    parser.add_argument('--check-opening-update', action='store_true')
    parser.add_argument('--prepare-opening-update', action='store_true')
    parser.add_argument('--direct-tables', action='store_true',
                        help='keep gameplay table pages literal for direct SPI reads')
    parser.add_argument('--flash-table-directory', action='store_true',
                        help='look up fight table ranges in flash')
    parser.add_argument('--check-cold-pose', action='store_true')
    parser.add_argument('--fast-packed-decode', action='store_true')
    parser.add_argument('--check-pose-inflate', action='store_true')
    parser.add_argument('--check-scheduled-pose', action='store_true')
    parser.add_argument('--reuse-pose-rows', action='store_true')
    parser.add_argument('--stream-pose-record', action='store_true')
    parser.add_argument('--prefetch-pose-record', action='store_true')
    parser.add_argument('--scheduled-pose-index', type=int, default=35)
    parser.add_argument('--verify-first-pose-request', action='store_true')
    parser.add_argument('--verify-second-pose-request', action='store_true')
    parser.add_argument('--second-switch-reference', type=Path)
    parser.add_argument('--verify-idle-updates', type=int, default=0)
    parser.add_argument('--verify-attack-windup', action='store_true')
    parser.add_argument('--verify-attack-impact', action='store_true')
    parser.add_argument('--compact-entry-state', action='store_true')
    parser.add_argument('--verify-live-crowd', action='store_true')
    parser.add_argument('--cooperative-crowd',action='store_true',help='experimental field-budgeted crowd builder; may increase visible latency')
    parser.add_argument('--advance-gameplay',action='store_true',help='prepare updates ahead of publication after the asset loads finish')
    parser.add_argument('--cache-crowd',action='store_true',help='stage exact centered low-pose crowd composites in retired packed-common space')
    parser.add_argument('--defensive-mac',action='store_true',help='resident native dodge, duck and guard descriptors with direct selector reads')
    parser.add_argument('--punching',action='store_true',help='shared crowd composites, resident reaction 8 and native left-body punch frames')
    parser.add_argument('--input-script',type=Path,help='physical pad events used for the supplied opening reference')
    parser.add_argument('--verify-gameplay-updates', type=int, default=0)
    parser.add_argument('--build-only', action='store_true')
    args = parser.parse_args()
    if args.punching:
        args.defensive_mac=True
        if args.verify_gameplay_updates!=1200:parser.error('--punching uses a fixed 1200-update maximum and exits at fight-over')
    if args.defensive_mac and not (args.cache_crowd and args.verify_gameplay_updates>521):
        parser.error('--defensive-mac requires the complete cached bout controller')
    if args.input_script and not args.defensive_mac:
        parser.error('--input-script requires --defensive-mac')
    input_events=[]
    if args.input_script:
        if not args.opening_reference:parser.error('--input-script requires --opening-reference')
        from fight_input_script import read_script
        input_events=read_script(args.input_script)
        if input_events[0]['tick']<11:parser.error('input events must follow the initial handoff checks')
        if not (args.opening_reference/'input-script.json').exists() or input_events!=read_script(args.opening_reference/'input-script.json'):
            parser.error('input script differs from the captured reference')
    if args.advance_gameplay and (args.verify_gameplay_updates<=450 or args.cooperative_crowd):
        parser.error('--advance-gameplay requires more than 450 updates and the blocking crowd builder')
    if args.cache_crowd and (args.verify_gameplay_updates<=450 or args.cooperative_crowd or args.advance_gameplay):
        parser.error('--cache-crowd requires more than 450 updates and the regular blocking update schedule')
    if args.cooperative_crowd and not args.verify_live_crowd:
        parser.error('--cooperative-crowd requires --verify-live-crowd')
    if args.prepare_opening_update and not (args.check_opening_update and args.direct_tables):
        parser.error('--prepare-opening-update requires --check-opening-update and --direct-tables')
    if args.flash_table_directory and not (args.check_opening_update or args.check_packed_tables):
        parser.error('--flash-table-directory requires a packed table or update check')
    if args.check_cold_pose and not (args.check_opening_update and args.match==11):
        parser.error('--check-cold-pose requires the Sandman opening update check')
    if args.fast_packed_decode and not args.check_cold_pose:
        parser.error('--fast-packed-decode requires --check-cold-pose')
    if args.check_pose_inflate and not (args.check_opening_update and args.check_packed_tables
                                        and args.match==11):
        parser.error('--check-pose-inflate requires the Sandman opening update and table checks')
    if args.check_scheduled_pose and not (args.prepare_opening_update and args.check_packed_tables
                                          and not args.check_pose_inflate and not args.check_cold_pose):
        parser.error('--check-scheduled-pose requires the prepared opening and table checks')
    if args.reuse_pose_rows and not args.check_scheduled_pose:
        parser.error('--reuse-pose-rows requires --check-scheduled-pose')
    if args.stream_pose_record and not args.reuse_pose_rows:
        parser.error('--stream-pose-record requires --reuse-pose-rows')
    if args.prefetch_pose_record and not args.stream_pose_record:
        parser.error('--prefetch-pose-record requires --stream-pose-record')
    if args.verify_first_pose_request and not args.prefetch_pose_record:
        parser.error('--verify-first-pose-request requires --prefetch-pose-record')
    if args.verify_second_pose_request and not args.verify_first_pose_request:
        parser.error('--verify-second-pose-request requires --verify-first-pose-request')
    if args.second_switch_reference and not args.verify_second_pose_request:
        parser.error('--second-switch-reference requires --verify-second-pose-request')
    if args.verify_gameplay_updates:
        if not 100<=args.verify_gameplay_updates<=(1200 if args.punching else 979):
            parser.error('--verify-gameplay-updates supports 100 through 979, or 1200 with --punching')
        if args.verify_gameplay_updates>521 and not args.cache_crowd:
            parser.error('updates beyond 521 require --cache-crowd and the neutral-bout records')
        if args.verify_gameplay_updates>166 and not args.verify_live_crowd:
            parser.error('updates beyond 166 require --verify-live-crowd for the followup loader')
        args.verify_attack_impact=True
    if args.verify_live_crowd:
        if not args.verify_gameplay_updates:
            args.verify_gameplay_updates=100
        args.verify_attack_impact=True
        args.compact_entry_state=True
    if args.verify_attack_impact:
        args.verify_attack_windup=True
    if args.verify_attack_windup:
        if not args.verify_second_pose_request:
            parser.error('--verify-attack-windup requires --verify-second-pose-request')
        args.verify_idle_updates=args.verify_gameplay_updates or (100 if args.verify_attack_impact else 80)
    if args.verify_idle_updates and not (args.verify_second_pose_request and
                         10<=args.verify_idle_updates<=((1200 if args.punching else 979) if args.verify_gameplay_updates else 100 if args.verify_attack_impact else 80 if args.verify_attack_windup else 65)):
        parser.error('--verify-idle-updates requires the second request and a limit from 10 to 65; '
                     'use --verify-attack-windup to extend to 80')
    out = args.out.resolve()
    cartridge = (ROOT / 'default/PUNCHOUT.UZE').read_bytes()
    wire, frames, handoff, _, window = payload_for(
        cartridge, args.assets, args.match, args.round, 8, 14 if args.match == 4 else None)
    movie_end = len(wire)
    if args.scan_opening_fight and ((args.match,args.round) != (11,2) or
                                   not args.prepare_opening_mac):
        parser.error('--scan-opening-fight requires Sandman round two and --prepare-opening-mac')
    reference = None
    if args.opening_reference:
        if not args.scan_opening_fight:
            parser.error('--opening-reference requires --scan-opening-fight')
        reference = json.loads((args.opening_reference/'state.json').read_text())
    graphics, detail = prepare_graphics(cartridge, args.match, args.round,
                                        selected_pose=None if reference is None else reference['po_pose'])
    mac = opening_mac(cartridge, args.match) if args.prepare_opening_mac else b''
    relocated_mac=bool(args.verify_attack_impact and args.verify_gameplay_updates)
    mac_records=[]
    if relocated_mac:
        hit=opening_mac(cartridge,args.match,8)
        mac_records.append((len(graphics),hit,mac_row_ids(hit[1],8)))
        graphics += hit
    if relocated_mac:
        mac_records.append((len(graphics),mac,mac_row_ids(mac[1])))
    graphics += mac
    target, layout = attach_prep(wire, graphics, window,
        literal_ranges=tuple((at,at+len(data)) for at,data,_ in mac_records),optimal=relocated_mac)
    if args.measure_expansion and args.common_first:
        parser.error('--measure-expansion requires the original asset order')
    if args.direct_tables and not (args.check_opening_update or args.check_packed_tables):
        parser.error('--direct-tables requires a packed table or update check')
    control_packet=b'';defensive_mac=None;punching=None
    if args.defensive_mac:
        from defensive_mac_assets import packet as defensive_packet
        control_packet=defensive_packet(cartridge,0)
    if args.punching:
        from punching_assets import mac_packet as punch_packet,pose_record,selection_packet,head_record,reaction_packets,MAC_POSES as PUNCH_MAC_POSES
        p8_prefix,p8_tail=pose_record(cartridge)
        punch_mac=punch_packet(cartridge)
        p7_prefix,p7_tail=head_record(cartridge)
        punching=dict(ring=(args.opening_reference/'ring.bin').read_bytes(),reactions=reaction_packets(cartridge),prefix=p8_prefix,tail=p8_tail,mac=punch_mac,early=selection_packet()+punch_mac+p7_prefix+p8_tail+p7_tail,
                      entry=(args.opening_reference/'pre-update.bin').read_bytes())
        assert len(punching['entry'])==0x494
    assets, regions = pack_assets(cartridge, args.match, common_first=args.common_first,
                                  direct_tables=args.direct_tables,literal_selector=args.cache_crowd,control_packet=control_packet,punching=punching)
    initial_bytes = struct.unpack_from('<H', wire)[0] * SECTOR
    streamed = pack_stream(wire, window, target, graphics, movie_end, layout['prep_source'], assets)
    if control_packet:
        control_offset=regions['fight']['offset']-len(control_packet)
        assert control_offset>=len(streamed[0][1]),'Crowd cache would overwrite defensive Mac data'
        offset=control_offset
        for at,span in streamed:
            if offset<len(span):
                control_address=at+offset;assert offset+len(control_packet)<=len(span);break
            offset-=len(span)
        else:raise AssertionError('Control packet outside packed spans')
        assert 65536<=control_address<131072 and control_address+len(control_packet)<=101888
        defensive_mac=dict(address=control_address,bytes=len(control_packet),offset=control_offset)
    expansion, expanded = None, ()
    if args.measure_expansion and mac:
        parser.error('choose either --measure-expansion or --prepare-opening-mac')
    if args.measure_expansion:
        if (args.match, args.round) != (11, 2):
            parser.error('--measure-expansion requires Sandman round two')
        expansion, expanded = expansion_probe(
            cartridge, args.match, target, graphics, streamed, regions)
    impact_mac = None
    color_decoder=''
    if mac:
        expansion = mac_publish_probe(target+len(graphics)-len(mac), mac,relocated_mac)
        if args.scan_opening_fight:
            color_decoder,raster_code=fight_raster_probe(cartridge,target,detail,reference,
                                                        updated=args.check_opening_update)
            expansion+=raster_code
    flags = ('-DPO_SHARED_SCENE_READ=1', '-DPB_OUTPUT=po_commands+512')
    if args.cache_crowd:
        flags += ('-DPO_PACKED_LITERAL_ONLY=1',)
    if args.defensive_mac:flags+=('-DPO_PACKED_VM_ONLY=1',)
    assembly = (ROOT / 'src/PackingDecode.s',)
    if color_decoder:
        assembly += (ROOT/'src/FightPaletteDecode.s',)
        flags += ('-DPO_PACKED_FIGHT_PALETTE=1',)
    if args.scan_opening_fight:
        flags += ('-DPO_PROBE_FIGHT_RASTER=1',)
    if mac:
        flags += ('-DPO_PROBE_MAC_PUBLISH=1',)
        row_ids = mac_row_ids(mac[1])
        assert len(row_ids) == mac[1]
        out.mkdir(parents=True, exist_ok=True)
        rows = out/'HandoffMacRows.s'
        rows.write_text('.section .progmem.data\n.global handoff_mac_rows\nhandoff_mac_rows:\n'
                        + ''.join(f' .word pm(po_mac_row_{row})\n' for row in row_ids))
        if args.verify_attack_impact:
            impact_mac = opening_mac(cartridge,args.match,8)
            hit_ids = mac_row_ids(impact_mac[1],8)
            origins = impact_mac[2+2*impact_mac[1]:]
            with rows.open('a') as target_rows:
                target_rows.write('.global handoff_hit_rows\nhandoff_hit_rows:\n'
                    + ''.join(f' .word pm(po_mac_row_{row})\n'
                              + ('' if args.verify_gameplay_updates else f' .byte {origin}\n')
                              for row,origin in zip(hit_ids,origins)))
        if not relocated_mac:
            assembly += (rows,)
    expected_hud = None if reference is None else (args.opening_reference/'ring.bin').read_bytes()[:1280]
    expected_graphics = graphics if expected_hud is None else expected_hud + graphics[1280:]
    prefix, tables, c_units = '', None, ()
    update = pre_update = None
    delayed_tables = ''
    if args.check_packed_tables or args.check_opening_update:
        if not args.scan_opening_fight:
            parser.error('--check-packed-tables requires --scan-opening-fight')
        prefix, code, tables = packed_tables_probe(resource(cartridge, args.match),
                                                  streamed, regions['fight'], args.direct_tables,
                                                  args.flash_table_directory)
        if args.check_packed_tables:
            if args.verify_first_pose_request:
                delayed_tables = code
            else:
                expansion += code
        else:
            tables = None
        flags += ('-DPO_PACKED_FIGHT_TABLES=1',)
        if args.flash_table_directory:
            flags += ('-DPO_PACKED_TABLE_DIRECTORY=1',)
        c_units = (ROOT/'src/PlayableStorage.c',)
    if args.scan_opening_fight:
        prefix += color_decoder
    if args.check_opening_update:
        if not args.opening_reference:
            parser.error('--check-opening-update requires --opening-reference')
        declarations, code, update, pre_update = opening_update_probe(
            args.opening_reference, early=args.prepare_opening_update,compact=args.compact_entry_state,packed_entry=args.punching)
        if args.prepare_opening_update:
            flags += ('-DPO_PREPARE_OPENING_UPDATE=1',)
        else:
            flags += ('-DPO_TRACE_PACKED_FIGHT=1',)
        prefix += declarations
        expansion = code + expansion
    pose_sample = None
    if args.check_cold_pose:
        code, pose_sample = cold_pose_probe(resource(cartridge,args.match))
        expansion += code
    if args.fast_packed_decode or args.check_scheduled_pose:
        flags += ('-DPO_PACKED_FAST_DECODE=1',)
        decoder = out/'FightDecode.s'
        decoder.write_text('#undef PB_OUTPUT\n#define PB_FIGHT_DECODER 1\n'
                           f'#include "{ROOT/"src/PackingDecode.s"}"\n')
        assembly += (decoder,)
    inflated_pose = None
    if args.check_pose_inflate:
        code, inflated_pose = pose_inflate_probe(resource(cartridge,args.match))
        expansion += code
    scheduled_pose = pose_prefetch = second_pose = idle_trace = None
    count_pose=args.verify_gameplay_updates>450
    late_bout=None
    cache_packet=b'';cache_entries=[]
    if args.cache_crowd:
        from compact_crowd_cache import packet
        if args.verify_gameplay_updates>521:
            from neutral_bout_assets import pose_records,mac_packet
            if args.punching:
                from compact_crowd_cache import shared_packet
                cache_packet,cache_entries=shared_packet(cartridge,(args.opening_reference/'ring.bin').read_bytes());extra_cache=b''
            else:cache_packet,cache_entries,extra_cache=packet(cartridge,(args.opening_reference/'ring.bin').read_bytes(),late=True)
            pose_raw,pose_packed,metadata=pose_records(cartridge)
            mac_late,mac_stride,mac_poses=mac_packet(cartridge)
            late_bout=dict(extra_cache=extra_cache,pose_raw=pose_raw,pose_packed=pose_packed,metadata=metadata,
                           mac_packet=mac_late,mac_stride=mac_stride,mac_poses=mac_poses,
                           payload=extra_cache+metadata+mac_late+pose_packed)
        else:
            cache_packet,cache_entries=packet(cartridge,(args.opening_reference/'ring.bin').read_bytes())
        assert streamed[0][0]==101888 and len(cache_packet)<=len(streamed[0][1])<=regions['fight']['offset']
    fall_packet=fall_mac_packet(cartridge,count_pose=count_pose) if args.verify_gameplay_updates>431 else b''
    fall_payload_offset=None
    if args.check_scheduled_pose:
        anchor = target+detail['ring_bytes'] if args.reuse_pose_rows else None
        prefetch_address = 12288 if args.prefetch_pose_record else None
        fight = resource(cartridge,args.match)
        requests = []
        if args.verify_first_pose_request:
            trace = json.loads((args.opening_reference/'pose-trace.json').read_text())
            for i, row in enumerate(trace,1):
                assert row['tick']==i
                requests.append(row['pose'])
                if row['pose'] != reference['po_pose']:
                    break
            assert requests[-1] != reference['po_pose']
            args.scheduled_pose_index = requests[-1]
        if not 0 <= args.scheduled_pose_index < struct.unpack_from('<H',fight,10)[0]:
            parser.error('--scheduled-pose-index is outside the opponent pose table')
        code, scheduled_pose, pose_payload = scheduled_pose_probe(
            fight,reference,pose=args.scheduled_pose_index,anchor_address=anchor,
            cartridge_payload=args.stream_pose_record,prefetch_address=prefetch_address,
            requests=requests)
        if prefetch_address is not None:
            assert max(len(pixels) for _,pixels,_ in frames)+FRONT <= prefetch_address
            assert prefetch_address+len(pose_payload) <= FRONT+STRIDE
            pose_prefetch = prefetch_address,len(pose_payload)
            streamed += ((prefetch_address,pose_payload),)
        expansion += code
        wire.extend(pose_payload)
        if args.verify_second_pose_request:
            second_requests = []
            for row in trace[len(requests):]:
                second_requests.append(row['pose'])
                if row['pose'] != requests[-1]:
                    break
            if not second_requests or second_requests[-1] == requests[-1]:
                parser.error('reference trace does not contain a second pose change')
            second_code, second_pose, second_payload = scheduled_pose_probe(
                fight,reference,pose=second_requests[-1],anchor_address=anchor,
                cartridge_payload=True,requests=second_requests,target=6656,
                update_offset=len(requests),load_while_updating=True)
            # Transfer the next record while the first replacement waits for
            # its gameplay request. Both decoded buffers remain independent.
            count = (len(scheduled_pose[1])+255)//256
            first_code = code.replace('uint16_t at=12288;',
                f'uint16_t at=12288;stream_low=120320UL;po_anim={120320+len(second_payload)}UL;'
                f'stream_left={len(second_payload)//SECTOR};')
            loop = f'while(block<{count} && GetVsyncCounter()==update_field){{'
            assert loop in first_code
            first_code = first_code.replace(loop,
                f'while((block<{count} || stream_left) && GetVsyncCounter()==update_field){{'
                f'if(update+1==sizeof requests && block=={count})break;'
                f'if(block=={count}){{stream_step();if(stream_error)return 0;continue;}}')
            assert expansion.endswith(code)
            expansion = expansion[:-len(code)] + first_code
            setup = (f'stream_low=120320UL;po_anim={120320+len(second_payload)}UL;'
                     f'stream_left={len(second_payload)//SECTOR};')
            assert setup in second_code
            second_code = second_code.replace(setup,'if(stream_error)return 0;')
            for marker in ('begin','ready','published','loaded'):
                second_code = second_code.replace(f'scheduled_pose_{marker}',
                                                  f'second_pose_{marker}')
            second_code = second_code.replace('scheduled_request_verified',
                                              'second_request_verified')
            second_code = second_code.replace('scheduled_update_verified','second_update_verified')
            second_code = second_code.replace('return 0;', '{po_error=70;return 0;}')
            expansion += '{\n'+second_code+'\n}\n'
            wire.extend(second_payload)
            if args.verify_idle_updates:
                if args.punching:
                    assert trace[-1].get('fight_over') and len(trace)<=1200
                    args.verify_idle_updates=len(trace)
                if len(trace)<args.verify_idle_updates:
                    parser.error('reference trace is shorter than --verify-idle-updates')
                declarations, idle_code, idle_trace, attack_payload, attack_prepared, replacement = idle_cycle_probe(
                    fight,reference,trace[:args.verify_idle_updates],anchor,
                    attack=args.verify_attack_windup,impact_mac=impact_mac,
                    return_mac=(target+len(graphics)-len(mac),mac) if args.verify_gameplay_updates else None,
                    followup=args.verify_gameplay_updates>166,cooperative=args.cooperative_crowd,
                    retain_punch=args.verify_gameplay_updates>200,
                    fall_mac=fall_packet,
                    count_pose=count_pose,
                    advance=args.advance_gameplay,
                    crowd_cache=cache_packet,
                    late_bout=late_bout,
                    defensive_mac=defensive_mac,
                    punching=punching,
                    live_crowd=resource(cartridge,107)[:regions['crowd']['unpacked_bytes']]
                    if args.verify_live_crowd else None)
                if args.verify_live_crowd:
                    from probe_128k_live_crowd import compositor,fixture_source
                    assembly += (ROOT/'src/CompactCrowdEncode.s',ROOT/'src/CompactCrowdBlend.s')
                    flags += ('-DPO_COMPACT_CROWD_LOOKUP=1',)
                    prefix += compositor(fight,resource(cartridge,107),cooperative=args.cooperative_crowd,early=count_pose,cached=args.cache_crowd,shared_late_rows=late_bout is not None,direct_pose8=args.punching)
                    idle_code += fixture_source(21 if args.verify_gameplay_updates>166 else 17,cooperative=args.cooperative_crowd,cached=args.cache_crowd,late=late_bout is not None,punching=args.punching)
                if fall_packet:fall_payload_offset=len(wire)+len(attack_payload)-len(fall_packet)-len(cache_packet)-(len(late_bout['payload']) if late_bout else 0)
                wire.extend(attack_payload)
                prefix += declarations
                expansion += '{\n'+idle_code+'\n}\n'
        if args.verify_live_crowd:
            # Retain the native crowd tables in this span during composition.
            # The exhaustive table sweep remains in the preceding impact test.
            delayed_tables=''
            tables=None
        expansion += delayed_tables
    def relocate_mac_payload(payload,linked):
        nonlocal expected_graphics,streamed,control_packet
        symbols={p[-1]:int(p[0],16) for line in linked.splitlines()
                 if len(p:=line.split())>=3}
        relocated=bytearray(graphics)
        for at,data,ids in mac_records:
            height=data[1]
            for y,row in enumerate(ids):
                address=symbols[f'po_mac_row_{row}']//2
                relocated[at+2+y]=address&255
                relocated[at+2+height+y]=address>>8
        patched=bytearray(payload)
        if defensive_mac:
            control_packet=defensive_packet(cartridge,control_address,symbols)
            asset_start=streamed[0][0]
            patched[asset_start+control_offset:asset_start+control_offset+len(control_packet)]=control_packet
            combined=bytearray(b''.join(data for _,data in streamed))
            combined[control_offset:control_offset+len(control_packet)]=control_packet
            if punching:
                punch_mac=punch_packet(cartridge,symbols);punching['mac']=punch_mac
                combined[33888:33888+len(punch_mac)]=punch_mac
                patched[asset_start+33888:asset_start+33888+len(punch_mac)]=punch_mac
            pieces=[];off=0
            for address,data in streamed:
                pieces.append((address,bytes(combined[off:off+len(data)])));off+=len(data)
            streamed=tuple(pieces)
        source=layout['prep_source']
        for at in range(0,len(graphics),256):
            stored,literal=struct.unpack_from('<HB',patched,source)
            size=min(256,len(graphics)-at)
            if any(at<begin+len(data) and at+size>begin for begin,data,_ in mac_records):
                assert literal and stored==size
                patched[source+3:source+3+stored]=relocated[at:at+size]
            source+=3+stored
        assert source==layout['prep_source']+layout['prep_packed_bytes']
        expected_graphics=bytes(relocated) if expected_hud is None else expected_hud+relocated[1280:]
        if fall_packet:
            packet=fall_mac_packet(cartridge,symbols,count_pose=count_pose)
            assert len(packet)==len(fall_packet) and fall_payload_offset is not None
            patched[fall_payload_offset:fall_payload_offset+len(packet)]=packet
        if late_bout:
            packet,stride,poses=mac_packet(cartridge,symbols)
            assert stride==late_bout['mac_stride'] and poses==late_bout['mac_poses'] and len(packet)==len(late_bout['mac_packet'])
            late_at=fall_payload_offset+len(fall_packet)+len(cache_packet)+len(late_bout['extra_cache'])+len(late_bout['metadata'])
            patched[late_at:late_at+len(packet)]=packet
            late_bout['mac_packet']=packet
        return bytes(patched)

    generated_main=main_source(expansion,punching=args.punching,hud_target=target if reference is not None else None,
                               prefix=prefix,pre_update=pre_update,pose_prefetch=pose_prefetch)
    if args.defensive_mac:
        generated_main,n=re.subn(r'PO_ReadPackedFight\(32768UL\+64\+core\.fight_graphics\.a1,&(\w+),1\);',
                                 r'\1=compact_fight_selector(core.fight_graphics.a1);',generated_main)
        assert n==4,(n,'Unexpected selector-call inventory')
    link_and_pack(out,generated_main, wire,
                  transform=opening_hud_source if reference is not None else stream_instrument,
                  extra_flags=flags,
                  assembly=assembly, c_units=c_units,scratch_bytes=512,
                  payload_transform=relocate_mac_payload if relocated_mac else None)
    if args.build_only:
        return
    report = exercise(out, ROOT.parents[1] / 'tools/CUzeboxEX/cuzebox', args.port, frames, handoff,
                      prepared=(target, expected_graphics), streamed=streamed,
                      verify_all_frames=args.verify_all_frames, sd_preset=args.sd_preset,
                      expanded=expanded,
                      fight_scan=args.scan_opening_fight,
                      packed_tables=tables,
                      cold_pose=pose_sample,
                      inflated_pose=inflated_pose,
                      scheduled_pose=scheduled_pose,
                      second_pose=second_pose,
                      second_record=second_payload if args.verify_second_pose_request else None,
                      idle_trace=idle_trace,
                      attack_prepared=attack_prepared if args.verify_attack_windup else (),
                      mac_reactions={pose:expected_mac_commands(out,opening_mac(cartridge,args.match,pose),mac_row_ids(opening_mac(cartridge,args.match,pose)[1],pose),hide=pose==11 or 46<=pose<=77,x=-18 if pose==5 else 18 if pose==6 else 0)
                                     for pose in (((FALL_MAC_POSES+late_bout['mac_poses']) if late_bout else FALL_MAC_POSES if fall_packet else (0,8))+
                                                  (DEFENSIVE_MAC_POSES if args.defensive_mac else ())+
                                                  (PUNCH_MAC_POSES if args.punching else ()))}
                      if impact_mac is not None else {},
                      live_crowd=resource(cartridge,107) if args.verify_live_crowd else None,
                      crowd_case_pose=21 if args.verify_gameplay_updates>166 else 17,
                      replacement=replacement if args.verify_gameplay_updates>166 else None,
                      retained_pose=next((p for p in attack_prepared if p[0]==12416),None)
                      if args.verify_gameplay_updates>200 else None,
                      fall_packet=(FALL_MAC_ADDRESS,(out/'PORASTER.UZE').read_bytes()[512+61440+fall_payload_offset:512+61440+fall_payload_offset+len(fall_packet)])
                      if fall_packet else None,
                      count_pose=((80236,reaction_packets(cartridge)[14700:]) if args.punching else (12416,count_pose_record(cartridge)[0])) if count_pose else None,
                      crowd_cache=(101888,cache_packet) if args.cache_crowd else None,
                      late_bout=late_bout,
                      input_events=input_events,
                      defensive_mac=(control_address,control_packet) if defensive_mac else None,
                      punching=punching,
                      core_trace=(args.opening_reference/'core-trace.bin').read_bytes()
                      if idle_trace is not None and (args.opening_reference/'core-trace.bin').exists()
                      else None,
                      hud_trace=(args.opening_reference/'hud-trace.bin').read_bytes()
                      if idle_trace is not None and (args.opening_reference/'hud-trace.bin').exists()
                      else None,
                      opening_update=update,
                      hud_reference=(target, expected_hud)
                      if reference is not None else None,
                      opponent_reference=((args.opening_reference/'commands.bin').read_bytes(),
                                          resource(cartridge, args.match)) if reference else None,
                      crowd_reference=(target+detail['ring_bytes']+detail['pose_bytes'],
                                       (args.opening_reference/'crowd.bin').read_bytes())
                      if reference else None,
                      mac_commands=expected_mac_commands(out, mac, row_ids) if mac else None)
    report.update(match=args.match, round=args.round, handoff_field=handoff,
                  asset_regions=regions, packed_asset_bytes=len(assets),
                  sd_preset=args.sd_preset or 'emulator default',
                  cartridge_sha256=hashlib.sha256(cartridge).hexdigest(),
                  diagnostic_sha256=hashlib.sha256((out / 'PORASTER.UZE').read_bytes()).hexdigest(),
                  placements=[(address, len(data)) for address, data in streamed])
    if args.verify_gameplay_updates>200:
        retained=next((p for p in attack_prepared if p[0]==12416),None)
        assert retained is not None
        report['retained_punch']=dict(pose=17,address=retained[0],bytes=len(retained[1]))
    report['supported_mac_poses']=list((FALL_MAC_POSES+late_bout['mac_poses']) if late_bout else FALL_MAC_POSES if fall_packet else (0,8))
    if defensive_mac:
        from defensive_mac_assets import POSES
        report['defensive_mac']=defensive_mac
        report['supported_mac_poses']+=list(POSES)
        report['input_script']=input_events
    if punching:
        report['punching']=dict(pose=8,prefix_address=112128,prefix_bytes=len(p8_prefix),tail_address=122880,
            tail_bytes=len(p8_tail),mac_address=60000,mac_bytes=len(punch_mac),maximum_updates=1200,
            copied_bytes=0,cache_bytes=len(cache_packet),resident_reactions={4:80236,7:65536,8:70436,26:75336},resident_crowd_address=46080)
        report['supported_mac_poses']+=list(PUNCH_MAC_POSES)
        report['retained_punch']['retired_at_update']=next(r['tick'] for r in trace if r['mac']==14)
    if late_bout:
        report['neutral_bout_records']=dict(pose3_address=12416,pose2_metadata_address=24576,
            pooled_pose_bytes=len(pose_raw),extra_cache_address=122880,extra_cache_bytes=len(extra_cache),
            mac_address=124416,mac_bytes=len(mac_late),mac_plane_stride=mac_stride,
            font_address=24856,pose4_retired_at_update=467)
    if fall_packet:
        report['fall_mac_packet']=dict(address=FALL_MAC_ADDRESS,bytes=len(fall_packet),payload_offset=fall_payload_offset)
    if count_pose:
        report['retained_punch']['retired_at_update']=next(r['tick'] for r in trace if r['mac']==14) if punching else 371
        report['count_pose']=dict(pose=4,address=12416,bytes=3544)
        report['advance_gameplay']=args.advance_gameplay
    if args.cache_crowd:
        report['crowd_cache']=dict(address=101888,bytes=len(cache_packet),entries=cache_entries)
    if punching:
        from punching_assets import annotate_lifetimes
        annotate_lifetimes(report,trace)
    if scheduled_pose is not None:
        report['scheduled_pose_index'] = args.scheduled_pose_index
        if requests:
            report['verified_live_pose_requests'] = requests
            if second_pose is not None:
                report['verified_second_pose_requests'] = second_requests
                if args.second_switch_reference:
                    expected = json.loads(args.second_switch_reference.read_text())
                    actual = dict(tick=len(requests)+len(second_requests),
                                  pose=second_requests[-1],
                                  published_field=report['second_pose_publish_fields'],
                                  scan_field=report['second_pose_scan_fields'])
                    assert actual == expected, (actual,expected)
                    report['shipping_second_pose_switch_matched'] = True
            switch_path = args.opening_reference/'first-pose-switch.json'
            if switch_path.exists():
                expected = json.loads(switch_path.read_text())
                actual = dict(tick=len(requests), pose=requests[-1],
                              published_field=report['scheduled_pose_publish_fields'],
                              scan_field=report['scheduled_pose_scan_fields'])
                assert actual == expected, (actual, expected)
                report['shipping_first_pose_switch_matched'] = True
    if mac:
        report['prepared_idle_mac'] = dict(address=target+len(graphics)-len(mac),
                                          bytes=len(mac))
        if update is None:
            assert report['idle_mac_commands_ready_field'] == handoff, report
    preloaded = struct.unpack_from('<H', wire)[0] * SECTOR - initial_bytes
    report['asset_bytes_preloaded'] = preloaded
    report['assets_fully_preloaded'] = [
        name for name, region in regions.items()
        if region['offset'] + region['packed_bytes'] <= preloaded]
    if expanded:
        report.update(expanded_free_bytes=CAPACITY-report['expanded_verified_bytes'],
                      expansion_lateness=report['expanded_ready_field']-handoff,
                      expanded_placements=[(address, len(data)) for address, data in expanded])
    if reference and not args.verify_first_pose_request and (args.opening_reference/'fight-opening.bmp').exists():
        from PIL import Image

        with Image.open(args.opening_reference/'fight-opening.bmp') as expected_file, \
             Image.open(out/'fight-raster.bmp') as actual_file:
            assert expected_file.size == actual_file.size
            expected = expected_file.convert('RGB')
            actual = actual_file.convert('RGB')
            report['opening_rgb_pixels_compared'] = expected.width * expected.height
            report['opening_rgb_pixels_different'] = sum(
                a != b for a,b in zip(expected.getdata(), actual.getdata()))
    (out / 'stream-timing.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)
    if update is not None:
        assert not report['opening_update_state_differences'], report
    if args.prepare_opening_update:
        assert report['opening_update_prepared_field'] < handoff, report
        assert report['opening_update_field'] == handoff, report
        assert report['first_fight_raster_completed_field'] == handoff, report
        assert not report.get('opening_rgb_pixels_different'), report
    assert report.get('streamed_bytes') == aligned(len(assets))+(pose_prefetch[1] if pose_prefetch else 0), report
    assert not report['late_commits'] and report['handoff_marker_lateness'] == 0, report
    assert report['stream_last_field'] < handoff, report


if __name__ == '__main__':
    main()
