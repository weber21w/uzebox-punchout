"""Check complete published training buffers on the private AVR emulator."""
import hashlib,json,struct,time
from pathlib import Path
import playable_probe as p
from capture_training_layers import capture,scroll_pixels
from build_training_runtime_assets import TOP,HEIGHT,SPLIT

R=Path(__file__).resolve().parents[1];O=p.O


def spi(address,count):
    result=bytearray()
    requests=[f'READ_MEM SPIRAM {address+i} {min(256,count-i)}' for i in range(0,count,256)]
    for start in range(0,len(requests),8):
        batch=requests[start:start+8]
        p.wire.write(('\n'.join(batch)+'\n').encode());p.wire.flush()
        for _ in batch:
            response=json.loads(p.wire.readline());assert response['ok']
            result+=bytes(response['values'])
    return bytes(result)


def until_watch():
    p.cmd('WATCH HIT CLEAR');p.cmd('RUN_FRAMES 100')
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        if p.cmd('GET_STATE')['paused']:
            hit=p.cmd('WATCH HIT CLEAR');p.cmd('PAUSE');return hit
        time.sleep(.01)
    raise RuntimeError('Training buffer publication timed out')


def job_states(raw):
    at=struct.unpack_from('<H',raw,256)[0];jobs=[]
    destination=0x8000+p.symbols['core']+512-p.symbols['po_palette']
    while True:
        tick=struct.unpack_from('<H',raw,at)[0];at+=2
        while True:
            dst=struct.unpack_from('<H',raw,at)[0];at+=2
            if dst==65533:return jobs
            if dst==65535:break
            if dst==65531:continue
            n,src=struct.unpack_from('<BH',raw,at);at+=3
            if dst==destination:jobs.append((tick,raw[src:src+n]))


results=[]
try:
    for resource,match in ((22,2),(23,6)):
        p.cmd('PAUSE');p.cmd('WATCH CLEAR ALL');p.cmd('BREAK CLEAR ALL')
        p.cmd('RASTER_BREAK CLEAR');p.cmd('EMU_SET frame_limiter 0')
        p.cmd(f'LOAD_ROM WAIT {O/"PUNCHOUT.UZE"}');p.run(1200)
        assert p.var('po_scene')==14 and not p.var('po_error')
        protected=p.read(p.symbols['core'],512)
        raw=(O/f'SC{resource-14}.DAT').read_bytes();jobs=job_states(raw)
        bg,frames=capture(match);characters={t:(rgb,mask) for t,rgb,mask in frames}
        p.cmd(f'WRITE_MEM SRAM {p.symbols["po_opponent"]&4095} {match}')
        p.cmd(f'WRITE_MEM SRAM {p.symbols["po_next"]&4095} {resource}')
        watched=p.symbols['po_scene_offset']+1
        p.cmd(f'WATCH SET 0 SRAM W {watched} {watched}')
        p.cmd('SET_INPUT 0 8 24')
        samples=[];first_reads=None;previous_field=None;published=0;all_fields=[]
        wanted={6,12,18,24,60,120,240,474,0}
        for stop in range(90):
            until_watch()
            if p.var('po_scene_bank')!=1:continue
            published+=1
            assert p.var('po_scene')==resource and not p.var('po_error')
            state=p.read(p.symbols['core']+512,32);assert state[18]==HEIGHT
            front=p.var('po_scene_offset',2);lookup=struct.unpack_from('<H',state,10)[0]
            current_sprite=struct.unpack_from('<H',state,8)[0]
            tick,initial=jobs[published%len(jobs)]
            assert struct.unpack_from('<H',initial,8)[0]+(HEIGHT-SPLIT)*4==current_sprite
            assert struct.unpack_from('<H',initial,10)[0]==lookup and initial[12:14]==state[12:14]
            assert struct.unpack_from('<H',initial,16)[0]==front
            field=p.var('vsync_counter',2)
            elapsed=None if previous_field is None else (field-previous_field)&65535
            if elapsed is not None:all_fields.append(elapsed)
            previous_field=field
            p.cmd('SET_INPUT 0 0 1')
            if tick not in wanted:continue
            codes=spi(65536+front,HEIGHT*80);palette=p.read(p.symbols['po_palette'],768)
            actual=bytes(palette[c*256+v] for v in codes for c in range(3))
            rgb,mask=characters[(tick if tick<484 else 0)//4*4]
            phase=(tick//6%80) if tick<484 else 0
            expected=bytearray()
            for y in range(TOP,TOP+HEIGHT):
                row=bg[y*240:(y+1)*240];shift=scroll_pixels(y,phase)
                row=bytearray(row[-shift:]+row[:-shift] if shift else row)
                for x in range(240):
                    if mask[y*240+x]:row[x]=rgb[y*240+x]
                expected+=row
            assert actual==expected,('published pixels',resource,tick,
                next((i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b),None))
            reads=p.var('po_sd_reads',2)
            if first_reads is None:first_reads=reads
            assert reads==first_reads
            samples.append(dict(tick=tick,front=front,
                fields_since_last_publish=elapsed))
            print('PASS published training',resource,samples[-1],flush=True)
            p.cmd('SET_INPUT 0 0 1')
            if tick==0:break
        assert len(samples)==len(wanted)
        assert p.read(p.symbols['core'],512)==protected,'Training changed preserved gameplay/RNG memory'
        p.cmd('WATCH CLEAR ALL');p.cmd('SCANLINE_PROFILE ENABLE');p.cmd('SCANLINE_PROFILE CLEAR');p.run(60)
        rows=[]
        first=(264-HEIGHT)//2-1
        for y in range(first,first+HEIGHT,16):rows+=p.cmd(f'SCANLINE_PROFILE ROWS {y} {min(16,first+HEIGHT-y)}')['rows']
        assert all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),rows
        assert p.var('render_lines_count')==HEIGHT
        p.cmd(f'SCREENSHOT {O/f"training-{resource}-runtime.png"}')
        p.cmd('SET_INPUT 0 8 32');p.run(32);p.cmd('SET_INPUT 0 0 2');p.run(200)
        assert p.var('po_scene')==(42 if resource==22 else 46) and not p.var('po_error')
        assert p.var('render_lines_count')==232,'Matchup did not restore the full display height'
        results.append(dict(resource=resource,samples=samples,sd_reads_during_playback=0,
            line_cycles=1820,display_height=HEIGHT,next_matchup_verified=True,
            completed_loop_verified=True,all_publish_field_intervals=all_fields))
    report=dict(passed=True,scenes=results,original_pixels_exact=True,
        gameplay_and_rng_memory_preserved=True,
        elf_sha256=hashlib.sha256((O/'Playable.elf').read_bytes()).hexdigest(),
        cartridge_sha256=hashlib.sha256((O/'PUNCHOUT.UZE').read_bytes()).hexdigest())
    (O/'training-runtime-emulator-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS runtime training emulator',flush=True)
finally:
    p.cmd('PAUSE');p.cmd('WATCH CLEAR ALL');p.cmd('SCANLINE_PROFILE DISABLE');p.cmd('EMU_SET frame_limiter 1')
