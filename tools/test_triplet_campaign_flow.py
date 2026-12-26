"""Exercise all campaign resources using outcome checkpoints, never SPI injection.

Each fight loads and publishes through the real campaign. A win outcome is
then injected at an update boundary; result minimum ages are advanced. This
tests campaign routing, training, credits and reloads, not bout-winning skill.
"""
import argparse,hashlib,json,re,shutil,struct,subprocess,time
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load
from probe_128k_round_buffers import resource
from test_triplet_hardware import Client

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,default=ROOT/'build/triplet-campaign-lifetimes')
    p.add_argument('--slow',action='store_true');args=p.parse_args();base=args.base.resolve()
    out=base/('flow-slow' if args.slow else 'flow-normal');out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
    (out/'validation.json').unlink(missing_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(base/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');assert sorted(v.name for v in sd.iterdir())==['PUNCHOUT.UZE']
    cart=(base/'PUNCHOUT.UZE').read_bytes();_,symbols=load(base/'Playable.elf')
    layout=out/'core-layout.s'
    source='#include <stddef.h>\n#include "PunchOutCore.h"\nvoid layout(void){__asm__(".set flow_offset,%c0"::"n"(offsetof(PunchOutCore,round_flow)));}\n'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-Os','-DPO_DIAGNOSTICS=0','-DPO_SPI_FIGHT_VM=1','-DPO_PACKED_BYTES=816',
        '-I'+str(ROOT/'default/training-runtime'),'-I'+str(ROOT/'kernel'),'-I'+str(base),'-DVIDEO_MODE=0',
        '-DVIDEO_MODE_PATH=PlayableMode','-DF_CPU=28636360UL','-S','-x','c','-o',str(layout),'-'],input=source,text=True,check=True)
    flow_offset=int(re.search(r'\.set flow_offset,(\d+)',layout.read_text())[1])
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset='+('1' if args.slow else '2')+'\n')
    port=20027 if args.slow else 20026;observations=[];training=[];ending=[];results=[];fights=[]
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(port),'--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=Client(port,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def put(name,value,n=1):c.write('SRAM',symbols[name]&4095,value.to_bytes(n,'little'))
            def until(name,check=True):
                address=symbols[name]//2
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        assert c.cmd('READ_REGS')['pc']&32767==address,(name,c.cmd('READ_REGS'));return
                    if check:assert not get('po_error'),(name,get('po_error'),get('po_scene'),get('po_opponent'))
                    time.sleep(.01)
                raise TimeoutError((name,get('po_error'),get('po_scene'),get('po_opponent')))
            def observe(name):
                row=dict(name=name,scene=get('po_scene'),match=get('po_opponent'),wins=get('po_wins'),
                    kos=get('po_kos'),ticks=get('po_ticks',2),field=get('vsync_counter',2))
                observations.append(row);print(row,flush=True)
            def advance(marker='po_ui_scene_loaded'):
                c.cmd('CLEAR_INPUT 0');c.run(4);c.cmd('SET_INPUT 0 8 8');until(marker);c.cmd('CLEAR_INPUT 0')
            def start_match(match):
                for _ in range(12):
                    scene=get('po_scene');assert get('po_opponent')==match or scene in (19,20,21,22,23,24,25)
                    if scene==39+match:
                        advance('po_movie_started');assert get('po_scene')==82+match
                        until('po_movie_fight_ready');assert not get('po_scene') and get('po_opponent')==match
                        until('po_crowd_frame_done');assert get('po_ticks',2)>=1
                        fights.append(match);observe('fight');return
                    if scene in (22,23):
                        c.run(490);assert get('po_scene')==scene and not get('po_error')
                        assert get('po_scene_bank')==1 and get('render_lines_count')==160
                        c.cmd(f'SCREENSHOT {out/("training-"+str(scene)+".png")}');training.append(scene);observe('training')
                    advance();observe('scene')
                raise AssertionError(('Next match not reached',match,get('po_scene')))
            until('po_ui_started',False);assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            until('po_ui_scene_loaded');assert get('po_scene')==81;advance();assert get('po_scene')==14
            advance();assert get('po_scene')==113
            for match in range(14):
                start_match(match);assert get('po_wins')==match
                until('po_round_update_complete')
                # Cover TKO, decision and KO result cards through real handlers.
                result_code=8 if match%3==1 else 5;count=10 if match%3==2 else 0
                c.write('SRAM',(symbols['core']+flow_offset)&4095,bytes((4,result_code,1,1,count,0,0,1)))
                until('po_ui_scene_loaded');expected=16 if result_code==8 else 17 if count==10 else 15
                assert get('po_scene')==expected and get('po_wins')==match+1
                results.append(expected);observe('result')
                put('po_age',60000,2);advance();observe('after_result')
            assert fights==list(range(14)) and training==[22,23]
            assert get('po_scene')==27
            for scene in range(27,39):
                assert get('po_scene')==scene;ending.append(scene);observe('ending')
                if scene<38:until('po_ui_scene_loaded')
            # Let the concluding text finish before testing its title return.
            raw=resource(cart,38);at=struct.unpack_from('<H',raw,256)[0];due=struct.unpack_from('<H',raw,at)[0];at+=2
            while True:
                target=struct.unpack_from('<H',raw,at)[0];at+=2
                if target==65532:break
                if target==65535:due=struct.unpack_from('<H',raw,at)[0];at+=2;continue
                assert target<65531;at+=3
            c.run(due+32);assert not get('po_anim',3) and get('po_wins')==14
            c.cmd(f'SCREENSHOT {out/"ending.png"}');advance();assert get('po_scene')==14;observe('title_return')
            at=symbols['__heap_start']&65535;guard=bytearray()
            while at<4352:
                n=min(128,4352-at,4096-(at&4095));part=c.read(at,n);assert len(part)==n;guard+=part;at+=n
            untouched=next((i for i,v in enumerate(guard) if v!=165),len(guard));assert untouched>=32,untouched
            report=dict(passed=True,capacity=131072,slow=args.slow,outcome_checkpoints_injected=True,result_ages_advanced=True,
                spi_ram_injection=False,complete_game=False,all_campaign_routes=True,fights=fights,training=training,
                ending=ending,result_types=sorted(set(results)),title_return=True,stack_guard_at_least=untouched,observations=observations,
                cartridge_sha256=hashlib.sha256(cart).hexdigest(),elf_sha256=hashlib.sha256((base/'Playable.elf').read_bytes()).hexdigest(),
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    assert hashlib.sha256((base/'PUNCHOUT.UZE').read_bytes()).hexdigest()==report['cartridge_sha256']
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print('Passed complete campaign routing',flush=True)


if __name__=='__main__':main()
