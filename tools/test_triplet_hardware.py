"""Capture held native/new fight rasters on a real two-bank CUEX device.

The old main stays at its deliberate four-bank rejection; initialization
comes from debug fixtures. This tests the complete hardware raster only.
"""
import argparse,hashlib,json,shutil,socket,subprocess,time
from pathlib import Path
from PIL import Image,ImageChops
from pose_avr_test_cpu import load
from triplet_hardware_fixture import fixture,ROOT
from probe_128k_round_buffers import resource
import struct

OUT=ROOT/'build/triplet-hardware'


class Client:
    def __init__(self,port,process):
        for _ in range(100):
            try:self.socket=socket.create_connection(('127.0.0.1',port),timeout=.25);break
            except OSError:assert process.poll() is None;time.sleep(.1)
        else:raise TimeoutError('CUEX API startup')
        self.socket.settimeout(45);self.socket.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        self.wire=self.socket.makefile('rwb');self.wire.readline()
    def cmd(self,line):
        self.wire.write((line+'\n').encode());self.wire.flush()
        result=json.loads(self.wire.readline());assert result.get('ok'),result;return result
    def run(self,n):
        self.cmd(f'RUN_FRAMES {n}');deadline=time.monotonic()+45
        while time.monotonic()<deadline:
            r=self.cmd('GET_STATE')
            if r['paused'] and not r['run_frames_remaining']:return
            time.sleep(.01)
        raise TimeoutError('CUEX fields')
    def write(self,region,at,data):
        chunks=[f'WRITE_MEM {region} {at+i} '+' '.join(map(str,data[i:i+128])) for i in range(0,len(data),128)]
        for i in range(0,len(chunks),8):
            batch=chunks[i:i+8];self.wire.write(('\n'.join(batch)+'\n').encode());self.wire.flush()
            for _ in batch:
                result=json.loads(self.wire.readline());assert result.get('ok'),result
    def read(self,at,n=1):return bytes(self.cmd(f'READ_MEM SRAM {at&4095} {n}')['values'])
    def until(self,word_address):
        if self.cmd('READ_REGS')['pc']==word_address:self.cmd('STEP_INTO')
        self.cmd(f'RUN_TO {word_address}');deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            if self.cmd('GET_STATE')['paused']:
                assert self.cmd('READ_REGS')['pc']==word_address;return
            time.sleep(.005)
        raise TimeoutError('CUEX breakpoint')
    def close(self):self.wire.close();self.socket.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--emulator',type=Path,default=Path('/home/datastream/dev/cuzebox-ex/cuzebox'))
    p.add_argument('--port',type=int,default=19880);p.add_argument('--matches',type=int,nargs='+',default=[11])
    args=p.parse_args();captures={};results=[];runtime=[];matrix=[];measurements={}
    cartridge=(ROOT/'default/PUNCHOUT.UZE').read_bytes()
    for match in args.matches:
        f=resource(cartridge,match);cw=resource(cartridge,96+match);n=struct.unpack_from('<H',f,10)[0]
        chosen=[(match,pose,64,0) for pose in (0,n//2,n-1)]
        used={cw[512+pose*32+24] for _,pose,_,_ in chosen}
        for profile in set(range(cw[10]))-used:
            candidates=[]
            for pose in range(n):
                first,last=cw[64+pose*2:66+pose*2]
                for band in range(32):
                    top=band*8-128
                    if cw[512+pose*32+band]==profile and first<last and top+first<80 and top+last>48:
                        candidates.append((abs(top-64),pose,top))
            assert candidates,(match,profile)
            _,pose,top=min(candidates);chosen.append((match,pose,top,struct.unpack('bb',f[16:18])[profile%2]))
        matrix.extend(dict.fromkeys(chosen))
    for variant in ('native','triplet'):
        out=OUT/variant;sd=out/'sd';sd.mkdir(exist_ok=True)
        if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
        shutil.copyfile(out/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE')
        assert sorted(v.name for v in sd.iterdir())==['PUNCHOUT.UZE']
        config=out/'hardware.cfg'
        config.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
        _,symbols=load(out/'Playable.elf')
        with subprocess.Popen([str(args.emulator),'--headless','--paused','--unthrottled','--api-port',str(args.port),
            '--config',str(config),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
            c=Client(args.port,process)
            try:
                c.cmd('EMU_SET system_messages 0');c.run(300)
                read=lambda name,n=1:int.from_bytes(c.read(symbols[name],n),'little')
                assert read('po_error')==2 and read('po_spi_banks')==2,(variant,read('po_error'),read('po_spi_banks'))
                size=c.cmd('MEM_SIZE SPIRAM');rom=c.cmd('GET_ROM_INFO');assert size['size']==131072
                runtime.append(dict(variant=variant,size=size,rom=rom,probe_banks=read('po_spi_banks')))
                for index,(match,pose,top,x) in enumerate(matrix):
                    image,spans,case=fixture(symbols,variant,match,pose,top,x)
                    c.write('SRAM',symbols['render_lines_count']&4095,b'\0')
                    c.run(2)
                    c.write('SPIRAM',0,image)
                    for at,data in spans:c.write('SRAM',at,data)
                    c.write('SRAM',symbols['first_render_line']&4095,bytes([31]))
                    c.write('SRAM',symbols['render_lines_count']&4095,bytes([192]))
                    c.cmd('SCANLINE_PROFILE ENABLE');c.run(4)
                    picture=out/f'held-{index:02}-{match:02}.png';c.cmd(f'SCREENSHOT {picture}')
                    captures[variant,index]=picture
                    rows=[]
                    for i in range(30,223,16):rows+=c.cmd(f'SCANLINE_PROFILE ROWS {i} {min(16,223-i)}')['rows']
                    assert rows and all(r['valid'] and r['line_cycles']==1820 and not r['overrun'] for r in rows),(variant,rows[:2])
                    assert read('po_error')==2 and read('po_spi_banks')==2
                    c.until(symbols['sub_video_realtime']//2);begin=c.cmd('READ_REGS')['cycle']
                    c.until(symbols['hardware_raster_done']//2);end=c.cmd('READ_REGS')['cycle']
                    elapsed=(end-begin)&0xffffffff
                    assert elapsed==352829,(variant,case,elapsed)
                    measurements[variant,index]=dict(case=case,cycles_before_ret=elapsed,scanlines=len(rows))
                    rendered=Image.open(picture).convert('RGB')
                    assert rendered.getbbox() and len(rendered.getcolors(rendered.width*rendered.height))>6
                    (out/f'held-{index:02}-{match:02}-scanlines.json').write_text(json.dumps(rows,indent=2)+'\n')
                    print(variant,case,'capture',picture.name,flush=True)
            finally:c.close();process.terminate()
        if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    for index,(match,pose,top,x) in enumerate(matrix):
        reference=Image.open(captures['native',index]).convert('RGB')
        actual=Image.open(captures['triplet',index]).convert('RGB')
        difference=ImageChops.difference(actual,reference)
        if difference.getbbox():difference.save(OUT/f'difference-{index:02}.png')
        assert actual.size==reference.size and difference.getbbox() is None,(match,actual.size,reference.size,difference.getbbox())
        assert measurements['native',index]==measurements['triplet',index]
        results.append(dict(**measurements['triplet',index]['case'],width=actual.width,height=actual.height,pixels=actual.width*actual.height,
            rgb_sha256=hashlib.sha256(actual.tobytes()).hexdigest()))
    report=dict(passed=True,diagnostic_only=True,gameplay=False,capacity=131072,runtime=runtime,cases=results,
        exact_native_captures=True,scanline_cycles=1820,no_overruns=True,
        old_main_stopped_at_four_bank_check=True,hardware_fixtures_injected=True,
        field_469_handoff_verified=False,whole_bout_pacing_verified=False,
        single_uze_in_sd_root=True,emulator_sha256=hashlib.sha256(args.emulator.read_bytes()).hexdigest())
    report.update(case_count=len(results),matches=len(args.matches),native_video_subroutine_cycles=352833,
        total_pixels=sum(r['pixels'] for r in results),
        cartridge_sha256={variant:hashlib.sha256((OUT/variant/'PUNCHOUT.UZE').read_bytes()).hexdigest() for variant in ('native','triplet')},
        elf_sha256={variant:hashlib.sha256((OUT/variant/'Playable.elf').read_bytes()).hexdigest() for variant in ('native','triplet')},
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in
            ('tools/build_triplet_hardware_probe.py','tools/test_triplet_hardware.py','tools/triplet_hardware_fixture.py','tools/triplet_video.py','src/triplet_layout.ld')})
    (OUT/'hardware-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(results,indent=2))


if __name__=='__main__':main()
