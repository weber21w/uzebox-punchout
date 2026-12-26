"""Replay physical inputs through fight-over against one 128-KiB cartridge."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
from capture_sandman_input_cases import SCRIPTS
from report_128k_neutral_bout import runtime_summary

def main():
 root=Path(__file__).resolve().parents[1];base=root/'build/128k-current'
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--cases',nargs='+',choices=['neutral',*SCRIPTS],required=True)
 p.add_argument('--out',type=Path,required=True);p.add_argument('--port',type=int,required=True)
 p.add_argument('--sd-preset',choices=['SLOW'])
 a=p.parse_args();expected=hashlib.sha256((base/'other-punch-left-head/PORASTER.UZE').read_bytes()).hexdigest()
 command=[sys.executable,'-B',str(root/'tools/probe_128k_handoff_stream.py'),'--assets',str(base/'cropped'),'--match','11','--round','2']
 command += ['--'+v for v in ['verify-all-frames','prepare-opening-mac','common-first','scan-opening-fight','check-opening-update','check-packed-tables','direct-tables','prepare-opening-update','flash-table-directory','check-scheduled-pose','reuse-pose-rows','stream-pose-record','prefetch-pose-record','verify-first-pose-request','verify-second-pose-request','verify-live-crowd']]
 command += ['--verify-gameplay-updates','1200','--cache-crowd','--punching','--out',str(a.out),'--port',str(a.port)]
 if a.sd_preset:command+=['--sd-preset',a.sd_preset]
 for case in a.cases:
  ref=base/('sandman-aligned-bout-reference' if case=='neutral' else 'defensive-references/'+case)
  name='other-punch-input-'+case+('-slow' if a.sd_preset else '')
  args=command+['--opening-reference',str(ref)]
  if case!='neutral':args+=['--input-script',str(ref/'input-script.json')]
  with (base/(name+'.log')).open('w') as log:subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,check=True)
  r=json.loads((a.out/'stream-timing.json').read_text());assert r['diagnostic_sha256']==expected
  n=len(json.loads((ref/'pose-trace.json').read_text()));runtime_summary(r,n,270)
  if case!='neutral':assert r['input_script']==json.loads((ref/'input-script.json').read_text())
  if (ref/'punch-reaction.bmp').exists():
   subprocess.run([sys.executable,'-B',str(root/'tools/test_punch_frame.py'),str(a.out),'--reference',str(ref/'punch-reaction.bmp')],check=True,stdout=subprocess.DEVNULL)
   r['raster_check']=json.loads((a.out/'punch-frame-validation.json').read_text())
  (base/(name+'.json')).write_text(json.dumps(r,indent=2)+'\n')
  print(json.dumps(dict(case=case,sd=r['sd_preset'],updates=n,hash=expected)),flush=True)
if __name__=='__main__':main()
