"""Every linked Mac/referee pixel must be cleared before buffer reuse."""
from pathlib import Path
import json
from generate_packed_pixels import generate
from pose_avr_test_cpu import load,run

R=Path(__file__).resolve().parents[1];O=R/'default/playable'
ops,timing=generate();assert timing['complete'] and timing['total_cycles']==1519
front=set(range(48,52));at=52;current=set();y=0
for clock,op,cost in ops:
    if op=='st Z+,r11':front.add(at);at+=1
    elif op=='ld r20,Y+':y+=1
    elif op=='st Y+,r11':current.add(y);y+=1
assert front|current==set(range(48,208))
assert max(t for t,op,c in ops if op=='st Z+,r11')<min(t for t,op,c in ops if op.startswith('st X+'))
program,symbols=load(O/'Playable.elf');rows=json.loads((O/'mac-descriptors.json').read_text());poses=json.loads((O/'mac-animation.json').read_text())['poses']
cache={};pixels=0;rightmost=0;old_misses=0;affected=set()
for pose,meta in enumerate(poses):
    for row,x in rows[meta['start']:meta['start']+meta['height']]:
        if row not in cache:
            mem=bytearray(65536)
            _,cycles,steps,writes,reads=run(program,symbols['po_mac_row_'+str(row)],mem,0,0,0,0,registers={28:0,29:5})
            assert cycles+3==80,('Mac blitter cycle count',row,cycles)
            cache[row]=[a-1280 for a in writes]
        for dx in ((-18,0) if pose==5 else (0,18) if pose==6 else (0,)):
            for offset in cache[row]:
                pixel=x+16+dx+offset;assert pixel in front|current,(pose,row,pixel)
                assert pixel<224,('buffer overflow',pose,pixel)
                pixels+=1;rightmost=max(rightmost,pixel)
                if pixel>=200:old_misses+=1;affected.add(pose)
assert old_misses and rightmost==207
report=dict(passed=True,poses=len(poses),rows=len(cache),pixel_writes_checked=pixels,clear_range=[48,207],rightmost_pixel=rightmost,old_uncleared_writes=old_misses,affected_referee_poses=sorted(affected),scanout_cycles=1519,mac_row_cycles_including_icall=80)
(O/'referee-clear-validation.json').write_text(json.dumps(report,indent=2));print(report)
