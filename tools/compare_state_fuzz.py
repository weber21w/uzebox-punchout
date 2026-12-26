"""Compare matching prefixes of identical state-fuzz inputs and entry states.

Later --before campaigns overlay earlier ones, so a partial regression run can
be combined with its preserved full baseline. Unresolved failures stay visible.
"""
import argparse,json
from pathlib import Path

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--before',nargs='+',required=True,type=Path)
parser.add_argument('--after',required=True,type=Path)
parser.add_argument('--output',type=Path)
args=parser.parse_args();previous={};sources=[]
for path in args.before:
 campaign=json.loads(path.read_text());sources.append(dict(path=str(path),source_sha256=campaign['source_sha256']))
 for case in campaign['cases']:previous[case['case']]=case
current=json.loads(args.after.read_text());extended=[];earlier=[];inconclusive=[]
for case in current['cases']:
 old=previous[case['case']]
 for key in ('match','scenario','profile','invincible','seed','requested_updates','input_sha256','entry_sha256'):
  assert case[key]==old[key],('Different experiment',case['case'],key)
 if case['reference_unavailable'] or old['reference_unavailable']:inconclusive.append(case['case']);continue
 a=old['matching_updates'];b=case['matching_updates']
 if b>a:extended.append(dict(case=case['case'],before=a,after=b))
 if b<a:earlier.append(dict(case=case['case'],before=a,after=b,difference=case['first_difference']))
report=dict(passed=not earlier and not inconclusive,
 scope='Matching-prefix regression check; unchanged and later gameplay failures remain unresolved.',
 replayed_cases=len(current['cases']),extended_cases=extended,earlier_divergences=earlier,
 inconclusive_cases=inconclusive,additional_matching_updates=sum(c['after']-c['before'] for c in extended),
 matching_updates=current['matching_updates'],remaining_divergent_cases=current['divergent_cases'],
 before=sources,after=dict(path=str(args.after),source_sha256=current['source_sha256']))
output=args.output or args.after.parent/'comparison.json'
output.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({**{k:v for k,v in report.items() if k not in ('extended_cases','before','after')},
 'extended_case_count':len(extended)},indent=2))
if not report['passed']:raise SystemExit(1)
