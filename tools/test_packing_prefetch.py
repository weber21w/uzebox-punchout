"""Prepared-pose reuse, idle prefetch and scanned-page eviction protection."""
import hashlib
import json
import struct
from pathlib import Path
import test_packing_benchmark as b
from build_crowd_assets import descriptors

p=b.p;R=b.R;O=b.O
CACHE=96256;PREPARED=90112;MAP=120832;TAGS=121344


def opponent_commands():
    raw=p.read(p.symbols['po_commands'],912)
    return b''.join(raw[i:i+3] for i in range(0,912,6))


def mac_commands():
    raw=p.read(p.symbols['po_commands'],912)
    return b''.join(raw[i+3:i+6] for i in range(0,912,6))


def protected_snapshot(pending=False):
    pins=p.read(p.symbols['pb_build_pins' if pending else 'pb_active_pins'],12)
    regions=[]
    for i in range(96):
        if pins[i>>3]&(1<<(i&7)):regions.append((CACHE+i*256,256))
    slot=p.var('pb_ready_slot' if pending else 'pb_active_slot')
    if slot<4:regions.extend((PREPARED+slot*1536+i,256) for i in range(0,1536,256))
    return hashlib.sha256(b''.join(b.read_spi_regions(regions))).hexdigest()


def expected_rows(pf,pose):
    off,n=struct.unpack_from('<HH',pf,320+pose*4)
    base=struct.unpack_from('<I',pf,32)[0]-32768
    rows=descriptors(pf[base+off:base+off+n],pf[12])
    expected=b''.join(pf[(lo+256*hi+((flags>>7)<<16))-32768:
                         (lo+256*hi+((flags>>7)<<16))-32768+32] for lo,hi,flags in rows)
    return rows,expected


def check_pixels(pf,pose):
    rows,expected=expected_rows(pf,pose)
    commands=opponent_commands()
    cache=b.read_spi(CACHE,24576);prepared=b.read_spi(PREPARED,6144)
    actual=bytearray()
    for y in range(pf[12]):
        lo,hi,flags=commands[y*3:y*3+3]
        at=lo+256*hi+((flags>>7)<<16)
        if CACHE<=at<CACHE+24576:actual+=cache[at-CACHE:at-CACHE+32]
        else:
            assert PREPARED<=at<PREPARED+6144,(pose,y,at)
            actual+=prepared[at-PREPARED:at-PREPARED+32]
        assert flags&127==rows[y][2]&127
    assert actual==expected,('pixels',pose)


def call(pose,mode):
    return b.measure(pose,mode,0,False)


def prepare(pf,pose,mac,stress=False):
    active=opponent_commands();pixels=protected_snapshot()
    begin_vsync=p.var('vsync_counter',2)
    p.cmd('WATCH CLEAR ALL')
    p.cmd(f'WATCH SET 0 SRAM W {p.symbols["po_commands"]} {p.symbols["po_commands"]+911}')
    start=call(pose,4);hit=p.var('pb_pose_hit')
    slices=[]
    while not p.var('pb_ready'):
        assert len(slices)<256
        slices.append(call(pose,5))
        assert opponent_commands()==active and mac_commands()==mac
        if len(slices)%8==0:assert protected_snapshot()==pixels
        # One service opportunity per field, with scratch invalidated normally.
        p.run(1)
    assert opponent_commands()==active and protected_snapshot()==pixels
    if stress:
        pending=protected_snapshot(True)
        b.put('pb_generation',65534,2)
        blocks=p.var('pb_blocks',2)
        for index in range(0,blocks,8):
            b.put('pb_pressure_page',index,2);b.put('pb_pressure_count',min(8,blocks-index));call(pose,7)
            assert opponent_commands()==active and protected_snapshot()==pixels
            assert protected_snapshot(True)==pending
    watch=p.cmd('WATCH HIT CLEAR')
    assert not watch.get('hit'),watch
    p.cmd('WATCH CLEAR ALL')
    total_prefetch=(p.var('vsync_counter',2)-begin_vsync)&65535
    commit=call(pose,6)
    assert not p.var('pb_ready') and p.var('pb_ready_slot')==255
    assert mac_commands()==mac
    check_pixels(pf,pose)
    result=dict(pose=pose,prepared_hit=bool(hit),service_calls=len(slices),
                preparation_fields=start['fields']+sum(s['fields'] for s in slices),
                idle_service_opportunities=len(slices),total_prefetch_vsync_fields=total_prefetch,
                max_service_fields=max((s['fields'] for s in slices),default=0),
                misses=start['misses']+sum(s['misses'] for s in slices),
                commit_cycles=commit['cycles'],commit_fields=commit['fields'],
                field_counter='vsync_counter',
                active_commands_untouched=True,active_pixels_untouched=True,pending_pressure_tested=stress)
    print(result,flush=True)
    return result


