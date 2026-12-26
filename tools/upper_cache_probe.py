"""Measure a lossless cached upper ring alongside the resident fight atlas.

This experiment bakes original sprite/background priority only into rows 0..79.
The lower background remains separate from the shared opponent atlas.
"""
from pathlib import Path
import sys, json
W=Path(__file__).resolve().parent
R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'))
import shared_intro_background_probe as probe
O=R/'default/upper-cache-prototype' if W.name=='tools' else W/'upper-cache-assets'
O.mkdir(exist_ok=True)
probe.O=O
for match in map(int,sys.argv[1:] or [11]):
 for suffix in (f'IA{match:02}.DAT',f'{match:02}-shared.json'):
  (O/suffix).write_bytes((R/'default/shared-intro-assets'/suffix).read_bytes())
 try:probe.analyze(match,cache_upper_rows=80)
 except AssertionError as e:
  (O/f'{match:02}-failure.json').write_text(json.dumps({'match':match,'failure':str(e)}))
  print(match,str(e),flush=True)
