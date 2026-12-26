"""Compare a self-loaded fight frame against the original raster."""
import hashlib,json,shutil,subprocess,time
from pathlib import Path
from PIL import Image,ImageChops
from pose_avr_test_cpu import load
from test_triplet_hardware import Client
from test_triplet_loader import ControllerClient
from triplet_hardware_fixture import fixture,ROOT

OUT=ROOT/'build/triplet-loader/frame-comparison'


def main():
    OUT.mkdir(exist_ok=True);captures={};checkpoint=None
    for variant,source,port in (('loader',ROOT/'build/triplet-loader',19888),
        ('native',ROOT/'build/triplet-hardware/native',19889)):
        out=OUT/variant;out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
        if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
        shutil.copyfile(source/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE')
        assert sorted(p.name for p in sd.iterdir())==['PUNCHOUT.UZE']
        cfg=out/'hardware.cfg';cfg.write_text('Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode=3\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
        _,symbols=load(source/'Playable.elf')
        with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled',
            '--api-port',str(port),'--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as process:
            c=(ControllerClient if variant=='loader' else Client)(port,process)
            try:
                def get(name,n=1,signed=False):return int.from_bytes(c.read(symbols[name],n),'little',signed=signed)
                def spi(at,n):return b''.join(bytes(c.cmd(f'READ_MEM SPIRAM {at+i} {min(128,n-i)}')['values']) for i in range(0,n,128))
                def until(name):
                    address=symbols[name]//2
                    if c.cmd('READ_REGS')['pc']&32767==address:c.cmd('STEP_INTO')
                    c.cmd(f'RUN_TO {address}');deadline=time.monotonic()+120
                    while time.monotonic()<deadline:
                        if c.cmd('GET_STATE')['paused']:
                            assert c.cmd('READ_REGS')['pc']&32767==address;return
                        time.sleep(.02)
                    raise TimeoutError(name)
                if variant=='loader':
                    until('po_loader_loaded');assert get('po_error')==0 and get('po_ticks',2)==1
                    header=spi(32768,64)
                    checkpoint=dict(match=get('po_opponent'),pose=get('po_pose'),
                        top=header[13]+header[14]+get('po_y',2,True),x=get('po_x',signed=True),
                        mac_pose=get('po_mac'),mac_x=get('po_mac_x',signed=True),mac_y=get('po_mac_y',signed=True),mac_color=get('po_mac_color'))
                    assert checkpoint['mac_x']==checkpoint['mac_y']==checkpoint['mac_color']==0
                    ring=spi(65536,1280)
                    until('po_loader_frame_done');assert get('po_ticks',2)==2 and get('po_missed',2)==0
                    # CUEX publishes its captured picture at the next field
                    # boundary, after the game's post-scanout commit.
                    c.run(1)
                    assert get('po_pose')==checkpoint['pose'] and get('po_mac')==checkpoint['mac_pose']
                else:
                    c.run(300);assert get('po_error')==2
                    image,spans,_=fixture(symbols,'native',checkpoint['match'],checkpoint['pose'],checkpoint['top'],checkpoint['x'],checkpoint['mac_pose'])
                    image=bytearray(image)
                    ring_base=next(data for at,data in spans if at==(symbols['po_ring_base']&65535))
                    start=65536+int.from_bytes(ring_base,'little');image[start:start+1280]=ring
                    c.write('SRAM',symbols['render_lines_count']&4095,b'\0');c.run(2);c.write('SPIRAM',0,image)
                    for at,data in spans:c.write('SRAM',at,data)
                    c.write('SRAM',symbols['first_render_line']&4095,bytes([31]))
                    c.write('SRAM',symbols['render_lines_count']&4095,bytes([192]));c.run(4)
                assert c.cmd('MEM_SIZE SPIRAM')['size']==131072
                picture=out/'first-fight.png';c.cmd(f'SCREENSHOT {picture}');captures[variant]=picture
            finally:c.close();process.terminate()
        if (sd/'coderom.bin').exists():(sd/'coderom.bin').replace(out/'hardware-coderom.bin')
    actual=Image.open(captures['loader']).convert('RGB');native=Image.open(captures['native']).convert('RGB')
    difference=ImageChops.difference(actual,native)
    if difference.getbbox():difference.save(OUT/'difference.png')
    assert actual.size==native.size and difference.getbbox() is None,difference.getbbox()
    report=dict(passed=True,checkpoint=checkpoint,loader_ram_injection=False,reference_held_fixture=True,
        hud_codes_shared_with_reference=True,exact_native_renderer_pixels=True,pixels=actual.width*actual.height,
        capture_after_field_boundary=True,
        rgb_sha256=hashlib.sha256(actual.tobytes()).hexdigest(),
        loader_cartridge_sha256=hashlib.sha256((ROOT/'build/triplet-loader/PUNCHOUT.UZE').read_bytes()).hexdigest(),
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        field_469_handoff_verified=False)
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
