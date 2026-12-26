"""Read-only CUEX check of the self-loaded movie/resident fight bridge."""
import argparse,hashlib,json,shutil,struct,subprocess,time
from pathlib import Path
from PIL import Image,ImageChops
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient
from probe_128k_round_buffers import ROOT,resource,original_frames
from test_triplet_hardware import Client
from triplet_hardware_fixture import fixture


def native_reference(out):
    source=ROOT/'build/triplet-hardware/native';target=out/'native';target.mkdir(exist_ok=True)
    sd=target/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(target/'hardware-coderom.bin')
    shutil.copyfile(source/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE')
    cfg=target/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\n')
    _,symbols=load(source/'Playable.elf')
    port=19915 if out.name=='slow' else 19914
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(port),'--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=target,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=Client(port,process)
        try:
            c.run(300);image,spans,_=fixture(symbols,'native',11,34,63,0,0);image=bytearray(image)
            ring_base=next(data for at,data in spans if at==(symbols['po_ring_base']&65535))
            at=65536+int.from_bytes(ring_base,'little')
            image[at:at+1280]=(ROOT/'build/128k-current/sandman-bout-reference/ring.bin').read_bytes()[:1280]
            c.write('SRAM',symbols['render_lines_count']&4095,b'\0');c.run(2);c.write('SPIRAM',0,image)
            for at,data in spans:c.write('SRAM',at,data)
            c.write('SRAM',symbols['first_render_line']&4095,b'\x1f')
            c.write('SRAM',symbols['render_lines_count']&4095,b'\xc0');c.run(4)
            c.cmd('SCREENSHOT_SETTINGS PRESET RAW');c.cmd(f'SCREENSHOT {target/"reference.png"}')
        finally:c.close();process.terminate()
    return target/'reference.png'


def main():
    test_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,default=ROOT/'build/triplet-movie-fight')
    p.add_argument('--slow',action='store_true');p.add_argument('--whole-bout',action='store_true');args=p.parse_args();base=args.base.resolve()
    out=base/('slow' if args.slow else 'normal');out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
    (out/'validation.json').unlink(missing_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(base/'PORASTER.UZE',sd/'PORASTER.UZE')
    assert sorted(v.name for v in sd.iterdir())==['PORASTER.UZE']
    _,symbols=load(base/'Playable.elf');build=json.loads((base/'build.json').read_text())
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset='+('1' if args.slow else '2')+'\n')
    port=19913 if args.slow else 19912
    cart=(ROOT/'default/PUNCHOUT.UZE').read_bytes();bundle=resource(cart,64)
    frames,handoff=original_frames(bundle[struct.unpack_from('<H',bundle,288)[0]*512:])
    reference=native_reference(out)
    observations=[]
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(port),'--config',str(cfg),str(sd/'PORASTER.UZE')],cwd=out,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(port,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def until(name):
                address=symbols[name]//2
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        assert c.cmd('READ_REGS')['pc']&32767==address,(name,c.cmd('READ_REGS'));return
                    assert not get('tmi_error'),(name,get('tmi_error'),get('po_error'),get('tmi_age',2))
                    time.sleep(.01)
                raise TimeoutError((name,get('tmi_age',2),c.cmd('GET_STATE')))
            def state():return dict(age=get('tmi_age',2),counter=get('vsync_counter',2),epoch=get('po_epoch'),
                phase=get('sync_phase'),pulse=get('sync_pulse'),ticks=get('po_ticks',2),cycle=c.cmd('READ_REGS')['cycle'])
            until('bridge_loaded');assert get('po_spi_banks')==2 and c.cmd('MEM_SIZE SPIRAM')['size']==131072
            print('loaded',state(),flush=True)
            commits=[]
            for due,_,_ in frames[1:]:
                until('bridge_commit');commits.append(get('tmi_age',2))
                assert commits[-1]==due,('late commit',commits[-1],due)
            until('bridge_handoff_begin');observations.append(dict(marker='handoff',**state()));print('handoff',observations[-1],flush=True)
            until('bridge_core_ready');observations.append(dict(marker='core',**state()))
            actual=b''.join(c.read(symbols['core']+j,min(128,1172-j)) for j in range(0,1172,128))
            expected=(ROOT/'build/128k-current/sandman-bout-reference/post-update.bin').read_bytes()
            differences=[(i,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b]
            print('core',observations[-1],'differences',differences[:30],flush=True)
            until('bridge_fight_ready');observations.append(dict(marker='fight',**state()))
            print('fight',observations[-1],flush=True)
            until('bridge_fight_scan');observations.append(dict(marker='scan',**state()))
            start=get('tm_start',2)
            assert (get('vsync_counter',2)-start)&65535==handoff,('fight raster starts late',observations[-1])
            until('bridge_update_done');observations.append(dict(marker='update',**state()))
            assert (observations[-1]['epoch']-observations[-2]['epoch'])&255==1,'first update repeats or skips a raster'
            # CUEX publishes the completed scanout at its next frame boundary.
            until('bridge_update_done');observations.append(dict(marker='second_update',**state()))
            assert (observations[-1]['epoch']-observations[-2]['epoch'])&255==1,'second update repeats or skips a raster'
            c.cmd('SCREENSHOT_SETTINGS PRESET RAW');c.cmd(f'SCREENSHOT {out/"first-fight.png"}')
            native=Image.open(reference).convert('RGB');actual_frame=Image.open(out/'first-fight.png').convert('RGB')
            assert native.size==actual_frame.size,(native.size,actual_frame.size)
            delta=ImageChops.difference(native,actual_frame);box=delta.getbbox()
            if box:delta.save(out/'difference.png')
            report=dict(passed=False,diagnostic_only=True,compiled_entry_fixture=True,complete_game=False,
                capacity=131072,ram_injection=False,slow=args.slow,commits=commits,observations=observations,
                expected_handoff=handoff,live_field=get('bridge_live_field',2),core_differences=differences,
                screenshot_difference=box,missed=get('po_missed',2),single_padded_uze=True,runtime_sidecars_required=False,
                cartridge_sha256=build['cartridge_sha256'],elf_sha256=build['elf_sha256'])
            (out/'observation.json').write_text(json.dumps(report,indent=2)+'\n')
            assert not differences,('initial core differs',differences[:20])
            assert report['live_field']==handoff,(report['live_field'],handoff)
            assert not box,('first fight frame differs',box)
            assert not get('tmi_late') and not get('po_missed',2)
            if args.whole_bout:
                trace=json.loads((ROOT/'build/128k-current/sandman-bout-reference/pose-trace.json').read_text())
                pacing=[];previous=get('vsync_counter',2);previous_epoch=get('po_epoch')
                for row in trace[2:]:
                    until('bridge_update_done');tick=get('po_ticks',2);field=get('vsync_counter',2)
                    pose=get('po_pose');mac=get('po_mac');x=int.from_bytes(c.read(symbols['po_x']),'little',signed=True)
                    y=int.from_bytes(c.read(symbols['po_y'],2),'little',signed=True)
                    if row.get('fight_over'):assert tick==row['tick'] and get('po_phase')==4,('fight end',row,tick,get('po_phase'))
                    else:assert (tick,pose,mac,x,y)==(row['tick'],row['pose'],row['mac'],row['x'],row['top']),('fight state',row,tick,pose,mac,x,y)
                    epoch=get('po_epoch')
                    pacing.append(dict(tick=tick,field=(field-start)&65535,counter_delta=(field-previous)&65535,
                        raster_delta=(epoch-previous_epoch)&255));previous=field;previous_epoch=epoch
                    if tick%200==0:print('Bout update',tick,'missed',get('po_missed',2),flush=True)
                assert get('po_phase')==4 and not get('po_missed',2)
                # Vsync counters increment inside the blank interval. Use
                # completed rasters to distinguish counter-boundary jitter
                # from an actual repeated or skipped fight presentation.
                assert all(v['raster_delta']==1 for v in pacing),('bout pacing',[v for v in pacing if v['raster_delta']!=1])
                report['whole_bout']=dict(updates=get('po_ticks',2),missed_fields=get('po_missed',2),pacing=pacing,
                    native_pose_trace_exact=True,phase=get('po_phase'))
            at=symbols['__heap_start']&65535;guard=bytearray()
            # The final AVR SRAM page wraps into physical SRAM offsets
            # 0..255. The API clips reads at 4096, so split at that edge.
            while at<4352:
                n=min(128,4352-at,4096-(at&4095));part=c.read(at,n)
                assert len(part)==n,('short SRAM read',at,n,len(part))
                guard+=part;at+=n
            untouched=next((i for i,v in enumerate(guard) if v!=165),len(guard))
            assert untouched>=32,('stack guard',untouched)
            report['stack_guard_at_least']=untouched
            report['prepared_core_field']=get('bridge_prepared_field',2)
            report['passed']=True
        finally:c.close();process.terminate()
    assert hashlib.sha256((base/'PORASTER.UZE').read_bytes()).hexdigest()==build['cartridge_sha256']
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    assert sorted(v.name for v in sd.iterdir())==['PORASTER.UZE']
    report['source_sha256']=test_sha
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
