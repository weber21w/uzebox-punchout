"""Run the production inflater and atomic cropped playback on two SPI banks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import time

from build_bout_intros import changes
from compact_bout_intros import packed_length
from probe_128k_round_buffers import HEADER, ROOT, ROW, WIDTH, original_frames, resource
from probe_128k_round_scanout import MAIN, link_and_pack
from resident_deflate import pack as deflate
from resident_lz import _convert, unpack

FRONT = 1280
STRIDE = 16384
SECTOR = 512

TIMED_MAIN = MAIN[:MAIN.index('    uint8_t left=sector[0];')] + r'''
    uint16_t count=word(sector);
    for(uint32_t at=0;count;at+=512){
        SpiRamWriteFrom(at>>16,at,sector,512);
        if(!--count)break;
        if(FS_Next_Sector(&fs) || FS_Read_Sector(&fs)){crop_error=6;return 0;}
    }
    SpiRamReadInto(0,0,sector,256);
    uint16_t source=word(sector+2),window=word(sector+4);
    uint16_t blocks=word(sector+6),audio=word(sector+8),history=-window;
    SpiRamReadInto(0,512,(uint8_t*)po_palette,768);
    po_scene_palette=1;po_scene_bank=0;po_scene_offset=1280;
    po_scene=53;po_buffered=1;crop_mode=1;
    inflate_start(source,history,window);
    ((uint8_t*)&po_anim)[2]=0;
    po_stream_left=blocks;
    while(po_stream_left && po_ready<(po_window>>8))intro_prefetch();
    po_anim_due=anim_word();
    PO_AudioInit(audio);PO_AudioTrack(0);
    uint16_t boundary=GetVsyncCounter();
    while(GetVsyncCounter()==boundary)PO_AudioService();
    crop_start=GetVsyncCounter();
    SetRenderingParameters(32,192);
    crop_ready=1;
    while(!crop_done){
        PO_AudioService();
        po_age=GetVsyncCounter()-crop_start;
        scene_animate();
        intro_prefetch();
    }
    for(;;){PO_AudioService();WaitVsync(1);}
}
'''


def instrument(source):
    # Keep the shipping inflater, audio service and buffer swap. Record
    # deadlines at publication and stop before fight setup.
    decl = ('volatile uint16_t crop_start,crop_due,crop_actual,crop_commits;\n'
            'volatile uint8_t crop_done;\n')
    a = source.index('static void scene_start(void){')
    b = source.index('\n}', a) + 2
    source = source[:a] + decl + r'''static void scene_start(void){
    crop_due=po_anim_due;
    crop_actual=GetVsyncCounter()-crop_start;
    crop_done=1;
    __asm__ __volatile__(".global crop_handoff\ncrop_handoff:":::"memory");
}''' + source[b:]
    source = source.replace('if(CW->pad && !po_stream_left && po_ready<6){crowd_init();CW->pad=0;}', '')
    write = ('uint8_t epoch;do{epoch=po_epoch;SpiRamWriteFrom(po_scene_bank,to,pixels,n);}'
             'while(epoch!=po_epoch);')
    assert source.count(write) == 1
    source = source.replace(write, 'CrowdWrite(po_scene_bank,to,pixels,n);')
    a = source.index('static void scene_animate(void){')
    b = source.index('\n}', a) + 2
    buffered = source[a:b]
    # Transfer directly from the stable scene cache when a patch fits a page.
    # A page boundary still goes through the shipping refill and epoch logic.
    old = """            uint8_t i=0;
            while(i<n){
                pixels[i++]=inflate_byte();
                uint8_t take=-po_inflate_index;if(take>n-i)take=n-i;
                memcpy(pixels+i,sector+256+po_inflate_index,take);
                po_inflate_index+=take;i+=take;
            }"""
    new = """            uint8_t at=po_inflate_index;
            if(at && n<=(uint8_t)-at){
                pixels=sector+256+at;
                po_inflate_index=at+n;
            }else{
                uint8_t left=n;
                uint8_t *dst=pixels=po_lines+320;
                do{
                    at=po_inflate_index;
                    if(!at){
                        *dst++=inflate_byte();
                        if(!--left)break;
                        at=po_inflate_index;
                    }
                    uint8_t take=-at;
                    if(take>left)take=left;
                    memcpy(dst,sector+256+at,take);
                    po_inflate_index=at+take;
                    dst+=take;left-=take;
                }while(left);
            }"""
    assert old in buffered
    buffered = buffered.replace(old, new)
    buffered = buffered.replace('to=previous+anim_word();', 'to=previous+crop_word();')
    source = source[:a] + """static uint16_t crop_word(void){
    uint8_t at=po_inflate_index;
    if(at && at!=255){
        po_inflate_index=at+2;
        return word(sector+256+at);
    }
    uint16_t low=inflate_byte();
    return low|((uint16_t)inflate_byte()<<8);
}
""" + buffered + source[b:]
    marker = '((uint8_t*)&po_scene_offset)[1]^=64;'
    assert source.count(marker) == 1
    return source.replace(marker, marker + r'''
            crop_due=po_anim_due;
            crop_actual=GetVsyncCounter()-crop_start;
            ++crop_commits;
            __asm__ __volatile__(".global crop_commit\ncrop_commit:":::"memory");''')


def compact_frame(pixels, rows):
    layer = bytearray()
    for y, (_, _, left, count, margin) in enumerate(rows):
        layer.extend((left, count, margin))
        start = y * WIDTH + left
        layer.extend(pixels[start:start + count])
    return bytes(layer)


def displayed_codes(layer):
    codes = set()
    cursor = 0
    while cursor < len(layer):
        _, count, margin = layer[cursor:cursor + 3]
        cursor += 3
        if count != WIDTH:
            codes.add(margin)
        codes.update(layer[cursor:cursor + count])
        cursor += count
    assert cursor == len(layer)
    return codes


def check_patches(stream, frames, handoff):
    initial = frames[0][1]
    buffers = [bytearray(initial), bytearray(initial)]
    palette = bytearray(frames[0][2])
    cursor = 0
    for i, (due, expected, colors) in enumerate(frames[1:], 1):
        assert struct.unpack_from('<H', stream, cursor)[0] == due
        cursor += 2
        last = 0
        back = i & 1
        visible = displayed_codes(buffers[back ^ 1])
        while stream[cursor]:
            size, delta = struct.unpack_from('<BH', stream, cursor)
            assert size <= 128
            cursor += 3
            address = (last + delta) & 65535
            last = address + size
            if address & 32768:
                target = palette
                address &= 32767
            else:
                assert address // STRIDE == back
                target = buffers[back]
                address %= STRIDE
            assert address + size <= len(target)
            data = stream[cursor:cursor + size]
            if target is palette:
                assert all((address + j) % 256 not in visible or palette[address + j] == value
                           for j, value in enumerate(data))
            target[address:address + size] = data
            cursor += size
        cursor += 1
        assert buffers[back] == expected and palette == colors, (i, due)
    assert stream[cursor:cursor + 3] == struct.pack('<HB', handoff, 255)
    assert not any(stream[cursor + 3:])


def payload_for(cartridge, assets, match, round_number, gap, history_bits=None, uncropped=False):
    bundle = resource(cartridge, match + (53 if round_number == 2 else 67))
    movie = bundle[struct.unpack_from('<I', bundle, 4)[0]:]
    frames, handoff = original_frames(movie)
    if uncropped:
        source = struct.unpack_from('<H', movie, 256)[0]
        blocks = struct.unpack_from('<H', movie, 270)[0]
        window = struct.unpack_from('<H', movie, 266)[0]
        audio = struct.unpack_from('<H', movie, 8)[0]
        packed = packed_length(movie[source:], blocks * 256)
        wire = bytearray(movie[:source + packed])
        wire += bytes((-len(wire)) % SECTOR)
        assert len(wire) + 512 <= 131072 - window
        struct.pack_into('<5H', wire, 0, len(wire) // SECTOR, source, window, blocks, audio)
        return wire, frames, handoff, packed, window
    blob = (assets / f'm{match:02}-r{round_number}.bin').read_bytes()
    magic, count, _, audio_size, *_ = HEADER.unpack_from(blob)
    assert magic == b'RBP1'
    rows = list(ROW.iter_unpack(blob[HEADER.size:HEADER.size + count * ROW.size]))
    ready = [(due, compact_frame(pixels, rows), palette) for due, pixels, palette in frames]
    stream = bytearray()
    for i, (due, pixels, palette) in enumerate(ready[1:], 1):
        stream.extend(struct.pack('<H', due))
        older = ready[max(0, i - 2)][1]
        prior_palette = ready[i - 1][2]
        patches = [(0x8000 + at, data) for at, data in changes(prior_palette, palette)]
        patches.extend(((i & 1) * STRIDE + at, data) for at, data in changes(older, pixels, gap))
        previous = 0
        for address, data in patches:
            stream.extend(struct.pack('<BH', len(data), (address - previous) & 65535))
            stream.extend(data)
            previous = address + len(data)
        stream.append(0)
    stream.extend(struct.pack('<HB', handoff, 255))
    stream.extend(bytes((-len(stream)) % 256))
    choices = []
    for bits in (history_bits,) if history_bits else range(11, 15):
        packed = _convert(deflate(stream, bits))
        choices.append((len(packed) + (1 << bits), packed, 1 << bits))
    _, packed, window = min(choices)
    check_patches(unpack(packed, len(stream)), ready, handoff)
    audio_start = struct.unpack_from('<H', movie, 8)[0]
    audio = movie[audio_start:audio_start + audio_size]
    first = ready[0][1]
    wire = bytearray(FRONT + STRIDE + len(first))
    wire[512:1280] = ready[0][2]
    wire[FRONT:FRONT + len(first)] = first
    wire[FRONT + STRIDE:] = first
    audio_at = len(wire)
    wire += audio
    wire += bytes((-len(wire)) % SECTOR)
    source = len(wire)
    wire += packed
    wire += bytes((-len(wire)) % SECTOR)
    # The shipping decoder keeps the last five history pages in bank zero.
    assert source < 65536 and len(wire) + 512 <= 131072 - window
    struct.pack_into('<5H', wire, 0, len(wire) // SECTOR, source, window,
                     len(stream) // 256, audio_at)
    return wire, ready, handoff, len(packed), window


def exercise(out, emulator, port, frames, handoff, *, prepared=None, verify_all_frames=False,
             streamed=(), sd_preset=None, expanded=(), mac_commands=None, fight_scan=False,
             hud_reference=None, opponent_reference=None, crowd_reference=None,
             packed_tables=None, opening_update=None, cold_pose=None, inflated_pose=None,
             scheduled_pose=None, second_pose=None, idle_trace=None, core_trace=None,
             hud_trace=None, attack_prepared=(), second_record=None, mac_reactions=None,
             live_crowd=None, crowd_case_pose=17, replacement=None, retained_pose=None,
             fall_packet=None, count_pose=None, crowd_cache=None,late_bout=None,input_events=(),defensive_mac=None,punching=None):
    cartridge = out / 'PORASTER.UZE'
    (out/'probe-failure.json').unlink(missing_ok=True)
    args = [str(emulator), '--headless', '--paused', '--unthrottled', '--api-port', str(port),
            '--config', str(out / 'cuzebox.cfg'), str(cartridge)]
    with subprocess.Popen(args, cwd=out, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
        try:
            for _ in range(100):
                try:
                    with socket.create_connection(('127.0.0.1', port), timeout=.2):
                        break
                except OSError:
                    assert process.poll() is None
                    time.sleep(.1)
            else:
                raise TimeoutError('CUEX debug port')
            os.environ.update(PUNCHOUT_PROBE_DIR=str(out), PUNCHOUT_API_PORT=str(port))
            import playable_probe as p

            def until(name):
                if p.cmd('READ_REGS')['pc'] & 65535 == p.symbols[name] // 2:
                    p.cmd('STEP_INTO')
                p.cmd(f'RUN_TO {p.symbols[name] // 2}')
                deadline = time.monotonic() + 10
                while not p.cmd('GET_STATE')['paused']:
                    assert time.monotonic() < deadline, (name, {k:p.var(k) for k in ('punch_copy','punch_loaded') if k in p.symbols},p.var('po_error'),
                                                        p.var('stream_left',2),
                                                        p.var('vsync_counter',2),
                                                        p.var('po_age',2),
                                                        p.cmd('READ_REGS')['pc'])
                    time.sleep(.002)
                assert p.cmd('READ_REGS')['pc'] & 65535 == p.symbols[name] // 2

            p.cmd(f'LOAD_ROM WAIT {cartridge}')
            p.cmd('EMU_SET system_messages 0')
            p.cmd('SET_INPUT 0 0 10000')
            if sd_preset:
                p.cmd(f'SD_PRESET {sd_preset}')
            timings = []
            checkpoint_count = 0
            display_checkpoints = 0
            stack_guard = None
            for i, (due, pixels, palette) in enumerate(frames[1:], 1):
                until('crop_commit')
                if live_crowd is not None and stack_guard is None:
                    end=p.symbols['__bss_end']
                    sp=p.cmd('READ_REGS')['sp']
                    assert sp>end,('static SRAM/stack overlap',end,sp)
                    stack_guard=(end,sp-end)
                    for at in range(end,sp,64):
                        count=min(64,sp-at)
                        p.cmd('WRITE_MEM SRAM '+str(at&4095)+' '+' '.join(['165']*count))
                assert p.var('crop_banks') == 2 and p.var('crop_error') == 0
                assert p.var('crop_commits', 2) == i and p.var('crop_due', 2) == due, (
                    i, due, p.var('crop_commits', 2), p.var('crop_due', 2))
                timings.append(p.var('crop_actual', 2) - due)
                sample = i in (1, len(frames) // 2, len(frames) - 1)
                if sample or verify_all_frames:
                    address = FRONT + (i & 1) * STRIDE
                    assert p.var('po_scene_offset', 2) == address
                    assert p.read_region('SPIRAM', address, len(pixels)) == pixels, (i, due, 'pixels')
                    assert p.read_region('SRAM', 256, len(palette)) == palette, (i, due, 'palette')
                    checkpoint_count += 1
                if sample:
                    next_due = frames[i + 1][0] if i + 1 < len(frames) else handoff
                    if timings[-1] == 0 and next_due > due + 1:
                        until('crop_raster_latch')
                        regs = p.cmd('READ_REGS')['regs']
                        assert regs[12] | (regs[13] << 8) == address
                        field = (p.var('vsync_counter', 2) - p.var('crop_start', 2)) & 65535
                        assert field == due, (due, field, 'first scanout of committed buffer')
                        display_checkpoints += 1
            if not p.var('crop_done'):
                until('crop_handoff')
            assert p.var('crop_due', 2) == handoff and p.var('crop_done') == 1
            update_start_cycle = p.cmd('SD_STATUS')['cpu_cycle'] if opening_update is not None else None
            result = dict(commits=len(timings),
                        late_commits=[dict(field=frames[i][0], lateness=late)
                                      for i, late in enumerate(timings, 1) if late],
                        handoff_marker_lateness=p.var('crop_actual', 2) - handoff,
                        exact_buffer_and_palette_checkpoints=checkpoint_count,
                        display_checkpoints=display_checkpoints)
            if prepared is not None:
                address, expected = prepared
                assert p.var('prep_error') == 0 and p.var('prep_left') == 0
                assert p.read_region('SPIRAM', address, len(expected)) == expected
                result.update(prepared_bytes=len(expected), prep_first_field=p.var('prep_first', 2),
                              prep_last_field=p.var('prep_last', 2), prepared_pixels_match=True)
            if defensive_mac is not None:
                address,packet=defensive_mac
                assert p.read_region('SPIRAM',address,len(packet))==packet,'Defensive Mac packet not ready at handoff'
                result['defensive_mac_bytes_ready_at_handoff']=len(packet)
            if punching is not None:
                assert p.read_region('SPIRAM',112128,len(punching['prefix']))==punching['prefix'],'Pose 8 prefix missing at handoff'
            if streamed:
                result.update(stream_error=p.var('stream_error'),
                              stream_left=p.var('stream_left', 2),
                              stream_pulses=[p.var('stream_start_pulse'), p.var('stream_end_pulse')],
                              stream_last_field=p.var('stream_last', 2))
                if not result['stream_left'] and not result['stream_error']:
                    for address, expected in streamed:
                        assert p.read_region('SPIRAM', address, len(expected)) == expected
                    result['streamed_bytes'] = sum(len(expected) for _, expected in streamed)
            if expanded:
                until('handoff_expand_done')
                for address, expected in expanded:
                    assert p.read_region('SPIRAM', address, len(expected)) == expected, address
                result['expanded_ready_field'] = p.var('handoff_expand_field', 2)
                result['expanded_verified_bytes'] = sum(len(expected) for _, expected in expanded)
            if mac_commands is not None:
                if opening_update is not None:
                    until('opening_update_done')
                    address = p.symbols['core'] & 4095
                    actual = p.read_region('SRAM', address, len(opening_update))
                    result['opening_update_field'] = p.var('opening_update_field', 2)
                    if 'opening_update_prepared' in p.symbols:
                        result['opening_update_prepared_field'] = p.var('opening_update_prepared', 2)
                    result['opening_update_cycles_from_marker'] = (
                        p.cmd('SD_STATUS')['cpu_cycle'] - update_start_cycle) & 0xffffffff
                    result['opening_update_state_differences'] = [
                        i for i,(a,b) in enumerate(zip(actual,opening_update)) if a!=b]
                    if 'packed_cache_misses' in p.symbols:
                        result['opening_update_cache_misses'] = p.var('packed_cache_misses', 2)
                        mask = p.var('packed_table_pages', 4)
                        result['opening_update_table_pages'] = [304+i for i in range(32) if mask>>i&1]
                    assert not p.var('po_error'), result
                until('handoff_mac_ready')
                commands = p.read_region('SRAM', p.symbols['po_commands'] & 4095, 152*6)
                assert b''.join(commands[i+3:i+6] for i in range(0, len(commands), 6)) == mac_commands
                result['idle_mac_commands_ready_field'] = p.var('handoff_expand_field', 2)
            if fight_scan:
                until('handoff_fight_scan')
                if opponent_reference is not None:
                    assert p.read(p.symbols['po_storage']+588,6)==opponent_reference[1][48:54], 'Opening body colors'
                    result['opening_body_color_bytes_matched']=6
                if hud_reference is not None:
                    lookup = p.var('po_ring_palette')*256
                    (out/'top-palette.bin').write_bytes(p.read_region('SRAM',lookup+64,192)
                                                     +p.read_region('SRAM',lookup-192,192)
                                                     +p.read_region('SRAM',320,192))
                    (out/'palette-shadow.bin').write_bytes(p.read(p.symbols['po_storage']+552,42))
                result['first_fight_raster_field'] = (p.var('vsync_counter', 2) -
                                                      p.var('crop_start', 2)) & 65535
                until('po_body_pixels_done')
                result['fight_body_scanout_reached'] = True
                until('handoff_fight_end')
                result['first_fight_raster_completed_field'] = (p.var('vsync_counter', 2) -
                                                                p.var('crop_start', 2)) & 65535
                if opening_update is None:
                    assert result['first_fight_raster_field'] == handoff
                    assert result['first_fight_raster_completed_field'] == handoff
                if hud_reference is not None:
                    address, expected = hud_reference
                    actual = p.read_region('SPIRAM', address, len(expected))
                    result['opening_hud_different_bytes'] = sum(a != b for a,b in zip(actual, expected))
                    result['opening_hud_ready_field'] = p.var('opening_hud_field', 2)
                    (out/'opening-hud.bin').write_bytes(actual)
                    assert actual == expected
                if opponent_reference is not None:
                    commands, source = opponent_reference
                    actual = p.read_region('SRAM', p.symbols['po_commands'] & 4095, len(commands))
                    for i in range(0, len(commands), 6):
                        old, old_flags = struct.unpack_from('<HB', commands, i)
                        new, new_flags = struct.unpack_from('<HB', actual, i)
                        old += (old_flags & 128) << 9
                        new += (new_flags & 128) << 9
                        assert old_flags & 127 == new_flags & 127, i//6
                        assert p.read_region('SPIRAM', new, 32) == source[old-32768:old-32768+32], i//6
                    result['opening_opponent_rows_matched'] = len(commands)//6
                if crowd_reference is not None:
                    address, expected = crowd_reference
                    assert p.read_region('SPIRAM', address, len(expected)) == expected
                    result['opening_crowd_bytes_matched'] = len(expected)
                continuous = 'scheduled_request_verified' in p.symbols
                if packed_tables is not None and not continuous:
                    until('packed_table_done')
                    address, expected = packed_tables
                    assert not p.var('po_error')
                    assert p.read_region('SPIRAM', address, len(expected)) == expected
                    result['packed_fight_table_bytes_matched'] = len(expected)
                    result['packed_fight_table_sweep_done_field'] = p.var('packed_table_field', 2)
                if cold_pose is not None:
                    if (p.cmd('READ_REGS')['pc'] & 65535) != p.symbols['cold_pose_begin']//2:
                        until('cold_pose_begin')
                    start = p.cmd('READ_REGS')['cycle']
                    until('cold_pose_end')
                    end = p.cmd('READ_REGS')['cycle']
                    address, expected = cold_pose
                    assert not p.var('po_error')
                    assert p.read_region('SPIRAM', address, len(expected)) == expected
                    result['cold_pose_bytes_matched'] = len(expected)
                    result['cold_pose_cycles'] = (end-start) & 0xffffffff
                if scheduled_pose is not None:
                    if continuous:
                        # The CPU enters the first raster before the AVR begins
                        # the regular update loop. Keep the debugger at its end.
                        initial = p.var('crop_start',2)+handoff
                    else:
                        p.run(2)
                        p.cmd(f'SCREENSHOT {out/"fight-raster.bmp"}')
                        until('scheduled_pose_begin')
                        start = p.cmd('READ_REGS')['cycle']
                        initial = p.var('vsync_counter',2)
                    loaded = initial
                    command_base = p.symbols['po_commands'] & 4095
                    old = p.read_region('SRAM',command_base,912)
                    def verify_early(marker,first,last):
                        for tick in range(first,last+1):
                            until(marker)
                            actual_tick=(p.var('vsync_counter',2)-initial)&65535
                            assert not p.var('po_error') and actual_tick==tick,('early update field',marker,tick,actual_tick,p.var('po_error'))
                            if core_trace is not None:
                                assert p.read(p.symbols['core'],0x494)==core_trace[(tick-1)*0x494:tick*0x494],('early core',tick)
                                result['early_core_states_matched']=result.get('early_core_states_matched',0)+1
                            if hud_trace is not None:
                                assert p.read_region('SPIRAM',hud_reference[0],1280)==hud_trace[(tick-1)*1280:tick*1280],('early HUD',tick)
                                result['early_hud_frames_matched']=result.get('early_hud_frames_matched',0)+1
                    if 'scheduled_pose_loaded' in p.symbols:
                        until('scheduled_pose_loaded')
                        loaded = p.var('vsync_counter',2)
                        result['scheduled_pose_load_fields'] = (loaded-initial)&65535
                        start = p.cmd('READ_REGS')['cycle']
                    if continuous and 'scheduled_update_verified' in p.symbols:
                        verify_early('scheduled_update_verified',1,5)
                    until('scheduled_pose_ready')
                    end = p.cmd('READ_REGS')['cycle']
                    ready = p.var('vsync_counter',2)
                    assert p.read_region('SRAM',command_base,912) == old
                    address, expected, commands, pixels = scheduled_pose
                    assert p.read_region('SPIRAM',address,len(expected)) == expected
                    if continuous:
                        result['last_live_pose_request_relative_field'] = (ready-initial)&65535
                    until('scheduled_pose_published')
                    published = p.var('vsync_counter',2)
                    if continuous:
                        assert (published-initial)&65535 == 5, ('first publication',(published-initial)&65535)
                    new = p.read_region('SRAM',command_base,912)
                    assert b''.join(new[i:i+3] for i in range(0,len(new),6)) == commands
                    assert new[3::6] == old[3::6] and new[4::6] == old[4::6] and new[5::6] == old[5::6]
                    checked = {}
                    for row in range(152):
                        offset, flags = struct.unpack_from('<HB',new,row*6)
                        source = offset+((flags&128)<<9)
                        if source not in checked:
                            checked[source] = p.read_region('SPIRAM',source,32)
                        assert checked[source] == pixels[row*32:row*32+32], row
                    if continuous and second_pose is not None and 'second_update_verified' in p.symbols:
                        verify_early('second_update_verified',6,6)
                    until('handoff_fight_scan')
                    until('handoff_fight_end')
                    scanned = p.var('vsync_counter',2)
                    result.update(scheduled_pose_bytes_matched=len(expected),
                                  scheduled_pose_rows_matched=152,
                                  scheduled_pose_publish_fields=(published-initial)&65535,
                                  scheduled_pose_scan_fields=(scanned-initial)&65535)
                    if continuous:
                        assert result['last_live_pose_request_relative_field'] == 5, result
                        if second_pose is not None:
                            if 'second_update_verified' in p.symbols:
                                verify_early('second_update_verified',7,9)
                            until('second_pose_ready')
                            expected_payload = second_record if second_record is not None else (out/'PORASTER.UZE').read_bytes()[-1024:]
                            assert p.read_region('SPIRAM',120320,len(expected_payload)) == expected_payload
                            address, expected, commands, pixels = second_pose
                            assert p.read_region('SPIRAM',address,len(expected)) == expected
                            until('second_pose_published')
                            second_published = p.var('vsync_counter',2)
                            new = p.read_region('SRAM',command_base,912)
                            assert b''.join(new[i:i+3] for i in range(0,len(new),6)) == commands
                            for row in range(152):
                                offset, flags = struct.unpack_from('<HB',new,row*6)
                                source = offset+((flags&128)<<9)
                                assert p.read_region('SPIRAM',source,32) == pixels[row*32:row*32+32], row
                            assert new[3::6] == old[3::6] and new[4::6] == old[4::6] and new[5::6] == old[5::6]
                            until('handoff_fight_scan')
                            until('handoff_fight_end')
                            result.update(second_pose_publish_fields=(second_published-initial)&65535,
                                          second_pose_scan_fields=(p.var('vsync_counter',2)-initial)&65535,
                                          second_pose_rows_matched=152)
                        if idle_trace is not None:
                            from probe_128k_handoff_prep import pose_pixels

                            flash = (out/'mac-probe-flash.bin').read_bytes()
                            offsets = (p.symbols['idle_core_b0_offset'],p.symbols['idle_core_b1_offset'])
                            rows_checked = 0
                            crowd_profile=0
                            milestones=dict(late_pose=521,late_mac=566,crowd=476,count=450,fall=431,replacement=166)
                            if punching is not None:
                                def first(key,value):return next(r['tick'] for r in idle_trace if r[key]==value)
                                milestones.update(late_pose=first('pose',3)-1,late_mac=first('mac',46)-1,
                                    count=first('pose',4)-1,fall=first('mac',14)-1,replacement=first('pose',21)-1)
                                source=opponent_reference[1]
                                milestones['crowd']=next(r['tick'] for r in idle_trace if r['pose'] in (0,1,2,3,33,34,35) and
                                    (lambda a,b,t:a<b and t+a<80 and t+b>48)(*live_crowd[64+r['pose']*2:66+r['pose']*2],source[13]+source[14]+r['top']))-1
                                preparation={address:min(65,first('pose',{16384:1,20480:0,12416:17}[address]))
                                             for address,_ in attack_prepared if address!=114688}
                            for request in idle_trace:
                                if input_events:
                                    from fight_input_script import apply_event
                                    apply_event(p,input_events,request['tick'])
                                until('idle_pose_published')
                                field = (p.var('vsync_counter',2)-initial)&65535
                                assert not p.var('po_error') and field==request['tick'], (request,field)
                                core = p.symbols['core'] & 4095
                                if late_bout is not None and request['tick']==milestones['late_pose']:
                                    for address,data in ((12416,late_bout['pose_raw']),(24576,late_bout['metadata']),
                                                         (122880,late_bout['extra_cache'])):
                                        assert p.read_region('SPIRAM',address,len(data))==data,('Late pose records not ready',address)
                                    result['late_pose_records_ready_field']=field
                                if late_bout is not None and request['tick']==milestones['late_mac']:
                                    assert p.read_region('SPIRAM',124416,len(late_bout['mac_packet']))==late_bout['mac_packet'],'Late Mac descriptors not ready'
                                    result['late_mac_records_ready_field']=field
                                if crowd_cache is not None and request['tick']==milestones['crowd']:
                                    address,packet=crowd_cache
                                    assert p.read_region('SPIRAM',address,len(packet))==packet,'Crowd cache was not ready'
                                    assert p.read(p.symbols['po_storage']+538,2)==bytes((0,142)),'Crowd cache not activated'
                                    result['crowd_cache_ready_field']=field
                                    result['crowd_cache_bytes_matched']=len(packet)
                                    if defensive_mac is not None:
                                        address,packet=defensive_mac
                                        assert p.read_region('SPIRAM',address,len(packet))==packet,'Crowd cache overwrote defensive Mac data'
                                        result['defensive_mac_bytes_preserved_after_cache']=len(packet)
                                    if punching is not None:
                                        assert p.read_region('SPIRAM',112128,len(punching['prefix']))==punching['prefix'],'Shared crowd cache overwrote pose 8'
                                if punching is not None and (request['tick']==65 or request['mac'] in (1,2,3,4,12,13,23,24,25,26,27,28,85,86) and 'first_player_punch_field' not in result):
                                    assert p.read_region('SPIRAM',60000,len(punching['mac']))==punching['mac'],'Player punch descriptors not ready'
                                    if request['tick']==65:
                                        assert p.read_region('SPIRAM',65536,len(punching['reactions']))==punching['reactions'],'Reaction 8 tail not ready'
                                        result['punch_assets_checked_field']=field
                                    else:result['first_player_punch_field']=field
                                if punching is not None and request['pose']==8 and 'first_reaction8_field' not in result:
                                    assert p.read_region('SPIRAM',65536,len(punching['reactions']))==punching['reactions']
                                    result['first_reaction8_field']=field
                                if punching is not None and request['pose'] in (4,7,8,26):
                                    result.setdefault('first_resident_reaction_fields',{}).setdefault(str(request['pose']),field)
                                if count_pose is not None and request['tick']==milestones['count']:
                                    address,record=count_pose
                                    assert p.read_region('SPIRAM',address,len(record))==record,'Count pose was not ready'
                                    result['count_pose_ready_field']=field
                                    result['count_pose_bytes_matched']=len(record)
                                if fall_packet is not None and request['tick']==milestones['fall']:
                                    address,packet=fall_packet
                                    assert p.read_region('SPIRAM',address,len(packet))==packet,'Fall descriptors were not ready'
                                    result['fall_mac_ready_field']=field
                                    result['fall_mac_bytes_matched']=len(packet)
                                if retained_pose is not None and request['pose']==17 and request['tick']>200 and 'retained_punch_reused_field' not in result:
                                    address,expected_retained=retained_pose
                                    assert p.read_region('SPIRAM',address,len(expected_retained))==expected_retained,'Retained punch was overwritten'
                                    result['retained_punch_reused_field']=field
                                    result['retained_punch_bytes_matched']=len(expected_retained)
                                if request['tick']==milestones['replacement'] and replacement is not None:
                                    address,expected_replacement=replacement
                                    actual_replacement=p.read_region('SPIRAM',address,len(expected_replacement))
                                    differences=[i for i,(a,b) in enumerate(zip(actual_replacement,expected_replacement)) if a!=b]
                                    assert not differences,('replacement pose',len(differences),differences[:20],p.var('stream_left',2),p.var('po_error'))
                                    result['replacement_pose_bytes_ready_before_request']=len(expected_replacement)
                                if attack_prepared and (request['tick'] in (65,100) or punching is not None and request['tick'] in preparation.values()):
                                    for address,expected_attack in attack_prepared:
                                        if (address==114688)!=(request['tick']==100):
                                            continue
                                        if punching is not None and address!=114688 and request['tick']!=preparation[address]:continue
                                        actual_attack=p.read_region('SPIRAM',address,len(expected_attack))
                                        differences=[i for i,(a,b) in enumerate(zip(actual_attack,expected_attack)) if a!=b]
                                        assert not differences,('attack preparation',address,len(differences),differences[:20],p.var('stream_left',2),p.var('po_error'))
                                    if request['tick']==65:
                                        result['attack_pose_bytes_ready_before_request']=sum(len(data) for address,data in attack_prepared if address!=114688)
                                    elif request['tick']==100 and live_crowd is not None:
                                        result['native_crowd_bytes_ready']=len(next(data for address,data in attack_prepared if address==114688))
                                        assert p.read(p.symbols['po_storage']+545,1)==bytes((request['pose'],)), 'Crowd compositor was not called during gameplay'
                                if core_trace is not None:
                                    expected_core=core_trace[(request['tick']-1)*0x494:request['tick']*0x494]
                                    assert len(expected_core)==0x494
                                    actual_core=p.read(core,0x494)
                                    differences=[i for i,(a,b) in enumerate(zip(actual_core,expected_core)) if a!=b]
                                    assert not differences,('idle core',request,differences)
                                if request['pose'] is None:
                                    assert late_bout is not None and request.get('fight_over') and core_trace is not None
                                    assert actual_core[p.symbols['idle_core_phase_offset']]==4
                                    result['neutral_bout_complete']=True
                                    result['last_verified_update']=request['tick']
                                    continue
                                if hud_trace is not None:
                                    expected_hud=hud_trace[(request['tick']-1)*1280:request['tick']*1280]
                                    assert len(expected_hud)==1280
                                    actual_hud=p.read_region('SPIRAM',hud_reference[0],1280)
                                    assert actual_hud==expected_hud,('idle HUD',request)
                                # The source coordinates are unsigned NES bytes.
                                x = p.read(core+offsets[0],1)[0]-135
                                source = opponent_reference[1]
                                low, high = struct.unpack('bb',source[16:18])
                                x = max(low,min(high,x))
                                top = source[13]+source[14]+p.read(core+offsets[1],1)[0]-182
                                if live_crowd is not None:
                                    from probe_128k_live_crowd import expected
                                    expected_crowd,crowd_profile=expected(source,live_crowd,
                                        prepared[1][:7168],request['pose'],top,x,crowd_profile)
                                    front=int.from_bytes(p.read(p.symbols['po_storage']+536,2),'little')
                                    assert p.read_region('SPIRAM',front,2560)==expected_crowd,('live crowd',request)
                                height = source[12]
                                pixels = pose_pixels(source,request['pose'])
                                new = p.read_region('SRAM',command_base,912)
                                checked = {}
                                row_checks=[]
                                for row,line in enumerate((*range(81,232),80)):
                                    address,flags = struct.unpack_from('<HB',new,row*6)
                                    address+=(flags&128)<<9
                                    y = line-top
                                    expected = pixels[y*32:y*32+32] if 0<=y<height else bytes(32)
                                    overlay=False
                                    if late_bout is not None:
                                        phase,count,timer,hold=(actual_core[p.symbols[f'idle_core_{n}_offset']] for n in ('phase','count','timer','hold'))
                                        overlay=phase==2 and hold==44 and (count or timer<=18) and request['tick']&16 and 216<=line<224
                                        if overlay:expected=late_bout['metadata'][280+(line-216)*32:280+(line-215)*32]
                                    checked[address]=None
                                    row_checks.append((row,address,flags,y,expected,overlay))
                                addresses=list(checked)
                                checked.update(zip(addresses,p.read_regions('SPIRAM',[(at,32) for at in addresses])))
                                for row,address,flags,y,expected,overlay in row_checks:
                                    assert checked[address]==expected,(request,row)
                                    if overlay:assert flags&127==44,(request,row,'Count speech flags',flags)
                                    elif 0<=y<height:
                                        assert flags&127==pixels[height*32+y]+x,(request,row,flags&127,pixels[height*32+y]+x,x,top,p.read(p.symbols['po_storage']+536,16).hex())
                                if mac_reactions:
                                    assert request['mac'] in mac_reactions,('Unsupported Mac pose',request)
                                    if 'mac_x' in request:
                                        assert request['mac_x']==(-18 if request['mac']==5 else 18 if request['mac']==6 else 0) and request['mac_y']==0 and request['mac_color']==0,('Unsupported Mac transform',request)
                                    assert b''.join(new[i+3:i+6] for i in range(0,len(new),6))==mac_reactions[request['mac']],('Mac reaction',request)
                                else:
                                    assert new[3::6]==old[3::6] and new[4::6]==old[4::6] and new[5::6]==old[5::6]
                                rows_checked+=152
                                result['last_verified_update']=request['tick']
                                if punching is not None and request['tick']==40:
                                    p.cmd(f'SCREENSHOT {out/"punch-reaction.bmp"}')
                            result['idle_updates_checked']=len(idle_trace)
                            result['idle_publication_cadence']=dict(first_update=idle_trace[0]['tick'],
                                last_update=idle_trace[-1]['tick'],one_field_intervals=len(idle_trace),missed_fields=0)
                            rendered=len(idle_trace)-int(result.get('neutral_bout_complete',False))
                            result['idle_raster_rows_checked']=rows_checked
                            if mac_reactions:
                                result['idle_mac_frames_matched']=rendered
                            result['last_idle_update_field']=field
                            if core_trace is not None:
                                result['idle_core_states_matched']=len(idle_trace)
                                result['idle_core_bytes_per_state']=0x494
                            if hud_trace is not None:
                                result['idle_hud_frames_matched']=rendered
                            if live_crowd is not None:
                                from probe_128k_live_crowd import cases,expected
                                fields=[]
                                build_cycles=[]
                                service_calls=[]
                                for pose,top,x in cases(crowd_case_pose,cached=crowd_cache is not None,late=late_bout is not None,punching=punching is not None):
                                    start_field=p.var('vsync_counter',2)
                                    first,last=live_crowd[64+pose*2:66+pose*2]
                                    if first<last and top+first<80 and top+last>48:
                                        until('crowd_build_start')
                                        build_start=p.cmd('READ_REGS')['cycle']
                                        until('crowd_build_done')
                                        build_cycles.append((p.cmd('READ_REGS')['cycle']-build_start)&0xffffffff)
                                    else:
                                        build_cycles.append(0)
                                    until('crowd_case_ready')
                                    assert not p.var('po_error'),('crowd service',pose,top,x,p.var('po_error'))
                                    service_calls.append(p.var('po_age',2))
                                    fields.append((p.var('vsync_counter',2)-start_field)&65535)
                                    expected_crowd,crowd_profile=expected(opponent_reference[1],live_crowd,
                                        prepared[1][:7168],pose,top,x,crowd_profile)
                                    front=int.from_bytes(p.read(p.symbols['po_storage']+536,2),'little')
                                    actual=p.read_region('SPIRAM',front,2560)
                                    assert actual==expected_crowd,('crowd case',pose,top,x,
                                        [i for i,(a,b) in enumerate(zip(actual,expected_crowd)) if a!=b][:20])
                                    lookup=p.var('po_ring_palette')*256
                                    actual_palette=bytearray(p.read_region('SRAM',lookup+64,192)
                                        +p.read_region('SRAM',lookup-192,192)
                                        +p.read_region('SRAM',p.symbols['po_palette']+64,192))
                                    # Foreground uses body colors in the 6x6
                                    # shared cells; top scanout restores these
                                    # cells from the retained crowd shadow.
                                    shadow=p.read(p.symbols['po_storage']+552,36)
                                    for high in (4,5):
                                        for low in range(6):
                                            actual_palette[384+high*16+low-64]=shadow[high*6+low]
                                    profiles=512+struct.unpack_from('<H',opponent_reference[1],10)[0]*32+3840
                                    expected_palette=live_crowd[profiles+crowd_profile*896+320:profiles+crowd_profile*896+896]
                                    assert actual_palette==expected_palette,('crowd palette',pose,top,x)
                                result['live_crowd_updates_matched']=rendered
                                result['crowd_composition_cases_matched']=len(fields)
                                result['crowd_composition_fields']=fields
                                result['crowd_build_cycles']=build_cycles
                                if 'po_error=88' in (out/'Playable.c').read_text():
                                    result['crowd_service_calls']=service_calls
                                    result['crowd_service_field_overruns']=0
                                end,count=stack_guard
                                guard=p.read(end,count)
                                untouched=next((i for i,v in enumerate(guard) if v!=165),count)
                                result['untouched_stack_guard_bytes']=untouched
                                assert untouched>=16,('crowd stack margin',untouched)
                        if packed_tables is not None:
                            until('packed_table_done')
                            address, expected = packed_tables
                            assert not p.var('po_error')
                            assert p.read_region('SPIRAM',address,len(expected)) == expected
                            result['packed_fight_table_bytes_matched'] = len(expected)
                    else:
                        result.update(scheduled_pose_decode_fields=(ready-loaded)&65535,
                                      scheduled_pose_decode_cycles=(end-start)&0xffffffff)
                elif inflated_pose is not None:
                    # Let CUEX assemble a complete held field before blanking.
                    p.run(2)
                    p.cmd(f'SCREENSHOT {out/"fight-raster.bmp"}')
                    until('pose_inflate_begin')
                    start = p.cmd('READ_REGS')['cycle']
                    until('pose_inflate_end')
                    end = p.cmd('READ_REGS')['cycle']
                    address, expected = inflated_pose
                    assert p.read_region('SPIRAM', address, len(expected)) == expected
                    result['pose_inflate_cycles_without_raster'] = (end-start)&0xffffffff
                    result['pose_inflate_bytes_matched'] = len(expected)
                else:
                    p.run(2)
                    p.cmd(f'SCREENSHOT {out/"fight-raster.bmp"}')
            return result
        except Exception as error:
            partial=locals().get('result',{})
            failure=dict(passed=False,error=repr(error),last_verified_update=partial.get('last_verified_update'),
                         cartridge_sha256=hashlib.sha256(cartridge.read_bytes()).hexdigest(),
                         checks_before_failure={k:partial[k] for k in ('retained_punch_reused_field','retained_punch_bytes_matched','fall_mac_ready_field','fall_mac_bytes_matched','count_pose_ready_field','count_pose_bytes_matched') if k in partial})
            try:
                failure.update(po_error=p.var('po_error'),relative_field=(p.var('vsync_counter',2)-initial)&65535)
            except Exception:
                pass
            (out/'probe-failure.json').write_text(json.dumps(failure,indent=2)+'\n')
            raise
        finally:
            process.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--match', type=int, choices=range(14), default=11)
    parser.add_argument('--round', type=int, choices=(2, 3), default=2)
    parser.add_argument('--port', type=int, default=19019)
    parser.add_argument('--gap', type=int, default=8)
    parser.add_argument('--history-bits', type=int, choices=range(11, 15))
    parser.add_argument('--uncropped', action='store_true')
    args = parser.parse_args()
    out = args.out.resolve()
    emulator = ROOT.parents[1] / 'tools/CUzeboxEX/cuzebox'
    cartridge = (ROOT / 'default/PUNCHOUT.UZE').read_bytes()
    wire, frames, handoff, packed, window = payload_for(cartridge, args.assets, args.match, args.round, args.gap, args.history_bits, args.uncropped)
    main_source = TIMED_MAIN.replace('crop_mode=1;', 'crop_mode=0;') if args.uncropped else TIMED_MAIN
    link_and_pack(out, main_source, wire, transform=instrument, extra_flags=('-DPO_SHARED_SCENE_READ=1',))
    report = exercise(out, emulator, args.port, frames, handoff)
    report.update(match=args.match, round=args.round, packed_bytes=packed, history_bytes=window,
                  payload_bytes=len(wire), span_gap=None if args.uncropped else args.gap,
                  uncropped=args.uncropped,
                  cartridge_sha256=hashlib.sha256(cartridge).hexdigest(),
                  diagnostic_sha256=hashlib.sha256((out / 'PORASTER.UZE').read_bytes()).hexdigest())
    (out / 'timing.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
