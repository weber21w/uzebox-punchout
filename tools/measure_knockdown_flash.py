"""Measure generated Mac drawing/data costs without changing the cartridge."""
from pathlib import Path
import json
R=Path(__file__).resolve().parents[1]
O=R/'default/playable/flash-savings';O.mkdir(exist_ok=True)
source=(R/'tools/build_playable_mac.py').read_text()
import re
source=re.sub(r'    poses=\([^\n]+\)', '    poses=(0,16,21,25,31,10,12,6,43,44,60,64,14,23)',source)
report={}
for name,poses in [('current','0,16,21,25,31,10,12,6,43,44,60,64,14,23'),('full-fall','0,16,21,25,31,10,12,6,43,44,60,64,14,23,47,48,51,59,61,62,63')]:
 out=O/name;out.mkdir(exist_ok=True);mode=out/'mode';mode.mkdir(exist_ok=True)
 namespace={'__name__':'mac_measure'}
 exec(compile(source.replace('0,16,21,25,31,10,12,6,43,44,60,64,14,23',poses),'mac_measure','exec'),namespace)
 namespace['build'](R,out,mode)
 data=json.loads((out/'mac-animation.json').read_text())
 # Table entries: two-byte row addresses, one-byte X values, four bytes/pose.
 rows=1+sum(p['height'] for p in data['poses'] if p['start'])
 report[name]={'drawing_bytes':data['drawing_bytes'],'row_entries':rows,'table_bytes':rows*3+len(data['poses'])*4,'store_order':data['store_order'],'candidates':data['candidate_bytes']}
 print(name,report[name],flush=True)
report['full_fall_increment']=sum(report['full-fall'][k]-report['current'][k] for k in ('drawing_bytes','table_bytes'))
(O/'mac-costs.json').write_text(json.dumps(report,indent=2));print(report,flush=True)
