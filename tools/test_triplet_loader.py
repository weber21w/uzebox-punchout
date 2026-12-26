"""Boot the one-file development cartridge without debug memory writes."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from PIL import Image
from pose_avr_test_cpu import load
from test_triplet_hardware import Client

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/triplet-loader'


class ControllerClient(Client):
    def write(self,*args,**kwargs):raise AssertionError('RAM injection is forbidden in this test')
    def cmd(self,line):
        assert not line.startswith(('WRITE_MEM','WRITE_REG','WRITE_SYMBOL','DWARF_WRITE')),line
        return super().cmd(line)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=19885)
    p.add_argument('--all-matches',action='store_true');p.add_argument('--slow',action='store_true')
    args=p.parse_args();name='slow' if args.slow else 'normal';out=OUT/name;out.mkdir(exist_ok=True)
    (out/'validation.json').unlink(missing_ok=True)
    sd=out/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(OUT/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');assert sorted(p.name for p in sd.iterdir())==['PUNCHOUT.UZE']
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset='+('1' if args.slow else '2')+'\n')
    _,symbols=load(OUT/'Playable.elf');build=json.loads((OUT/'build.json').read_text());results=[]
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(args.port),'--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(args.port,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def until(name,check_error=True):
                address=symbols[name]//2
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        pc=c.cmd('READ_REGS')['pc'];assert pc&32767==address,(name,pc,address);return
                    if check_error:
                        error=get('po_error')
                        if error:
                            print('SD failure',c.cmd('SD_STATUS'),c.cmd('SD_TRACE READ'),flush=True)
                            raise AssertionError(('runtime error',error,get('po_sd_reads',2)))
                    time.sleep(.02)
                raise TimeoutError((name,c.cmd('GET_STATE'),get('po_error'),get('po_sd_reads',2)))
            def spi(at,n):return b''.join(bytes(c.cmd(f'READ_MEM SPIRAM {at+i} {min(128,n-i)}')['values']) for i in range(0,n,128))
            def verify_load(match):
                assert get('po_driver_ready')==1 and get('po_opponent')==match and get('po_spi_banks')==2
                assert get('po_ticks',2)==1 and not get('po_error')
                image=(OUT/f'images/fight-{match:02}.bin').read_bytes()
                meta=json.loads((ROOT/f'build/128k-triplet-seeded/fight-{match:02}.json').read_text())
                excluded={'ring','crowd_front','crowd_back','scanline_commands_front','scanline_commands_back','pose_command_cache','crowd_cache'}
                checked=0
                for region in meta['regions']:
                    if region['name'] in excluded:continue
                    at,n=region['address'],region['bytes'];actual=spi(at,n)
                    assert actual==image[at:at+n],(match,region['name']);checked+=n
                results.append(dict(match=match,static_bytes_verified=checked,sd_reads=get('po_sd_reads',2),field=c.cmd('GET_STATE')['frame']))
                print('loaded',results[-1],dict(epoch=get('po_epoch'),last=get('po_driver_last_epoch'),ticks=get('po_ticks',2)),flush=True)
            c.cmd('SD_TRACE ENABLE')
            until('po_loader_started',False);assert not get('po_error') and get('po_spi_banks')==2
            until('po_loader_loaded');assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            verify_load(11)
            stages=[dict(name='loaded',cycle=c.cmd('READ_REGS')['cycle'],epoch=get('po_epoch'))]
            for marker in ('po_driver_core_done','po_driver_position_done','po_driver_hud_done','po_prepare_pose_ready','po_prepare_opponent_done','po_prepare_crowd_done','po_prepare_mac_done','po_prepare_published'):
                until(marker);stages.append(dict(name=marker,cycle=c.cmd('READ_REGS')['cycle'],epoch=get('po_epoch')))
            print('opening stages',json.dumps(stages),flush=True)
            until('po_loader_frame_done');print('first update',dict(epoch=get('po_epoch'),last=get('po_driver_last_epoch'),ticks=get('po_ticks',2),missed=get('po_missed',2)),flush=True)
            c.run(1);c.cmd(f'SCREENSHOT {out/"first-fight.png"}')
            assert Image.open(out/'first-fight.png').convert('RGB').getbbox() is not None
            c.run(1220)
            assert get('po_phase')==4 and get('po_ticks',2)==1196,(get('po_phase'),get('po_ticks',2),get('po_error'))
            if get('po_missed',2):
                count=get('po_driver_stall_count');data=spi(122734,count*6)
                print('stalls',[dict(tick=int.from_bytes(data[i:i+2],'little'),pose=data[i+2],top=int.from_bytes(data[i+3:i+5],'little',signed=True),x=int.from_bytes(data[i+5:i+6],'little',signed=True)) for i in range(0,len(data),6)],flush=True)
            assert not get('po_error') and get('po_missed',2)==0,(get('po_error'),get('po_missed',2))
            bout=dict(updates=get('po_ticks',2),missed_fields=get('po_missed',2),max_gap=get('po_driver_max_gap'),phase=get('po_phase'))
            c.cmd(f'SCREENSHOT {out/"bout-end.png"}');print('bout',bout,flush=True)
            if args.all_matches:
                for n in range(14):
                    match=(12+n)%14;c.cmd('SET_INPUT 0 4 8');until('po_loader_loaded');verify_load(match)
                    until('po_loader_frame_done')
                    c.cmd('SET_INPUT 0 1 8');c.run(5)
                    assert get('po_action') in (5,6),('physical punch',match,get('po_action'),get('po_error'))
                    c.cmd('CLEAR_INPUT 0');c.run(4)
                    assert not get('po_error'),(match,get('po_error'))
            start=symbols['__heap_start']&4095;guard=c.read(start,4096-start)
            untouched=next((i for i,v in enumerate(guard) if v!=165),len(guard));assert untouched>=32,untouched
            state=c.cmd('GET_STATE');sd_status=c.cmd('SD_STATUS')
            assert sd_status['model']['preset']==(1 if args.slow else 2)
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    assert sorted(p.name for p in sd.iterdir())==['PUNCHOUT.UZE']
    report=dict(passed=True,development_only=True,complete_game=False,capacity=131072,ram_injection=False,
        single_uze_in_sd_root=True,packrom_dependency=True,loads=results,bout=bout,physical_punches=args.all_matches,
        stack_guard_at_least=untouched,state=state,sd_status=sd_status,slow=args.slow,
        field_469_handoff_verified=False,campaign_verified=False,
        cartridge_sha256=build['cartridge_sha256'],elf_sha256=build['elf_sha256'],
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('sd_status','loads')},indent=2))


if __name__=='__main__':main()
