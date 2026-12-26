"""Validate every scoped punch/defense replay, then publish one padded UZE."""
import hashlib,json,shutil,struct,subprocess,zlib
from pathlib import Path
from avr_tools import tool
from capture_sandman_input_cases import SCRIPTS
from report_128k_neutral_bout import runtime_summary

def main():
 root=Path(__file__).resolve().parents[1];base=root/'build/128k-current';build=base/'other-punch-left-head'
 image=(build/'PORASTER.UZE').read_bytes();digest=hashlib.sha256(image).hexdigest();elf=hashlib.sha256((build/'Playable.elf').read_bytes()).hexdigest()
 text,data,bss=map(int,subprocess.check_output([tool('avr-size'),str(build/'Playable.elf')],text=True).splitlines()[1].split()[:3])
 size=struct.unpack_from('<I',image,8)[0];dep=struct.unpack_from('<I',image,0x195)[0]
 assert text+data==size
 assert image[0x199]==2 and dep%512==0 and len(image)==61952+dep
 assert image[512+size:61952]==b'\xff'*(61440-size)
 assert zlib.crc32(image[512:512+size])==struct.unpack_from('<I',image,334)[0]
 assert not any(len(p:=l.split())>=3 and p[-2] in 'TtWwBbDdRr' and 'eeprom' in p[-1].lower() for l in (build/'symbols.txt').read_text().splitlines())
 checks=['palette-decode','vm-selector','mac-relocation','fall-mac','defensive-mac','crowd-cache','neutral-records','compact-encoder','compact-blend','mac-delay','punching-assets']
 for c in checks:
  r=json.loads((build/(c+'-validation.json')).read_text());assert r['passed']
  if 'cartridge_sha256' in r:assert r['cartridge_sha256']==digest
  if 'linked_elf_sha256' in r:assert r['linked_elf_sha256']==elf
 runs=[]
 for case in ['neutral',*SCRIPTS]:
  ref=base/('sandman-aligned-bout-reference' if case=='neutral' else 'defensive-references/'+case)
  updates=len(json.loads((ref/'pose-trace.json').read_text()))
  for suffix in ['', '-slow']:
   name='other-punch-input-'+case+suffix;path=base/(name+'.json');r=json.loads(path.read_text())
   assert r['diagnostic_sha256']==digest and r['sd_preset']==('SLOW' if suffix else 'emulator default')
   summary=runtime_summary(r,updates,270);summary['case']=case
   summary['reference_sha256']={f:hashlib.sha256((ref/f).read_bytes()).hexdigest() for f in ['pre-update.bin','core-trace.bin','hud-trace.bin','pose-trace.json']}
   if case!='neutral':assert r['input_script']==json.loads((ref/'input-script.json').read_text())
   if case in ['body','right-body','left-head','right-head','star']:
    raster=r['raster_check'];assert raster['passed'] and raster['exact_raster_match'] and raster['cartridge_sha256']==digest
   subprocess.run(['python3','-B',str(root/'tools/audit_128k_bout_pacing.py'),'--reference',str(ref),'--compact',str(build),'--timing-report',str(path),'--output',str(base/(name+'-pacing.json')),'--require-complete'],check=True,stdout=subprocess.DEVNULL)
   runs.append(summary)
 delivery=base/'other-punch-delivery/PORASTER.UZE';delivery.parent.mkdir(exist_ok=True)
 shutil.copyfile(build/'PORASTER.UZE',delivery)
 subprocess.run(['python3','-B',str(root/'tools/verify_128k_delivery.py'),'--image',str(delivery),'--build',str(build),'--out',str(base/'other-punch-delivery-validation.json')],check=True,stdout=subprocess.DEVNULL)
 boot=json.loads((base/'other-punch-delivery-validation.json').read_text());assert boot['passed'] and boot['cartridge_sha256']==digest
 report=dict(passed=True,scope='Sandman round two: neutral, four early defenses and all five early punch types through fight-over; arbitrary inputs and complete campaign remain unverified',cartridge_sha256=digest,linked_elf_sha256=elf,file_bytes=len(image),program_bytes=size,flash_free=61440-size,data_bytes=data,bss_bytes=bss,dependency_bytes=dep,spi_capacity=131072,required_sd_filename='PORASTER.UZE',single_padded_uze=True,runtime_sidecars_required=False,delivery_file=str(delivery),handoff_field=469,runs=runs,component_checks=checks,single_file_boot=boot,shipping_sha256=hashlib.sha256((root/'default/PUNCHOUT.UZE').read_bytes()).hexdigest())
 report['source_sha256']={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [root/'src/PlayablePackedFight.inc',*[root/'tools'/n for n in ['probe_128k_handoff_stream.py','probe_128k_live_crowd.py','probe_128k_timed_returns.py','punching_assets.py','compact_crowd_cache.py','verify_sandman_other_punches.py','test_punching_assets.py','test_punch_frame.py','audit_128k_bout_pacing.py']]]}
 (base/'other-punch-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
