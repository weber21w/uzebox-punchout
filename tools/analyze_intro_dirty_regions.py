"""Measure exact changed RGB regions; estimates do not claim AVR throughput."""
from pathlib import Path
import sys,json,statistics
W=Path(__file__).resolve().parent
R=W.parent if W.name=='tools' else Path('C:/uzebox-master/demos/PunchOut')
sys.path.insert(0,str(R/'tools'))
from capture_bout_intros import capture
O=R/'default/native-compositor-prototype' if W.name=='tools' else W/'native-raster-build'
O.mkdir(parents=True,exist_ok=True)
def stats(values):
 ordered=sorted(values)
 return dict(mean=round(statistics.mean(values),2),p95=ordered[(len(ordered)-1)*95//100],maximum=max(values))
reports=[]
for match in range(14):
 frames=capture(match)['frames'][:-1]
 rows=[];pixels=[];triplets=[];spans=[];intervals=[]
 for (old_t,old),(t,new) in zip(frames,frames[1:]):
  dirty_rows=dirty_pixels=dirty_triplets=span=0
  for y in range(232):
   a=old[y*240:(y+1)*240];b=new[y*240:(y+1)*240]
   if a==b:continue
   dirty_rows+=1;dirty=[x for x in range(240) if a[x]!=b[x]]
   dirty_pixels+=len(dirty);dirty_triplets+=len({x//3 for x in dirty})
   span+=dirty[-1]-dirty[0]+1
  rows.append(dirty_rows);pixels.append(dirty_pixels);triplets.append(dirty_triplets);spans.append(span);intervals.append(t-old_t)
 report=dict(match=match,updates=len(rows),changed_rows=stats(rows),changed_pixels=stats(pixels),changed_triplets=stats(triplets),row_bounding_pixels=stats(spans),available_fields=stats(intervals))
 reports.append(report);print(json.dumps(report),flush=True)
(O/'dirty-regions.json').write_text(json.dumps(dict(matches=reports,
 caveat='Host pixel differences only. No AVR performance claim; native state changes still need damage tracking and old sprite/background restoration.'),indent=2)+'\n')
