"""Run the actual C crowd compositor on strict 128 KiB CUEX hardware."""
import argparse,hashlib,json,shutil,struct,subprocess,time
from pathlib import Path
from build_crowd_assets import descriptors
from pose_avr_test_cpu import load
from test_triplet_hardware import Client
from triplet_hardware_fixture import fixture,ROOT
from probe_128k_round_buffers import resource

OUT=ROOT/'build/triplet-crowd-hardware'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--matches',type=int,nargs='+',default=[11])
    p.add_argument('--port',type=int,default=19881);args=p.parse_args()
    sd=OUT/'sd';sd.mkdir(exist_ok=True)
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(OUT/'hardware-coderom.bin')
    shutil.copyfile(OUT/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE')
    assert sorted(v.name for v in sd.iterdir())==['PUNCHOUT.UZE']
    config=OUT/'hardware.cfg'
    config.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
    _,symbols=load(OUT/'Playable.elf');results=[]
    emulator=Path('/home/datastream/dev/cuzebox-ex/cuzebox')
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    with subprocess.Popen([str(emulator),'--headless','--paused','--unthrottled','--api-port',str(args.port),
        '--config',str(config),str(sd/'PUNCHOUT.UZE')],cwd=OUT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
        c=Client(args.port,process)
        try:
            def put(name,value,n=1):c.write('SRAM',symbols[name]&4095,int(value).to_bytes(n,'little',signed=value<0))
            def get(name,n=1):return int.from_bytes(c.read(symbols[name],n),'little')
            def until(name):
                address=symbols[name]//2
                if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    if c.cmd('GET_STATE')['paused']:
                        pc=c.cmd('READ_REGS')['pc'];assert pc&32767==address,(name,pc,address);return
                    time.sleep(.005)
                raise TimeoutError(name)
            def run_request(request):
                put('po_driver_request',request)
                until('po_driver_begin')
                start=c.cmd('READ_REGS')['cycle'];until('po_driver_done')
                elapsed=(c.cmd('READ_REGS')['cycle']-start)&0xffffffff
                c.cmd('STEP_INTO');return elapsed
            c.run(300);assert get('po_driver_ready')==1,get('po_driver_ready')
            assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
            for match in args.matches:
                atlas=(ROOT/f'build/128k-triplet-atlas/fight-{match:02}.bin').read_bytes()
                n,height=struct.unpack_from('<HB',atlas,32778)
                extra=struct.unpack_from('<I',atlas,32768+36)[0]
                # First use a non-visible scanout, then repeat with real video
                # interrupts invalidating po_lines during foreground work.
                image,spans,_=fixture(symbols,'triplet',match,0)
                c.write('SRAM',symbols['render_lines_count']&4095,b'\0');c.run(2)
                c.write('SPIRAM',0,image)
                for at,data in spans:c.write('SRAM',at,data)
                c.write('SRAM',symbols['po_triplet_inverse']&4095,atlas[extra+329:extra+393])
                put('po_enabled',0);run_request(2)
                xmin,xmax=struct.unpack_from('bb',atlas,32784)
                matrix=[(pose,top,0) for top in (32,64) for pose in range(n)]
                matrix.extend((pose,32,x) for x in (xmin,xmax) for pose in (0,n//2,n-1))
                cw=resource(cartridge,96+match)
                used={cw[512+pose*32+((top+128)>>3)] for pose,top,x in matrix}
                for profile in set(range(cw[10]))-used:
                    choices=[]
                    for pose in range(n):
                        first,last=cw[64+pose*2:66+pose*2]
                        for band in range(32):
                            top=band*8-128
                            if cw[512+pose*32+band]==profile and first<last and top+first<80 and top+last>48:
                                choices.append((abs(top-64),pose,top))
                    assert choices,(match,profile)
                    _,pose,top=min(choices);matrix.append((pose,top,0))
                for live in (False,True):
                    put('po_enabled',int(live));put('first_render_line',31);put('render_lines_count',192 if live else 0)
                    for pose,top,x in matrix:
                        off,size=struct.unpack_from('<HH',atlas,32768+320+pose*4)
                        base=struct.unpack_from('<I',atlas,32768+32)[0]
                        rows=descriptors(atlas[base+off:base+off+size],height)
                        c.write('SPIRAM',130176,bytes(v for row in rows for v in row))
                        put('po_pose',pose);put('po_x',x);put('po_y',top-atlas[32781]-atlas[32782],2)
                        expected,_,case=fixture(symbols,'triplet',match,pose,top,x)
                        state_before=c.read(symbols['po_crowd_front'],16);epoch_before=get('po_epoch')
                        elapsed=run_request(1)
                        state_after=c.read(symbols['po_crowd_front'],16)
                        front=int.from_bytes(c.read(symbols['po_crowd_front'],2),'little')
                        actual=b''.join(bytes(c.cmd(f'READ_MEM SPIRAM {65536+front+at} 128')['values']) for at in range(0,2560,128))
                        reference=expected[122880:122880+2560]
                        if actual!=reference:
                            (OUT/'actual-crowd.bin').write_bytes(actual);(OUT/'expected-crowd.bin').write_bytes(reference)
                            first=next(i for i,(a,b) in enumerate(zip(actual,reference)) if a!=b)
                            raise AssertionError((case,live,front,first,actual[first],reference[first]))
                        hits=(int.from_bytes(state_after[4:6],'little')-int.from_bytes(state_before[4:6],'little'))&65535
                        misses=(int.from_bytes(state_after[6:8],'little')-int.from_bytes(state_before[6:8],'little'))&65535
                        results.append(dict(**case,video_enabled=live,cycles=elapsed,front=front,epoch=get('po_epoch'),
                            epoch_changes=(get('po_epoch')-epoch_before)&255,cache_hits=hits,cache_misses=misses))
                        print(match,pose,'top',top,'x',x,'live',live,'cycles',elapsed,'miss',misses,flush=True)
        finally:c.close();process.terminate()
    if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(OUT/'hardware-coderom.bin')
    report=dict(passed=True,diagnostic_only=True,gameplay=False,capacity=131072,cases=results,
        match_count=len(args.matches),case_count=len(results),max_cycles=max(r['cycles'] for r in results),
        exact_native_crowd=True,field_469_handoff_verified=False,whole_bout_pacing_verified=False,
        elf_sha256=hashlib.sha256((OUT/'Playable.elf').read_bytes()).hexdigest(),
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'src/TripletCrowd.inc',ROOT/'tools/build_triplet_crowd_hardware.py')})
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))


if __name__=='__main__':main()
