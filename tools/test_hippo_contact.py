"""Check Hippo's first opening against the ROM, including transient defenses."""
import argparse,json,subprocess
from pathlib import Path
import fuzz_fight_states as f
from nes_fight_reference import NesFight

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=f.R/'build/hippo-contact');p.add_argument('--no-build',action='store_true');args=p.parse_args()
 f.O=args.output.resolve();f.O.mkdir(parents=True,exist_ok=True)
 if not args.no_build:f.build()
 assert json.loads((f.O/'build-state.json').read_text())['source_sha256']==f.source_digest()
 entry=f.entry_for(4,'fresh');ep=f.O/'hippo.entry';ep.write_bytes(entry);reports=[]
 fields={**f.PRIMARY,'defenses':(0xb6,0xb7,0xb8,0xb9),'locks':(0x51,0x91),'combo':(0x4a,0x4b)}
 for head in (136,72):
  n=NesFight(4,entry);old=entry;cool=0;hand=0;buttons=bytearray();rows=[];events=[]
  for tick in range(1,331):
   mask=0
   if cool:cool-=1
   elif tick>1 and (old[0x50]&127) in (1,2) and not(old[0x51]&1):
    if old[0xb8]<4:mask=64 if hand else 128;hand^=1;cool=3
    elif old[0xb6]<4:mask=head;cool=3
   if cool==2:mask=buttons[-1]
   buttons.append(mask);row=n.frame(mask);rows.append(row)
   if row[0x398]<old[0x398]:events.append({'update':tick,'damage':old[0x398]-row[0x398]})
   old=row
  port=subprocess.check_output([str(f.O/'mortal.exe'),'4',str(ep)],input=buttons)
  first=None
  for tick,row in enumerate(rows,1):
   actual=port[(tick-1)*2048:tick*2048]
   diff={name:dict(nes=f.value(name,row,a),port=f.value(name,actual,a)) for name,a in fields.items() if f.value(name,row,a)!=f.value(name,actual,a)}
   if diff:first=dict(update=tick,fields=diff);break
  assert events and events[0]['damage']==5 and all(e['damage']==3 for e in events[1:]),events
  tag='hippo-left-head' if head==136 else 'hippo-right-head'
  (f.O/(tag+'.inputs')).write_bytes(buttons)
  # Standard fuzz case schema also permits replay on the actual AVR cartridge.
  result=f.run_case(4,'fresh','counters',False,head,330,entry=entry,buttons=buttons,prefix=tag+'-')
  reports.append(dict(head_input=head,updates=330,first_difference=first,hits=events,avr_case=result['case']+'.json'))
 report=dict(passed=all(r['first_difference'] is None for r in reports),cases=reports,source_sha256=f.source_digest(),scope='First mouth/belly opening; next attack selection and display cadence are separate tests.')
 (f.O/'hippo-contact-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2));assert report['passed']
if __name__=='__main__':main()
