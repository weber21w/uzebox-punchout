"""Diagnostic: compare extended opponent punches in shipped and 128K renderers."""
import argparse,hashlib,json,shutil,subprocess,time
from pathlib import Path
from PIL import Image,ImageChops
from pose_avr_test_cpu import load
from test_triplet_hardware import Client
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,required=True);a=p.parse_args();BASE=a.base.resolve()
OUT=BASE/'opponent-extensions';OUT.mkdir(exist_ok=True)
results=[]
for match in (0,1):
 for variant,folder,mode in [('reference','default/training-runtime',4),('candidate',str(BASE),3)]:
  base=ROOT/folder;out=OUT/f'{variant}-{match}';out.mkdir(exist_ok=True);sd=out/'sd';sd.mkdir(exist_ok=True)
  shutil.copyfile(base/'PUNCHOUT.UZE',sd/'PUNCHOUT.UZE');_,s=load(base/'Playable.elf')
  cfg=out/'hardware.cfg';cfg.write_text(f'Version=1\nDisplayGameOnly=1\nSystemMessages=0\nFrameRateLimiter=0\nRenderPath=3\nFrameMerge=1\nSpiRamPagesMode={mode}\nSdAllowNewFiles=0\nSdTimingPreset=2\n')
  with subprocess.Popen(['/home/datastream/dev/cuzebox-ex/cuzebox','--headless','--paused','--unthrottled','--api-port','20044','--config',str(cfg),str(sd/'PUNCHOUT.UZE')],cwd=out,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as proc:
   c=Client(20044,proc)
   try:
    def get(n,size=1):return int.from_bytes(c.read(s[n],size),'little')
    def until(n):
     at=s[n]//2
     if c.cmd('READ_REGS')['pc']&32767==at:c.cmd('STEP_INTO')
     c.cmd(f'RUN_TO {at}');deadline=time.monotonic()+120
     while not c.cmd('GET_STATE')['paused']:
      assert time.monotonic()<deadline,n;time.sleep(.005)
     assert c.cmd('READ_REGS')['pc']&32767==at,n
    def press(mask):c.cmd(f'SET_INPUT 0 {mask} 8');c.run(8);c.cmd('CLEAR_INPUT 0');c.run(4)
    def scene(n):
     for _ in range(100):
      if get('po_scene')==n and get('po_enabled'):return
      assert not get('po_error');c.run(10)
     raise AssertionError((n,get('po_scene')))
    c.run(300)
    if get('po_scene')!=14:press(8);scene(14)
    for _ in range(match):press(128)
    for n in (113,39+match):press(8);scene(n)
    c.cmd('SET_INPUT 0 8 8');until('po_crowd_frame_done');c.cmd('CLEAR_INPUT 0')
    # Use precisely the same paused, loaded core for both renderer variants.
    checkpoint=OUT/f'core-{match}.bin'
    if variant=='reference':checkpoint.write_bytes(b''.join(c.read(s['core']+i,min(128,1172-i)) for i in range(0,1172,128)))
    initial=checkpoint.read_bytes()
    cases=[(17,4),(18,4),(19,4),(20,4),(22,52 if match==0 else 32)]
    if match==0:cases.append((21,46))
    for code,fields in cases:
     raw=bytearray(initial);raw[0x36:0x38]=bytes((1,0));raw[0x90:0x92]=bytes((128|code,129))
     c.write('SRAM',s['core']&4095,raw)
     for _ in range(fields):until('po_crowd_frame_done')
     # Render the prepared extension and capture the completed raster.
     until('sub_video_realtime');until('po_crowd_frame_done')
     picture=out/f'code-{code}.png';c.cmd('SCREENSHOT_SETTINGS PRESET RAW');c.cmd(f'SCREENSHOT {picture}')
     print(variant,match,code,get('po_pose'),flush=True)
   finally:c.close();proc.terminate()
 for code,_ in cases:
  reference=Image.open(OUT/f'reference-{match}/code-{code}.png').convert('RGB');actual=Image.open(OUT/f'candidate-{match}/code-{code}.png').convert('RGB')
  # HUD/crowd contain asynchronous entrance ages; compare the complete fight area.
  box=(0,64,reference.width,216);delta=ImageChops.difference(reference.crop(box),actual.crop(box));bbox=delta.getbbox()
  if bbox:delta.save(OUT/f'difference-{match}-{code}.png')
  results.append(dict(match=match,code=code,fight_pixels_exact=bbox is None,difference=bbox))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
report=dict(passed=all(v['fight_pixels_exact'] for v in results),cases=results,
 cartridge_sha256=sha(BASE/'PUNCHOUT.UZE'),elf_sha256=sha(BASE/'Playable.elf'),
 reference_cartridge_sha256=sha(ROOT/'default/training-runtime/PUNCHOUT.UZE'),
 reference_elf_sha256=sha(ROOT/'default/training-runtime/Playable.elf'),
 previous_port_renderer_comparison=True,original_nes_raster_comparison=False,
 core_checkpoint_injected=True,spi_ram_injection=False,
 source_sha256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))})
(BASE/'opponent-extension-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(results);assert report['passed'],results
