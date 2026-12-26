"""Boot and time the SD-streamed movie using only its padded UZE."""
import argparse,hashlib,json,shutil,struct,subprocess,time
from pathlib import Path
from pose_avr_test_cpu import load
from test_triplet_loader import ControllerClient
from probe_128k_round_buffers import ROOT,resource,original_frames

BASE=ROOT/'build/triplet-movie-player'


def main():
    test_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--slow',action='store_true')
    parser.add_argument('--profile-sd',action='store_true')
    parser.add_argument('--verify-all-frames',action='store_true')
    parser.add_argument('--base',type=Path,default=BASE);parser.add_argument('--port',type=int);args=parser.parse_args()
    base=args.base.resolve()
    out=base/(('slow' if args.slow else 'normal')+('-all-frames' if args.verify_all_frames else ''));out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
    (out/'validation.json').unlink(missing_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    shutil.copyfile(base/'PORASTER.UZE',sd/'PORASTER.UZE');assert sorted(p.name for p in sd.iterdir())==['PORASTER.UZE']
    build=json.loads((base/'build.json').read_text());_,symbols=load(base/'Playable.elf')
    payload=(ROOT/build['resource_path']).read_bytes()
    resource_meta=json.loads((ROOT/build['resource_path']).with_suffix('.json').read_text())
    assert hashlib.sha256(payload).hexdigest()==build['resource_sha256']
    cart=(ROOT/'default/PUNCHOUT.UZE').read_bytes();match,round_no=build['match'],build['round']
    if round_no==1:
        from triplet_first_movie import original_frames as first_frames
        frames,handoff=first_frames(resource(cart,82+match))
    else:
        bundle=resource(cart,(53 if round_no==2 else 67)+match);movie=bundle[struct.unpack_from('<H',bundle,288)[0]*512:]
        frames,handoff=original_frames(movie)
    cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset='+('1' if args.slow else '2')+'\n')
    port=args.port or (19904 if args.slow else 19903)+(2 if args.verify_all_frames else 0)
    with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
        '--api-port',str(port),'--config',str(cfg),str(sd/'PORASTER.UZE')],cwd=out,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=ControllerClient(port,process)
        try:
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def reads(commands):
                assert all(v.startswith('READ_MEM ') for v in commands)
                result=[]
                # The API consumes at most eight commands per socket receive.
                for start in range(0,len(commands),8):
                    batch=commands[start:start+8];c.wire.write(('\n'.join(batch)+'\n').encode());c.wire.flush()
                    for _ in batch:
                        reply=json.loads(c.wire.readline());assert reply.get('ok'),reply
                        result.append(bytes(reply['values']))
                return result
            def spi(at,n):return b''.join(reads([f'READ_MEM SPIRAM {at+j} {min(256,n-j)}' for j in range(0,n,256)]))
            def rgb(codes,pal):return bytes(pal[channel*256+code] for code in codes for channel in range(3))
            def verify_frame(index):
                row_map=b''.join(c.read(symbols['po_lines']+j,128) for j in range(0,384,128));pixels=bytearray()
                pointers=[v<<1 for v in struct.unpack('<192H',row_map)]
                headers=reads([f'READ_MEM SPIRAM {at} 3' for at in pointers])
                data=reads([f'READ_MEM SPIRAM {at+3} {header[1]}' for at,header in zip(pointers,headers)])
                for at,header,part in zip(pointers,headers,data):
                    left,n,margin=header
                    assert n and left+n<=80,(index,at,left,n,margin)
                    pixels+=bytes([margin])*left+part+bytes([margin])*(80-left-n)
                palette=b''.join(c.read(256+j,128) for j in range(0,768,128))
                assert rgb(pixels,palette)==rgb(frames[index][1],frames[index][2]),('native RGB differs',index,frames[index][0])
            def until(name,errors=True):
                address=symbols[name]//2
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        pc=c.cmd('READ_REGS')['pc'];assert pc&32767==address,(name,pc,get('tmi_error'));return
                    if errors:assert not get('tmi_error'),(name,get('tmi_error'),get('tmi_age',2),get('tmi_commit_count',2),c.cmd('SD_STATUS'))
                    time.sleep(.01)
                raise TimeoutError((name,get('tmi_error'),get('tmi_age',2),get('tmi_commit_count',2),c.cmd('GET_STATE')))
            c.cmd('SD_TRACE ENABLE');until('tmi_loaded',False);assert not get('tmi_error') and get('crop_banks')==2
            assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            initial=spi(0,131072)
            assert initial==payload[1024:132096],'SD-loaded image differs'
            assert b''.join(c.read(256+j,128) for j in range(0,768,128))==payload[256:1024]
            verified_frames=0
            if args.verify_all_frames:verify_frame(0);verified_frames=1
            until('tmi_started')
            if args.profile_sd:
                samples=[]
                for _ in range(20):
                    until('tmi_sd_payload_begin');begin=c.cmd('READ_REGS')['cycle']
                    before=dict(phase=get('sync_phase'),pulse=get('sync_pulse'),age=get('tmi_age',2))
                    until('tmi_sd_done');end=c.cmd('READ_REGS')['cycle']
                    samples.append(dict(before=before,cycles=(end-begin)&0xffffffff,
                        phase=get('sync_phase'),pulse=get('sync_pulse')))
                (out/'sd-profile.json').write_text(json.dumps(samples,indent=2)+'\n')
                print('SD cycles',min(v['cycles'] for v in samples),max(v['cycles'] for v in samples),flush=True)
            if args.verify_all_frames:
                for index,frame in enumerate(frames[1:],1):
                    until('tmi_commit');assert get('tmi_commit_count',2)==index,(index,get('tmi_commit_count',2),get('tmi_age',2),c.cmd('READ_REGS'))
                    assert get('tmi_age',2)==frame[0],('late frame',index,get('tmi_age',2),frame[0])
                    verify_frame(index);verified_frames+=1
                    if index%20==0:print('Verified through commit',index,frame[0],flush=True)
                print('Native RGB frames verified',verified_frames,flush=True)
            until('tmi_handoff')
            count=get('tmi_commit_count',2);raw=b''.join(c.read(symbols['tmi_commit_fields']+j,min(128,count*2-j)) for j in range(0,count*2,128))
            commits=list(struct.unpack('<'+'H'*count,raw));age=get('tmi_age',2)
            print(dict(age=age,late=get('tmi_late'),sd_reads=get('tmi_sd_reads',2),
                sd_deferrals=get('tmi_sd_deferrals',2),minimum_fifo=get('tmi_min_have',2),
                live_min_fifo=get('tmi_live_min_have',2),stream_end_age=get('tmi_stream_end_age',2)),flush=True)
            ready=list(c.read(symbols['tmi_ready_low'],count))
            observation=dict(age=age,commits=commits,expected=[v[0] for v in frames[1:]],
                ready_delta=[((v-(f[0]&255)+128)%256)-128 for v,f in zip(ready,frames[1:])])
            (out/'observation.json').write_text(json.dumps(observation,indent=2)+'\n')
            assert commits==[v[0] for v in frames[1:]],('commit fields',commits,[v[0] for v in frames[1:]])
            assert age==handoff and not get('tmi_late'),(age,handoff,get('tmi_late'))
            verify_frame(len(frames)-1)
            from triplet_movie import Allocator
            source=ROOT/f'build/128k-triplet-seeded/fight-{match:02}.bin'
            original=source.read_bytes();meta=json.loads(source.with_suffix('.json').read_text())
            live=Allocator(original,meta).live
            preserved=set()
            if resource_meta.get('fight_crowd_buffers_preserved'):preserved.update(('crowd_front','crowd_back'))
            if resource_meta.get('fight_pose_cache_preserved'):preserved.add('pose_command_cache')
            for region in meta['regions']:
                if region['name'] in preserved:
                    at,n=region['address'],region['bytes'];live[at:at+n]=bytes([1])*n
            final=spi(0,131072)
            assert all(a==b or not keep for a,b,keep in zip(original,final,live)),'immutable fight bytes changed'
            reads=get('tmi_sd_reads',2);c.run(1);c.cmd(f'SCREENSHOT {out/"last-frame.png"}');status=c.cmd('SD_STATUS')
            assert status['model']['preset']==(1 if args.slow else 2)
        finally:c.close();process.terminate()
    assert build['cartridge_sha256']==hashlib.sha256((base/'PORASTER.UZE').read_bytes()).hexdigest()
    assert build['elf_sha256']==hashlib.sha256((base/'Playable.elf').read_bytes()).hexdigest()
    report=dict(passed=True,diagnostic_only=True,gameplay=False,capacity=131072,ram_injection=False,
        slow=args.slow,match=match,round=round_no,commits=count,commit_fields=commits,late_commits=0,
        movie_handoff_field=age,original_movie_handoff_field=handoff,sd_streaming_verified=True,
        fight_handoff_verified=False,final_native_rgb_pixels_exact=True,sd_payload_sectors=reads,
        all_frames_verified=args.verify_all_frames,native_rgb_frames_verified=verified_frames,
        initial_sd_image_exact=True,immutable_fight_bytes_preserved=sum(live),resource_sha256=build['resource_sha256'],
        single_padded_uze=True,runtime_sidecars_required=False,cartridge_sha256=build['cartridge_sha256'],
        elf_sha256=build['elf_sha256'],source_sha256=test_sha)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='commit_fields'},indent=2))


if __name__=='__main__':main()
