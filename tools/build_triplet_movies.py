"""Build embedded TMI1 resource intermediates; do not publish a cartridge."""
import argparse,hashlib,json,struct
from pathlib import Path
from probe_128k_round_buffers import ROOT,resource
from triplet_movie import build

OUT=ROOT/'build/triplet-movies'


def main():
    global OUT
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--matches',type=int,nargs='+',default=list(range(14)))
    parser.add_argument('--row-reuse',action='store_true');parser.add_argument('--stable-colors',action='store_true')
    parser.add_argument('--dynamic-rows',action='store_true');parser.add_argument('--row-window',type=int,default=1)
    parser.add_argument('--preseed',action='store_true');parser.add_argument('--single-map',action='store_true')
    parser.add_argument('--single-map-matches',type=int,nargs='+',default=[])
    parser.add_argument('--out',type=Path);args=parser.parse_args()
    assert not (args.single_map or args.single_map_matches) or args.dynamic_rows
    assert args.row_window>=1
    if args.dynamic_rows:OUT=ROOT/('build/triplet-movies-dynamic'+('-cached' if args.preseed else '')+(f'-w{args.row_window}' if args.row_window!=1 else ''))
    elif args.stable_colors:args.row_reuse=True;OUT=ROOT/'build/triplet-movies-stable'
    elif args.row_reuse:OUT=ROOT/'build/triplet-movies-rows'
    if args.single_map:OUT=OUT.with_name(OUT.name+'-single')
    if args.out:OUT=args.out.resolve()
    OUT.mkdir(exist_ok=True);cart=(ROOT/'default/PUNCHOUT.UZE').read_bytes();reports=[]
    priorities=ROOT/'src/triplet_movie_seed_fields.json';seeds=json.loads(priorities.read_text())
    assert seeds['source_cartridge_sha256']==hashlib.sha256(cart).hexdigest()
    (OUT/'validation.json').write_text(json.dumps(dict(passed=False,status='building'))+'\n')
    for match in args.matches:
        source=ROOT/f'build/128k-triplet-seeded/fight-{match:02}.bin';image=source.read_bytes();meta=json.loads(source.with_suffix('.json').read_text())
        for round_no,index in ((2,53+match),(3,67+match)):
            bundle=resource(cart,index);movie=bundle[struct.unpack_from('<H',bundle,288)[0]*512:]
            if args.dynamic_rows:
                from triplet_movie_dynamic import build as dynamic_build
                payload,report=dynamic_build(image,meta,movie,match,round_no,window=args.row_window,preseed=args.preseed,single_map=args.single_map or match in args.single_map_matches,
                    priority_fields=seeds.get('round_'+str(round_no),{}).get(str(match),[]))
            else:payload,report=build(image,meta,movie,match,round_no,row_reuse=args.row_reuse,stable_colors=args.stable_colors)
            report['image_sha256']=hashlib.sha256(image).hexdigest();report['resource_sha256']=hashlib.sha256(payload).hexdigest()
            name=f'm{match:02}-r{round_no}';(OUT/(name+'.bin')).write_bytes(payload)
            (OUT/(name+'.json')).write_text(json.dumps(report,indent=2)+'\n');reports.append(report)
            print({k:v for k,v in report.items() if k not in ('allocations','rows')},flush=True)
    report=dict(passed=True,storage_and_host_replay_only=True,runtime_verified=False,field_469_handoff_verified=False,
        cases=len(reports),matches=len(args.matches),minimum_free_bytes=min(r['free_bytes'] for r in reports),
        pixel_indices_checked=sum(r['pixel_indices_checked'] for r in reports),
        source_cartridge_sha256=hashlib.sha256(cart).hexdigest(),
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__),ROOT/'tools/triplet_movie.py',ROOT/'tools/triplet_movie_rows.py',ROOT/'tools/triplet_movie_colors.py',ROOT/'tools/triplet_movie_dynamic.py',ROOT/'tools/triplet_reclaim.py',priorities)})
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