def verify(match):
    layout=json.loads((R/f'default/128k-prefetch-prototype/{match:02}.json').read_text())
    pf=(R/f'default/crowd-playable/PF{match:02}.DAT').read_bytes()
    image=(R/f'default/128k-prefetch-prototype/F{match:02}.bin').read_bytes()
    assert layout['regions']['crowd_profiles']['offset']+layout['regions']['crowd_profiles']['bytes']<=PREPARED
    b.write('SPIRAM',0,image)
    b.write('SPIRAM',PREPARED,bytes(6144))
    b.write('SPIRAM',MAP,bytes([255])*512)
    b.write('SPIRAM',TAGS,bytes([255])*192)
    for name,value,size in [('pb_virtual',layout['regions']['virtual_fight']['offset'],4),
                            ('pb_cache',CACHE,4),('pb_map',MAP,4),('pb_tag_base',TAGS,4),
                            ('pb_prepared',PREPARED,4),('pb_descriptor',struct.unpack_from('<I',pf,32)[0]-32768,4),
                            ('pb_slots',96,1),('pb_blocks',(struct.unpack_from('<I',pf,40)[0]-32768+255)//256,2),
                            ('pb_height',pf[12],1)]:b.put(name,value,size)
    b.write('SRAM',p.symbols['po_commands'],bytes((0,0,0,90,165,51))*152)
    mac=mac_commands()
    cases=[prepare(pf,pose,mac) for pose in (0,1,2,3,0,1)]
    assert cases[4]['prepared_hit'] and cases[5]['prepared_hit']
    commands=opponent_commands();pixels=protected_snapshot();pressure=[]
    # Touch every virtual page. Any unpinned page is eligible for eviction,
    # including pages backing older, non-active prepared records.
    b.put('pb_generation',65534,2)
    blocks=p.var('pb_blocks',2)
    for index in range(0,blocks,8):
        b.put('pb_pressure_page',index,2)
        b.put('pb_pressure_count',min(8,blocks-index))
        pressure.append(call(1,7))
        assert opponent_commands()==commands and protected_snapshot()==pixels
    check_pixels(pf,1)
    generation=p.var('pb_generation',2)
    stale=prepare(pf,0,mac,stress=True)
    assert not stale['prepared_hit'] and stale['misses']>0
    cases.append(stale)
    assert p.var('pb_generation_wraps')>=2
    active=opponent_commands();pixels=protected_snapshot()
    b.put('pb_mode',6);b.put('pb_request',2);b.until('pb_begin');b.until('pb_end')
    assert p.var('pb_fault')==14 and opponent_commands()==active and protected_snapshot()==pixels
    p.cmd('STEP_INTO')
    report=dict(passed=True,match=match,cases=cases,pressure_pages=blocks,pressure_batch_size=8,
                generation_after_pressure=generation,stale_record_rebuilt=True,
                generation_wraps=p.var('pb_generation_wraps'),pending_pixels_protected_under_pressure=True,
                duplicate_commit_rejected=True,
                eviction_preserves_active_pixels=True,all_commits_exact=True,
                diagnostic_only=True,active_fight_scanout_tested=False)
    (O/f'{match:02}-prefetch-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    import sys
    results=[]
    try:
        for match in map(int,sys.argv[1:] or [11]):
            p.cmd('PAUSE');p.cmd('BREAK CLEAR ALL');p.cmd('RASTER_BREAK CLEAR');p.cmd('WATCH CLEAR ALL')
            p.cmd('EMU_SET frame_limiter 0');p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.run(180)
            assert p.var('pb_done')==1
            results.append(verify(match))
        report=dict(passed=True,matches=results,
                    elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest())
        heap=p.symbols['__heap_start'];gap=p.read(heap,0x1100-heap)
        report['minimum_diagnostic_stack_gap']=next((i for i,v in enumerate(gap) if v!=165),len(gap))
        assert report['minimum_diagnostic_stack_gap']>=80
        report['playable_sha256']=hashlib.sha256((R/'default/PUNCHOUT.UZE').read_bytes()).hexdigest()
        (O/'prefetch-validation.json').write_text(json.dumps(report,indent=2)+'\n')
        print('PASS',flush=True)
    finally:
        p.cmd('WATCH CLEAR ALL');p.cmd('PAUSE');p.cmd('EMU_SET frame_limiter 1')
