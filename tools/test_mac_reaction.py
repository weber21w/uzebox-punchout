"""Compare Mac's FD reaction cues and gameplay against an original-ROM replay."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from nes_fight_reference import NesFight
from fuzz_fight_states import PRIMARY,value,source_digest

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--case',type=Path,required=True)
p.add_argument('--runner',type=Path,required=True)
p.add_argument('--frames',type=int)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args();c=json.loads(a.case.read_text());base=a.case.resolve().parent
entry=(base/c['entry_file']).read_bytes();buttons=(base/c['input_file']).read_bytes()
assert not c['invincible']
for data,key in ((entry,'entry_sha256'),(buttons,'input_sha256')):
    assert hashlib.sha256(data).hexdigest()==c[key]
build=json.loads((a.runner.resolve().parent/'build-state.json').read_text())
assert build['source_sha256']==source_digest()
assert hashlib.sha256(a.runner.read_bytes()).hexdigest()==build['executables_sha256'][a.runner.name]
if a.frames:
    assert 0<a.frames<=len(buttons)
    buttons=buttons[:a.frames]
actual=subprocess.check_output([str(a.runner.resolve()),str(c['match']),str(base/c['entry_file'])],input=buttons)
assert len(actual)==len(buttons)*2048
native=NesFight(c['match'],entry);previous=entry[0x59];events=[];first=None
fields={**PRIMARY,'mac_reaction_offset':(0x59,)}
for tick,button in enumerate(buttons,1):
    n=native.frame(button);h=actual[(tick-1)*2048:tick*2048]
    differences={k:dict(nes=value(k,n,v),port=value(k,h,v)) for k,v in fields.items() if value(k,n,v)!=value(k,h,v)}
    if differences:
        first=dict(update=tick,fields=differences);break
    if n[0x59]!=previous:events.append(dict(update=tick,before=previous,after=n[0x59]))
    previous=n[0x59]
report=dict(passed=first is None,updates=tick,requested_updates=len(buttons),first_difference=first,
    reaction_events=events,compared_fields=list(fields),source_sha256=source_digest(),
    entry_sha256=c['entry_sha256'],input_sha256=c['input_sha256'],
    scope='Uninterrupted original-ROM versus host gameplay, including every FD hurt-pose offset in the requested prefix.')
a.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed'] else 1)
